import asyncio
import json
import threading
import time
from datetime import datetime, timedelta

import h3
import networkx as nx
import pytest
from sqlalchemy import text

from app import live_risk
from app.risk_lookup import RiskIndex, load_risk_lookup
from app.routing import RouteSearch, choose_routes

LAT, LON = 21.17, 72.83
CELL = h3.latlng_to_cell(LAT, LON, 8)
# 07:00 UTC is 12:30 IST, so the "day" bucket
REPORT = {"lat": str(LAT), "lon": str(LON), "category": "theft",
          "severity_weight": "3.0", "occurred_at": "2026-06-01T07:00:00"}


def send(worker, **overrides):
    return worker.r.xadd(worker.STREAM, {**REPORT, **overrides})


def incidents(db):
    with db.connect() as conn:
        return conn.execute(text("SELECT * FROM historical_incidents")).fetchall()


def pending(worker):
    return worker.r.xpending(worker.STREAM, worker.GROUP)["pending"]


def two_route_graph():
    """A to B directly through LAT/LON, or by a longer detour about 5 km north."""
    G = nx.MultiDiGraph()
    G.add_node("A", y=LAT, x=LON - 0.001)
    G.add_node("B", y=LAT, x=LON + 0.001)
    G.add_node("detour", y=LAT + 0.1, x=LON)
    G.add_edge("A", "B", length=200.0)
    # Under twice the direct distance, or it would never be offered
    G.add_edge("A", "detour", length=150.0)
    G.add_edge("detour", "B", length=150.0)
    return G


def test_report_is_saved_scored_and_acknowledged(worker, db):
    send(worker)
    worker.poll_once(block_ms=10)

    [incident] = incidents(db)
    assert incident.occurred_at == datetime(2026, 6, 1, 7)
    scores = load_risk_lookup(db)[CELL]
    assert scores["day"] > scores["night"] > 0
    assert pending(worker) == 0
    assert worker.r.xlen(worker.STREAM) == 0


def test_crash_after_commit_does_not_double_count(worker, db, monkeypatch):
    send(worker)
    with monkeypatch.context() as m:
        def crash(cells):
            raise ConnectionError("redis went away")
        m.setattr(worker, "publish_scores", crash)
        worker.poll_once(block_ms=10)
    assert pending(worker) == 1
    before = load_risk_lookup(db)

    published = []
    publish = worker.publish_scores
    monkeypatch.setattr(worker, "publish_scores", lambda cells: (published.append(cells), publish(cells)))
    worker.poll_once(block_ms=10)

    assert pending(worker) == 0
    assert len(incidents(db)) == 1
    assert load_risk_lookup(db) == before
    assert len(published) == 1  # the update lost in the crash still goes out


def test_report_sent_twice_is_counted_once(worker, db):
    send(worker, source_id="report-1")
    send(worker, source_id="report-1")
    worker.poll_once(block_ms=10)
    assert [i.source_id for i in incidents(db)] == ["report-1"]
    assert pending(worker) == 0


@pytest.mark.parametrize("bad", [{"lat": "north"}, {"lat": "nan"}, {"lon": "999"},
                                 {"severity_weight": "1000"}, {"occurred_at": "yesterday"}])
def test_invalid_report_is_dead_lettered(worker, db, bad):
    send(worker, **bad)
    worker.poll_once(block_ms=10)

    assert incidents(db) == []
    assert pending(worker) == 0
    assert worker.r.xlen(worker.DEAD_LETTER_STREAM) == 1


def test_repeated_failure_is_eventually_dead_lettered(worker, monkeypatch):
    def fail(*args):
        raise RuntimeError("boom")
    monkeypatch.setattr(worker, "record_incident", fail)
    send(worker)
    for _ in range(worker.MAX_DELIVERIES + 1):
        worker.poll_once(block_ms=10)

    assert pending(worker) == 0
    assert worker.r.xlen(worker.DEAD_LETTER_STREAM) == 1


