"""
Compares the route search with the project's original one on random Surat trips.

    python scripts/benchmark_routes.py [--trips 50] [--seed 1]

Needs no database. The incidents are SYNTHETIC, from seed_incidents.py, so the
results show how well each search avoids the risk it is given. They do not show
that real streets are safer.
"""
import argparse
import os
import random
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# The imports below expect settings, but nothing here connects to anything
os.environ["DATABASE_URL"] = "postgresql://unused:unused@localhost:1/unused"
os.environ["REDIS_URL"] = "redis://localhost:1"
os.environ["JWT_SECRET"] = "unused"

import h3
import networkx as nx
import numpy as np
import osmnx as ox
from score_risk_kde import BANDWIDTH_M, DECAY_LAMBDA, haversine_m
from seed_incidents import LAT_MAX, LAT_MIN, LON_MAX, LON_MIN, random_point

from app.graph_loader import load_surat_graph
from app.risk_lookup import RiskIndex
from app.routing import RouteSearch, choose_routes, edge_best, path_stats
from app.time_buckets import CROSS_BUCKET_WEIGHT, TIME_BUCKETS, get_bucket_for_hour

INCIDENTS = 3000
MIN_TRIP_M = 1000


def simulated_scores(cells):
    """The same scoring as score_risk_kde.py, on the same kind of incidents as seed_incidents.py."""
    points = np.array([random_point() for _ in range(INCIDENTS)])
    age_days = np.array([random.uniform(0, 730) for _ in range(INCIDENTS)])
    severity = np.array([random.choice([1.0, 1.5, 2.0, 3.0]) for _ in range(INCIDENTS)])
    buckets = np.array([get_bucket_for_hour(random.randrange(24)) for _ in range(INCIDENTS)])
    weight = severity * np.exp(-DECAY_LAMBDA * age_days)

    scores = {}
    for cell in cells:
        lat, lon = h3.cell_to_latlng(cell)
        distance = haversine_m(lat, lon, points[:, 0], points[:, 1])
        kernel = np.exp(-(distance ** 2) / (2 * BANDWIDTH_M ** 2)) * weight
        scores[cell] = {
            b: float(np.sum(kernel * np.where(buckets == b, 1.0, CROSS_BUCKET_WEIGHT))) for b in TIME_BUCKETS
        }
    return scores


class OriginalSearch:
    """
    The project's first search, kept only for comparison. It added risk per
    road segment, scaled it using near-zero cells, and tripled the cost of
    roads it had already used to force variety.
    """

    BETAS = (0.0, 200.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0, 15000.0)

    def __init__(self, G, scores):
        self.G = G
        caps = {b: float(np.percentile([s[b] for s in scores.values() if s[b] > 0], 95)) for b in TIME_BUCKETS}
        self.simple = nx.DiGraph()
        self.simple.add_nodes_from(G.nodes)
        for u, v in G.edges():
            if not self.simple.has_edge(u, v):
                data = edge_best(G, u, v)
                raw = scores[edge_cell(G, u, v, data)]
                self.simple.add_edge(u, v, length=data["length"], risk={b: min(raw[b] / caps[b], 1.0) for b in TIME_BUCKETS})

    def find(self, origin, destination, bucket):
        start = ox.distance.nearest_nodes(self.G, X=origin[1], Y=origin[0])
        end = ox.distance.nearest_nodes(self.G, X=destination[1], Y=destination[0])
        penalties = {}
        paths = []

        attempts = 0
        while len(paths) < len(self.BETAS) and attempts < 30:
            attempts += 1
            beta = self.BETAS[len(paths)]
            path = self._shortest(start, end, bucket, beta, penalties)
            for edge in zip(path[:-1], path[1:]):
                penalties[edge] = penalties.get(edge, 1.0) * 3.0
            if path not in paths:
                paths.append(path)
        extra = self._shortest(start, end, bucket, 1500.0, {})
        if extra not in paths:
            paths.append(extra)

        candidates = [(path, *self._distance_and_risk(path, bucket)) for path in paths]
        fastest = min(candidates, key=lambda c: c[1])

        def safest_within(ratio):
            return min((c for c in candidates if c[1] <= fastest[1] * ratio), key=lambda c: c[2])

        return {"fastest": fastest[0], "balanced": safest_within(1.4)[0], "safest": safest_within(2.0)[0]}

    def _shortest(self, start, end, bucket, beta, penalties):
        def cost(u, v, data):
            return (data["length"] + beta * data["risk"][bucket]) * penalties.get((u, v), 1.0)

        return nx.shortest_path(self.simple, start, end, weight=cost)

    def _distance_and_risk(self, path, bucket):
        edges = [self.simple[u][v] for u, v in zip(path[:-1], path[1:])]
        return sum(e["length"] for e in edges), sum(e["risk"][bucket] for e in edges)


