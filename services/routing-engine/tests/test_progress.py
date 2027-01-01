import networkx as nx
import pytest
from fastapi.testclient import TestClient

from app import main
from app.progress import route_progress
from app.routing import RouteSearch
from app.schemas import GpsFix, ProgressStep

# North for 111 m, east for 104 m, then north for 111 m, turning at each point
PATH = [(21.170, 72.830), (21.171, 72.830), (21.171, 72.831), (21.172, 72.831)]
STEPS = [ProgressStep(path_index=i, duration_s=s) for i, s in enumerate([20, 20, 20, 0])]
SECOND_ROAD = (21.171, 72.8305)
FAR_AWAY = (21.1705, 72.835)


def fix(place, accuracy_m=10, age_s=1):
    return GpsFix(lat=place[0], lon=place[1], accuracy_m=accuracy_m, age_s=age_s)


def progress(*fixes, along_m=None, path=PATH, steps=STEPS):
    return route_progress(path, steps, list(fixes), along_m)


def test_measures_what_is_left():
    now = progress(fix((21.1705, 72.830)))
    assert (now["status"], now["step_index"], now["bearing"]) == ("on_route", 1, 0)
    assert now["distance_to_step_m"] == pytest.approx(56, abs=1)
    assert now["remaining_m"] == pytest.approx(271, abs=2)
    assert now["remaining_s"] == 50


def test_one_fix_cannot_pass_a_turn_but_two_can():
    first = progress(fix(SECOND_ROAD))
    assert (first["status"], first["step_index"]) == ("on_route", 1)
    # Nor can the same mistake after some progress was made
    assert progress(fix(PATH[0]), fix(SECOND_ROAD), along_m=first["along_m"])["step_index"] == 1
    assert progress(fix(SECOND_ROAD), fix(SECOND_ROAD), along_m=first["along_m"])["step_index"] == 2


def test_drifting_back_does_not_bring_a_turn_back():
    just_before = fix((21.17095, 72.830))
    assert progress(just_before, just_before, along_m=120)["step_index"] == 2
    really_back = fix((21.1702, 72.830))
    assert progress(really_back, really_back, along_m=120)["step_index"] == 1


@pytest.mark.parametrize("bad", [{"accuracy_m": 500}, {"age_s": 120}], ids=["inaccurate", "stale"])
def test_poor_fixes_change_nothing(bad):
    now = progress(fix(PATH[3], **bad), fix(PATH[3], **bad), along_m=50)
    assert (now["status"], now["step_index"], now["along_m"]) == ("weak_gps", 1, 50)
    assert progress(fix(PATH[3], **bad))["along_m"] is None


def test_leaving_the_route_needs_two_fixes():
    once = progress(fix((21.1705, 72.830)), fix(FAR_AWAY), along_m=50)
    assert (once["status"], once["along_m"], once["off_route_m"]) == ("checking", 50, None)
    twice = progress(fix(FAR_AWAY), fix(FAR_AWAY), along_m=50)
    assert (twice["status"], twice["along_m"]) == ("off_route", 50)
    assert twice["off_route_m"] == pytest.approx(419, abs=5)


def test_arriving_needs_two_fixes():
    assert progress(fix(PATH[3]), along_m=300)["status"] == "on_route"
    there = progress(fix(PATH[3]), fix(PATH[3]), along_m=300)
    assert (there["status"], there["step_index"], there["remaining_m"], there["remaining_s"]) == ("arrived", 3, 0, 0)


def test_going_back_along_the_same_road_after_a_uturn():
    path = [PATH[0], PATH[1], PATH[0]]
    returning = fix((21.1705, 72.830))
    now = progress(returning, returning, along_m=105, path=path, steps=[STEPS[0], STEPS[1], ProgressStep(path_index=2, duration_s=0)])
    assert now["step_index"] == 2
    assert now["remaining_m"] == pytest.approx(56, abs=1)
    assert now["bearing"] == 180


# The endpoints

BODY = {
    "path": PATH,
    "steps": [step.model_dump() for step in STEPS],
    "fixes": [{"lat": 21.1705, "lon": 72.830, "accuracy_m": 10, "age_s": 1}],
}


def test_progress_endpoint_needs_no_login():
    response = TestClient(main.app).post("/route/progress", json=BODY)
    assert response.status_code == 200
    assert response.json()["step_index"] == 1


@pytest.mark.parametrize("bad", [
    {"fixes": []},
    {"fixes": [{**BODY["fixes"][0], "lat": 91}]},
    {"fixes": [{**BODY["fixes"][0], "accuracy_m": -1}]},
    {"along_m": -5},
    {"path": PATH[:1]},
    {"steps": BODY["steps"][:3]},
    {"steps": BODY["steps"][::-1]},
], ids=["no fix", "latitude", "accuracy", "along", "path", "steps too short", "steps out of order"])
def test_progress_endpoint_refuses_bad_input(bad):
    assert TestClient(main.app).post("/route/progress", json={**BODY, **bad}).status_code == 422


def test_routes_can_be_followed_and_stay_within_coverage(monkeypatch):
    G = nx.MultiDiGraph()
    for name, (lat, lon) in zip("ABCD", PATH):
        G.add_node(name, y=lat, x=lon)
    for u, v in ("AB", "BC", "CD", "DC", "CB", "BA"):
        G.add_edge(u, v, length=110.0, highway="residential", risk_by_bucket={})
    # Not used as a context manager, so startup (loading the city graph) is skipped
    monkeypatch.setitem(main.graph_state, "G", G)
    monkeypatch.setitem(main.graph_state, "search", RouteSearch(G))
    client = TestClient(main.app)
    trip = {"origin_lat": 21.170, "origin_lon": 72.830, "dest_lat": 21.172, "dest_lon": 72.831}

    [route] = client.post("/route", json=trip).json()["variants"]
    assert [step["path_index"] for step in route["steps"]] == [0, 1, 2, 3]
    assert sum(step["duration_s"] for step in route["steps"]) == pytest.approx(route["eta_minutes"] * 60, abs=5)
    steps = [{key: step[key] for key in ("path_index", "duration_s")} for step in route["steps"]]
    followed = client.post("/route/progress", json={"path": route["path"], "steps": steps, "fixes": BODY["fixes"]})
    assert followed.json()["status"] == "on_route"

    ahmedabad = client.post("/route", json={**trip, "origin_lat": 23.02, "origin_lon": 72.57})
    assert ahmedabad.status_code == 422
    assert "start is outside" in ahmedabad.json()["detail"]
    assert client.post("/route", json={**trip, "dest_lat": 95}).status_code == 422