@pytest.mark.parametrize("days_ago", [0, 100])
def test_full_rescore_keeps_live_reports(worker, db, monkeypatch, days_ago):
    import score_risk_kde
    from sqlalchemy.orm import sessionmaker

    with db.begin() as conn:
        conn.execute(text("INSERT INTO road_segments (h3_res8) VALUES (:c)"), {"c": CELL})
    send(worker, occurred_at=(datetime.utcnow() - timedelta(days=days_ago)).isoformat())
    worker.poll_once(block_ms=10)
    live = load_risk_lookup(db)[CELL]

    monkeypatch.setattr(score_risk_kde, "Session", sessionmaker(bind=db))
    score_risk_kde.score()

    assert load_risk_lookup(db)[CELL] == pytest.approx(live)


def test_new_report_changes_the_next_route_and_survives_a_dropped_connection(worker, db, monkeypatch):
    monkeypatch.setattr(live_risk, "UPDATES_CHANNEL", worker.UPDATES_CHANNEL)
    monkeypatch.setattr(live_risk, "RELOAD_CHANNEL", worker.UPDATES_CHANNEL + ":reload")
    G = two_route_graph()
    index = RiskIndex(G)
    search = RouteSearch(G)

    def route():
        routes = choose_routes(search.find_routes("A", "B", "day"))
        return routes.get("safest", routes["fastest"])["path"]

    def subscribers():
        return worker.r.pubsub_numsub(worker.UPDATES_CHANNEL)[0][1]

    async def wait_until(condition):
        deadline = time.monotonic() + 10
        while not condition():
            assert time.monotonic() < deadline, "timed out"
            await asyncio.sleep(0.02)

    async def scenario():
        loads = []

        def load():
            loads.append(1)
            return load_risk_lookup(db)

        url = worker.r.connection_pool.connection_kwargs
        follower = asyncio.create_task(live_risk.follow_risk_updates(
            index, f"redis://{url['host']}:{url['port']}", load))
        try:
            await wait_until(lambda: loads and subscribers() == 1)
            await asyncio.sleep(0.1)
            assert route() == ["A", "B"]

            send(worker)
            worker.poll_once(block_ms=10)
            await wait_until(lambda: route() == ["A", "detour", "B"])
            assert len(loads) == 1  # came from the message, not a reload

            # Drop the subscriber and change scores with nothing published
            with db.begin() as conn:
                conn.execute(text("DELETE FROM risk_cells"))
            worker.r.client_kill_filter(_type="pubsub")
            await wait_until(lambda: route() == ["A", "B"])
        finally:
            follower.cancel()

    asyncio.run(scenario())


def test_direct_report_endpoint_requires_login():
    from fastapi.testclient import TestClient

    from app.main import app

    # Not used as a context manager, so startup (loading the city graph) is skipped
    response = TestClient(app).post("/incidents/report", json={"lat": LAT, "lon": LON})
    assert response.status_code == 401


def test_heatmap_socket_forwards_updates_and_releases_redis_on_disconnect(worker, monkeypatch):
    # A real server: TestClient cancels the handler on exit, hiding leaks
    import uvicorn
    from websockets.sync.client import connect

    from app import main

    monkeypatch.setattr(main, "UPDATES_CHANNEL", worker.UPDATES_CHANNEL)
    # lifespan="off" skips loading the city graph
    server = uvicorn.Server(uvicorn.Config(main.app, port=0, lifespan="off", log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    def wait_until(condition):
        deadline = time.monotonic() + 5
        while not condition():
            assert time.monotonic() < deadline, "timed out"
            time.sleep(0.02)

    def subscribers():
        return worker.r.pubsub_numsub(worker.UPDATES_CHANNEL)[0][1]

    try:
        wait_until(lambda: server.started)
        port = server.servers[0].sockets[0].getsockname()[1]
        with connect(f"ws://127.0.0.1:{port}/ws/heatmap") as ws:
            wait_until(lambda: subscribers() == 1)
            send(worker)
            worker.poll_once(block_ms=10)
            cells = {c["h3_index"]: c for c in json.loads(ws.recv(timeout=5))["cells"]}
            assert cells[CELL]["scores"]["day"]["heatmap_score"] == 1.0
        wait_until(lambda: subscribers() == 0)
    finally:
        server.force_exit = server.should_exit = True
        thread.join(timeout=5)
