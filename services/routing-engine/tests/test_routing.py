import random

import h3
import networkx as nx
import pytest
from shapely.geometry import LineString

from app.risk_lookup import RiskIndex
from app.routing import (
    RISK_WEIGHTS,
    RouteSearch,
    build_steps,
    choose_routes,
    path_geometry,
    path_stats,
    safety_percent,
)


def make_graph(edges, positions=None):
    """edges: (from, to, metres, daytime risk). Night risk is always zero."""
    G = nx.MultiDiGraph()
    for u, v, length, risk in edges:
        G.add_edge(u, v, length=float(length), risk_by_bucket={"day": risk, "night": 0.0})
    for i, node in enumerate(G.nodes):
        lat, lon = (positions or {}).get(node, (21.17 + i * 0.001, 72.83))
        G.nodes[node].update(y=lat, x=lon)
    return G


def route(distance_m, risk_score):
    return {"path": [], "distance_m": distance_m, "risk_score": risk_score, "time_s": 0.0}


# A to B: short and risky, a middling compromise, or long and safe
THREE_WAYS = [
    ("A", "risky", 500, 1.0), ("risky", "B", 500, 1.0),
    ("A", "middle", 600, 0.3), ("middle", "B", 600, 0.3),
    ("A", "safe", 900, 0.0), ("safe", "B", 900, 0.0),
]


def test_risk_depends_on_distance_not_on_number_of_segments():
    whole = make_graph([("A", "B", 1000, 0.5)])
    split = make_graph([(i, i + 1, 100, 0.5) for i in range(10)])

    assert path_stats(whole, ["A", "B"])[1] == pytest.approx(0.5)
    assert path_stats(split, list(range(11)))[1] == pytest.approx(0.5)


def test_offers_fastest_balanced_and_safest():
    routes = choose_routes(RouteSearch(make_graph(THREE_WAYS)).find_routes("A", "B"))
    assert {label: r["path"][1] for label, r in routes.items()} == {
        "fastest": "risky", "balanced": "middle", "safest": "safe",
    }


def test_uses_the_risk_for_the_requested_time_of_day():
    G = make_graph([("A", "park", 500, 0.0), ("park", "B", 500, 0.0),
                    ("A", "market", 550, 0.0), ("market", "B", 550, 0.0)])
    G["A"]["park"][0]["risk_by_bucket"]["night"] = 1.0
    search = RouteSearch(G)

    assert list(choose_routes(search.find_routes("A", "B", "day"))) == ["fastest"]
    assert choose_routes(search.find_routes("A", "B", "night"))["safest"]["path"] == ["A", "market", "B"]


@pytest.mark.parametrize("seed", range(5))
def test_every_risk_weight_finds_the_optimal_route(seed):
    rng = random.Random(seed)
    G = make_graph([
        (u, v, rng.randint(10, 500), rng.random())
        for u in range(30) for v in rng.sample(range(30), 4) if u != v
    ])
    found = RouteSearch(G).find_routes(0, 29)
    assert found

    for weight in RISK_WEIGHTS:
        def cost(u, v, edges, weight=weight):
            return min(e["length"] * (1 + weight * e["risk_by_bucket"]["day"]) for e in edges.values())

        best = min(r["distance_m"] + weight * r["risk_score"] * 1000 for r in found)
        assert best == pytest.approx(nx.dijkstra_path_length(G, 0, 29, weight=cost))


def test_risk_updates_apply_without_rebuilding_the_search():
    G = nx.MultiDiGraph()
    G.add_node("A", y=21.17, x=72.829)
    G.add_node("B", y=21.17, x=72.831)
    G.add_node("detour", y=21.27, x=72.83)
    G.add_edge("A", "B", length=1000.0)
    G.add_edge("A", "detour", length=600.0)
    G.add_edge("detour", "B", length=600.0)
    index = RiskIndex(G)
    index.load({})
    search = RouteSearch(G)
    assert list(choose_routes(search.find_routes("A", "B"))) == ["fastest"]

    index.update(h3.latlng_to_cell(21.17, 72.83, 8), "day", 1.0)
    assert choose_routes(search.find_routes("A", "B"))["safest"]["path"] == ["A", "detour", "B"]


def test_one_way_roads_are_respected():
    search = RouteSearch(make_graph([("A", "B", 100, 0.0)]))
    assert len(search.find_routes("A", "B")) == 1
    assert search.find_routes("B", "A") == []


def test_same_start_and_end():
    [only] = RouteSearch(make_graph(THREE_WAYS)).find_routes("A", "A")
    assert only["path"] == ["A"]
    assert only["distance_m"] == 0


def test_uses_the_shortest_of_parallel_roads():
    G = make_graph([("A", "B", 300, 0.0), ("A", "B", 100, 0.0), ("A", "C", 100, 0.0), ("C", "B", 100, 0.0)])
    [only] = RouteSearch(G).find_routes("A", "B")
    assert only["path"] == ["A", "B"]
    assert only["distance_m"] == 100


def test_zero_length_roads_can_be_used():
    G = make_graph([("A", "B", 100, 0.0), ("B", "C", 0, 0.0)])
    [only] = RouteSearch(G).find_routes("A", "C")
    assert only["path"] == ["A", "B", "C"]