def edge_cell(G, u, v, data):
    if "geometry" in data:
        midpoint = data["geometry"].interpolate(0.5, normalized=True)
        return h3.latlng_to_cell(midpoint.y, midpoint.x, 8)
    a, b = G.nodes[u], G.nodes[v]
    return h3.latlng_to_cell((a["y"] + b["y"]) / 2, (a["x"] + b["x"]) / 2, 8)


def summarize(G, trips, seconds):
    """Every route is measured the same way, whichever search found it."""
    fastest_km = fastest_risk = safest_km = safest_risk = 0.0
    worse = different = 0
    for routes, bucket in trips:
        distance, risk, _ = path_stats(G, routes["fastest"], bucket)
        safe_distance, safe_risk, _ = path_stats(G, routes.get("safest", routes["fastest"]), bucket)
        fastest_km += distance / 1000
        fastest_risk += risk
        safest_km += safe_distance / 1000
        safest_risk += safe_risk
        worse += safe_risk > risk + 1e-9
        different += len({tuple(path) for path in routes.values()}) == len(routes)
    n = len(trips)
    return [
        f"{np.median(seconds):.2f} s",
        f"{np.percentile(seconds, 95):.2f} s",
        f"{100 * (1 - safest_risk / fastest_risk):.0f}%",
        f"{100 * (safest_km / fastest_km - 1):.0f}%",
        f"{worse} of {n}",
        f"{n - different} of {n}",
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--trips", type=int, default=50)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    if args.trips < 1:
        parser.error("--trips must be at least 1")
    random.seed(args.seed)

    G = load_surat_graph()
    index = RiskIndex(G)
    scores = simulated_scores({edge_cell(G, u, v, data) for u, v, data in G.edges(data=True)})
    index.load(scores)
    search = RouteSearch(G)
    original = OriginalSearch(G, scores)

    before, before_s, after, after_s = [], [], [], []
    while len(after) < args.trips:
        origin, destination = [
            (random.uniform(LAT_MIN, LAT_MAX), random.uniform(LON_MIN, LON_MAX)) for _ in range(2)
        ]
        if haversine_m(*origin, *destination) < MIN_TRIP_M:
            continue
        bucket = TIME_BUCKETS[len(after) % len(TIME_BUCKETS)]

        started = time.perf_counter()
        try:
            routes = original.find(origin, destination, bucket)
        except nx.NetworkXNoPath:
            continue  # it could snap to a cut-off road; compare only trips both can do
        before_s.append(time.perf_counter() - started)
        before.append((routes, bucket))

        started = time.perf_counter()
        nodes = search.nearest_node(*origin), search.nearest_node(*destination)
        routes = choose_routes(search.find_routes(*nodes, bucket))
        after_s.append(time.perf_counter() - started)
        after.append(({label: route["path"] for label, route in routes.items()}, bucket))

    rows = [
        "Time per request, median",
        "Time per request, 95th percentile",
        "Risk avoided by Safest vs Fastest",
        "Extra distance for Safest",
        "Safest riskier than Fastest",
        "Trips showing the same route twice",
    ]
    print(f"\n{args.trips} trips, seed {args.seed}, {G.number_of_nodes():,} nodes, "
          f"{G.number_of_edges():,} edges, {INCIDENTS:,} synthetic incidents\n")
    print("| | Original | Now |\n|---|---|---|")
    for name, old, new in zip(rows, summarize(G, before, before_s), summarize(G, after, after_s)):
        print(f"| {name} | {old} | {new} |")


if __name__ == "__main__":
    main()
