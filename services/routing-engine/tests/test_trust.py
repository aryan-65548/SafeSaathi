from datetime import datetime, timedelta

import h3
import pytest
from sqlalchemy import text
from test_live_loop import CELL, LAT, LON, incidents, pending, send

from app.risk_lookup import load_risk_lookup
from app.trust import trust_score


def deliver(worker, *reports):
    for number, report in enumerate(reports):
        now = datetime.utcnow().isoformat()
        send(worker, **{"source_id": f"r{number}", "occurred_at": now, "established": "1", **report})
    worker.poll_once(block_ms=10)
    assert pending(worker) == 0


def risk(db):
    return max(load_risk_lookup(db)[CELL].values())


def test_more_evidence_means_more_trust():
    assert trust_score(established=False) < trust_score() < trust_score(upvotes=1) < trust_score(corroborations=1) < 1
    assert trust_score(prior_reports=1) == trust_score() / 4
    assert trust_score(downvotes=1) < trust_score()
    assert trust_score(downvotes=1000) == trust_score() / 4  # a crowd can't silence a report


def test_one_person_cannot_create_a_danger_zone(worker, db):
    deliver(worker, {"reporter": "a"})
    once = risk(db)
    for i in range(1, 20):
        deliver(worker, {"reporter": "a", "source_id": f"again{i}"})
    assert risk(db) < once * 1.34


def test_new_accounts_cannot_confirm_each_other(worker, db):
    deliver(worker, *({"reporter": f"fake{i}", "established": "0"} for i in range(10)))
    assert [i.trust for i in incidents(db)] == [trust_score(established=False)] * 10


def test_independent_reports_confirm_each_other(worker, db):
    deliver(worker, {"reporter": "a"})
    alone = risk(db)
    deliver(worker, {"reporter": "b", "source_id": "b", "lat": str(LAT + 0.002)})  # about 220 m away
    assert [i.trust for i in incidents(db)] == [trust_score(corroborations=1)] * 2
    assert risk(db) > alone * 2


@pytest.mark.parametrize("unrelated", [
    {"lat": str(LAT + 0.009)},  # about 1 km away
    {"occurred_at": (datetime.utcnow() - timedelta(days=60)).isoformat()},
])
def test_unrelated_reports_do_not_confirm_each_other(worker, db, unrelated):
    deliver(worker, {"reporter": "a"}, {"reporter": "b", **unrelated})
    assert [i.trust for i in incidents(db)] == [trust_score()] * 2


def test_votes_move_the_risk_both_ways(worker, db):
    def vote(up, down):
        worker.r.xadd(worker.STREAM, {"type": "votes", "source_id": "r0", "upvotes": up, "downvotes": down})
        worker.poll_once(block_ms=10)
        return risk(db)

    deliver(worker, {"reporter": "a"})
    start = risk(db)
    assert vote(4, 0) > start
    assert vote(0, 3) < start
    assert vote(0, 0) == pytest.approx(start)
    assert vote(0, 0) == pytest.approx(start)  # totals, so repeating a message is harmless


def test_live_scores_match_a_full_rescore(worker, db, monkeypatch):
    import score_risk_kde
    from sqlalchemy.orm import sessionmaker

    cells = h3.grid_disk(CELL, 1)
    with db.begin() as conn:
        conn.execute(text("INSERT INTO road_segments (h3_res8) VALUES (:c)"), [{"c": c} for c in cells])
    deliver(worker, {"reporter": "a"}, {"reporter": "a"}, {"reporter": "b", "lon": str(LON + 0.003)},
            {"reporter": "c", "established": "0"})
    worker.r.xadd(worker.STREAM, {"type": "votes", "source_id": "r2", "upvotes": 0, "downvotes": 2})
    worker.poll_once(block_ms=10)
    live = load_risk_lookup(db)

    monkeypatch.setattr(score_risk_kde, "Session", sessionmaker(bind=db))
    score_risk_kde.score()
    rescored = load_risk_lookup(db)
    for cell in cells:
        assert rescored[cell] == pytest.approx(live[cell])


def test_reporter_hash_is_erased_after_a_month(worker, db):
    deliver(worker, {"reporter": "a"})
    with db.begin() as conn:
        conn.execute(text("UPDATE historical_incidents SET received_at = received_at - interval '31 days'"))
    deliver(worker, {"reporter": "b", "source_id": "b"})
    assert [i.reporter for i in incidents(db)] == [None, "b"]


def test_reporter_hash_is_not_kept_with_failed_messages(worker):
    send(worker, reporter="a", lat="nowhere")
    worker.poll_once(block_ms=10)
    [(_, kept)] = worker.r.xrange(worker.DEAD_LETTER_STREAM)
    assert "reporter" not in kept