def test_nearest_node_skips_roads_cut_off_from_the_network():
    G = make_graph(
        [("stub", "stub end", 10, 0.0), ("A", "B", 100, 0.0), ("B", "A", 100, 0.0)],
        {"A": (21.17, 72.83), "B": (21.18, 72.83), "stub": (21.20, 72.83), "stub end": (21.201, 72.83)},
    )
    assert RouteSearch(G).nearest_node(21.20, 72.83) == "B"


def test_nearest_node_allows_for_longitude_degrees_being_shorter():
    # B is more degrees away than A, but fewer metres
    G = make_graph(
        [("A", "B", 100, 0.0), ("B", "A", 100, 0.0)],
        {"A": (21.1800, 72.83), "B": (21.17, 72.8404)},
    )
    assert RouteSearch(G).nearest_node(21.17, 72.83) == "B"


def test_tiny_risk_savings_are_not_offered():
    assert list(choose_routes([route(1000, 1.0), route(1100, 0.96)])) == ["fastest"]
    assert list(choose_routes([route(1000, 1.0), route(1100, 0.90)])) == ["fastest", "safest"]


def test_detour_limits():
    # Over twice the fastest distance is never offered
    assert list(choose_routes([route(1000, 1.0), route(2100, 0.0)])) == ["fastest"]
    # Balanced may add at most 40%
    too_long = [route(1000, 1.0), route(1500, 0.3), route(1900, 0.0)]
    assert list(choose_routes(too_long)) == ["fastest", "safest"]


def test_balanced_is_the_best_value_for_its_detour():
    options = [route(1000, 1.0), route(1050, 0.9), route(1100, 0.3), route(1390, 0.2), route(1900, 0.0)]
    assert choose_routes(options)["balanced"]["distance_m"] == 1100


def test_safety_percent():
    assert safety_percent(2000, 0.0) == 100.0
    assert safety_percent(2000, 0.5) == 75.0
    assert safety_percent(2000, 2.0) == 0.0
    assert safety_percent(0, 0.0) == 100.0


def test_near_zero_cells_do_not_push_city_roads_to_maximum_risk():
    G = nx.MultiDiGraph()
    G.add_node("A", y=21.17, x=72.829)
    G.add_node("B", y=21.17, x=72.831)
    G.add_edge("A", "B", length=100.0)
    index = RiskIndex(G)

    city = {h3.latlng_to_cell(21.17, 72.83, 8): {"day": 5.0}}
    city.update({f"city {i}": {"day": float(i)} for i in range(1, 21)})
    index.load({**city, **{f"countryside {i}": {"day": 0.001} for i in range(5000)}})

    risk = G["A"]["B"][0]["risk_by_bucket"]["day"]
    assert risk == pytest.approx(5 / 19, abs=0.01)


# From A: north to B, east to C, north to D
GRID = {"A": (21.170, 72.830), "B": (21.171, 72.830), "C": (21.171, 72.831), "D": (21.172, 72.831)}


def test_every_turn_is_a_step_even_on_unnamed_roads():
    G = make_graph([("A", "B", 100, 0.0), ("B", "C", 100, 0.5), ("C", "D", 100, 0.0), ("D", "C", 100, 0.0)], GRID)
    steps = build_steps(G, ["A", "B", "C", "D", "C"])
    assert [s["turn"] for s in steps] == ["start", "right", "left", "uturn", "arrive"]
    assert [s["bearing"] for s in steps] == [0, 90, 0, 180, 180]
    assert [s["distance_m"] for s in steps] == [100, 100, 100, 100, 0]
    assert steps[1]["risk"] == 0.5
    assert (steps[1]["lat"], steps[1]["lon"]) == GRID["B"]


def test_going_straight_is_a_step_only_when_the_name_changes():
    positions = {n: (21.170 + i * 0.001, 72.83) for i, n in enumerate("ABCD")}
    G = make_graph([("A", "B", 100, 0.0), ("B", "C", 100, 0.0), ("C", "D", 100, 0.0)], positions)
    G["A"]["B"][0]["highway"] = "residential"  # another type of road, but still unnamed
    G["C"]["D"][0]["name"] = "Ring Road"
    steps = build_steps(G, list("ABCD"))
    assert [(s["turn"], s["distance_m"]) for s in steps] == [("start", 200), ("straight", 100), ("arrive", 0)]
    assert steps[1]["street"] == "Ring Road"


def test_the_route_follows_curved_roads():
    G = make_graph([("A", "C", 200, 0.0), ("C", "D", 100, 0.0)], GRID)
    G["A"]["C"][0]["geometry"] = LineString([(72.830, 21.170), (72.830, 21.171), (72.831, 21.171)])
    assert path_geometry(G, ["A", "C", "D"]) == [list(GRID[n]) for n in "ABCD"]
    # The turn is judged from the end of the curve, not from where the road began
    assert [s["turn"] for s in build_steps(G, ["A", "C", "D"])] == ["start", "left", "arrive"]


def test_no_steps_when_already_there():
    G = make_graph([("A", "B", 100, 0.0)], GRID)
    assert build_steps(G, ["A"]) == []
    assert path_geometry(G, ["A"]) == [list(GRID["A"])]
