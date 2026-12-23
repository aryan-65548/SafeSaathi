import random

import networkx as nx
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

SPEED_MAP = {
    "motorway": 80, "trunk": 60, "primary": 50,
    "secondary": 40, "tertiary": 30, "residential": 20,
    "unclassified": 20, "service": 10, "living_street": 10,
}
DEFAULT_SPEED_KMH = 20

# How many extra metres one metre of maximum-risk road is worth avoiding.
# 0 finds the shortest route; each step after that cares more about safety.
RISK_WEIGHTS = [0, 0.25, 0.5, 1, 2, 4, 8, 16, 50, 300]

BALANCED_MAX_RATIO = 1.4  # longest a route may be, relative to the fastest
SAFEST_MAX_RATIO = 2.0
MIN_RISK_SAVING = 0.05  # smaller differences aren't worth showing as another route


def get_speed(highway_type) -> float:
    if isinstance(highway_type, list):
        highway_type = highway_type[0]
    return SPEED_MAP.get(highway_type, DEFAULT_SPEED_KMH)


def edge_best(G, u, v):
    edges = G.get_edge_data(u, v)
    return min(edges.values(), key=lambda d: d.get("length", 1.0))


def path_stats(G, path, bucket="day"):
    """
    Returns distance in metres, risk exposure, and time in seconds.

    Exposure is risk x kilometres, so 1.0 means one kilometre of maximum-risk
    road. Weighting by length matters: OSM splits roads at every junction, so
    counting risk per segment would penalize streets just for having junctions.
    """
    total_length = 0.0
    total_risk = 0.0
    total_time_s = 0.0
    for i in range(len(path) - 1):
        d = edge_best(G, path[i], path[i + 1])
        length = d.get("length", 0.0)
        risk = d.get("risk_by_bucket", {}).get(bucket, 0.0)
        speed = get_speed(d.get("highway", ""))
        total_length += length
        total_risk += risk * length / 1000
        total_time_s += (length / 1000) / speed * 3600
    return total_length, total_risk, total_time_s


def build_steps(G, path, bucket="day"):
    steps = []
    i = 0
    while i < len(path) - 1:
        d = edge_best(G, path[i], path[i + 1])
        street = d.get("name", d.get("highway", "unnamed road"))
        if isinstance(street, list):
            street = street[0]
        risk = d.get("risk_by_bucket", {}).get(bucket, 0.0)
        seg_length = d.get("length", 0.0)

        j = i + 1
        while j < len(path) - 1:
            nd = edge_best(G, path[j], path[j + 1])
            ns = nd.get("name", nd.get("highway", "unnamed road"))
            if isinstance(ns, list):
                ns = ns[0]
            if ns != street:
                break
            seg_length += nd.get("length", 0.0)
            risk = max(risk, nd.get("risk_by_bucket", {}).get(bucket, 0.0))
            j += 1

        steps.append({
            "street": street,
            "distance_m": round(seg_length),
            "risk": round(risk, 3),
            "risk_label": (
                " High risk" if risk > 0.7
                else " Moderate risk" if risk > 0.4
                else " Low risk" if risk > 0.15
                else " Safe"
            ),
            "lat": G.nodes[path[i]]["y"],
            "lon": G.nodes[path[i]]["x"],
        })
        i = j

    return steps


def path_geometry(G, path):
    return [[float(G.nodes[n]["y"]), float(G.nodes[n]["x"])] for n in path]


def build_simple_graph(G):
    """
    Collapses the MultiDiGraph's parallel edges into a simple DiGraph for
    path search (OSMnx graphs allow parallel edges, e.g. divided highways,
    which most networkx path-search functions don't support). Keeps the
    shortest edge per node pair. Distance/risk evaluation of any discovered
    path still uses the original MultiDiGraph via edge_best.
    """
    H = nx.DiGraph()
    H.add_nodes_from(G.nodes(data=True))
    for u, v, data in G.edges(data=True):
        length = data.get("length", 1.0)
        risk_by_bucket = data.get("risk_by_bucket", {})
        if H.has_edge(u, v):
            if length < H[u][v]["length"]:
                H[u][v]["length"] = length
                H[u][v]["risk_by_bucket"] = risk_by_bucket
        else:
            H.add_edge(u, v, length=length, risk_by_bucket=risk_by_bucket)
    return H


def k_diverse_routes(G, G_simple, orig, dest, bucket="day", k=8, penalty_factor=3.0, max_attempts=30):
    """
    Generates up to k diverse candidate routes using progressive multi-objective
    risk weighting (varying beta coefficients) and spatial edge-penalization.
    This guarantees that the candidate pool contains both fast paths, safe paths,
    and balanced paths with genuine route diversity.
    """
    penalties = {(u, v): 1.0 for u, v in G_simple.edges}
    
    # Progressive risk coefficients to search the distance-safety Pareto frontier
    betas = [0.0, 200.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0, 15000.0]

    candidates = []
    seen_paths = set()
    attempts = 0

    while len(candidates) < k and attempts < max_attempts:
        beta = betas[min(len(candidates), len(betas) - 1)]
        attempts += 1
        
        def weight_fn(u, v, _, beta=beta):
            edge_data = G_simple[u][v]
            length = edge_data.get("length", 1.0)
            risk = edge_data.get("risk_by_bucket", {}).get(bucket, 0.0)
            base_weight = length + beta * risk
            return base_weight * penalties.get((u, v), 1.0)

        try:
            path = nx.shortest_path(G_simple, orig, dest, weight=weight_fn)
        except nx.NetworkXNoPath:
            # Fallback to pure shortest path if high beta blocks all connectivity
            if beta > 0:
                try:
                    path = nx.shortest_path(
                        G_simple, orig, dest, 
                        weight=lambda u, v, _: G_simple[u][v].get("length", 1.0) * penalties.get((u, v), 1.0)
                    )
                except nx.NetworkXNoPath:
                    break
            else:
                break

        path_key = tuple(path)

        # Apply penalization to current route edges to stimulate spatial diversity
        for u, v in zip(path[:-1], path[1:]):
            if (u, v) in penalties:
                penalties[(u, v)] *= penalty_factor

        if path_key in seen_paths:
            continue
        seen_paths.add(path_key)

        distance_m, risk_score, time_s = path_stats(G, path, bucket)
        candidates.append({
            "path": path,
            "distance_m": distance_m,
            "risk_score": risk_score,
            "time_s": time_s,
        })

    return candidates


def safest_single_route(G, orig, dest, bucket="day", beta=1500.0):
    """
    One dedicated, risk-weighted search — guarantees a genuinely
    risk-minimized candidate exists in the pool, rather than hoping the
    distance-diversified k_diverse_routes candidates happen to include
    one. Runs directly on the MultiDiGraph (fine for plain shortest_path,
    unlike Yen's algorithm which required the collapsed simple graph).
    """
    def weight_fn(u, v, d):
        return min(
            edge.get("length", 1.0) + beta * edge.get("risk_by_bucket", {}).get(bucket, 0.0)
            for edge in d.values()
        )
    try:
        path = nx.shortest_path(G, orig, dest, weight=weight_fn)
    except nx.NetworkXNoPath:
        return None
    distance_m, risk_score, time_s = path_stats(G, path, bucket)
    return {"path": path, "distance_m": distance_m, "risk_score": risk_score, "time_s": time_s}


def calibrate_risk_ceiling(G, G_simple, bucket_list, samples=150, min_distance_m=1000):
    """
    One-time startup calibration: samples random OD pairs across the city,
    computes each one's pure fastest-by-distance route, and records its
    risk-per-km. The 85th percentile of that real distribution becomes the
    ceiling used to convert any route's risk into an absolute, request-
    independent safety_pct.
    """
    nodes = list(G_simple.nodes)
    ceilings = {}
    for bucket in bucket_list:
        samples_per_km = []
        attempts = 0
        while len(samples_per_km) < samples and attempts < samples * 4:
            attempts += 1
            u, v = random.sample(nodes, 2)
            try:
                path = nx.shortest_path(G_simple, u, v, weight="length")
            except nx.NetworkXNoPath:
                continue
            distance_m, risk_score, _ = path_stats(G, path, bucket)
            if distance_m < min_distance_m:
                continue
            samples_per_km.append(risk_score / (distance_m / 1000))
        ceilings[bucket] = float(np.percentile(samples_per_km, 85)) if samples_per_km else 1.0
    return ceilings


class RouteSearch:
    """
    Finds routes trading distance against risk exposure. Build it after
    RiskIndex: it reads that index's shared per-cell risk on every search, so
    live updates apply without a rebuild.
    """

    def __init__(self, G):
        self._G = G
        self._nodes = list(G.nodes)
        self._position = {node: i for i, node in enumerate(self._nodes)}
        n = len(self._nodes)

        # Shortest of any parallel edges, matching edge_best
        shortest = {}
        for u, v, data in G.edges(data=True):
            key = (self._position[u], self._position[v])
            if key not in shortest or data.get("length", 1.0) < shortest[key].get("length", 1.0):
                shortest[key] = data

        cells = {}  # id of a shared risk dict -> its row in self._cell_risk
        self._cell_risk = []
        edge_cell = []
        for data in shortest.values():
            risk = data["risk_by_bucket"]
            if id(risk) not in cells:
                cells[id(risk)] = len(self._cell_risk)
                self._cell_risk.append(risk)
            edge_cell.append(cells[id(risk)])

        # SciPy reads a zero as "no edge", so give every edge some length
        lengths = np.maximum([data.get("length", 1.0) for data in shortest.values()], 0.01)
        sources, targets = np.array(list(shortest)).reshape(-1, 2).T
        order = np.lexsort((targets, sources))
        self._lengths = lengths[order]
        self._edge_cell = np.array(edge_cell, dtype=int)[order]
        self._targets = targets[order]
        self._row_starts = np.searchsorted(sources[order], np.arange(n + 1))

        # Only snap to roads that can reach each other, or a point beside an
        # isolated stub of road would have no route at all.
        _, component = connected_components(self._matrix(self._lengths), connection="strong")
        self._snap_nodes = np.flatnonzero(component == np.bincount(component).argmax())
        lat = np.array([G.nodes[node]["y"] for node in self._nodes])
        lon = np.array([G.nodes[node]["x"] for node in self._nodes])
        self._lon_scale = np.cos(np.radians(lat.mean()))  # a degree of longitude is shorter
        self._tree = cKDTree(np.column_stack([lat, lon * self._lon_scale])[self._snap_nodes])

    def _matrix(self, weights):
        n = len(self._nodes)
        return csr_matrix((weights, self._targets, self._row_starts), shape=(n, n))

    def nearest_node(self, lat, lon):
        _, i = self._tree.query([lat, lon * self._lon_scale])
        return self._nodes[self._snap_nodes[i]]

    def find_routes(self, orig, dest, bucket="day"):
        """One shortest-path search per risk weight. Returns the distinct routes found."""
        start, end = self._position[orig], self._position[dest]
        cell_risk = np.array([risk.get(bucket, 0.0) for risk in self._cell_risk])
        edge_risk = cell_risk[self._edge_cell]

        routes = {}
        for weight in RISK_WEIGHTS:
            cost, previous = dijkstra(
                self._matrix(self._lengths * (1 + weight * edge_risk)),
                indices=start, return_predecessors=True,
            )
            if not np.isfinite(cost[end]):
                break  # no route at all

            path = [end]
            while path[-1] != start:
                path.append(previous[path[-1]])
            path = tuple(self._nodes[i] for i in reversed(path))

            if path not in routes:
                distance_m, risk_score, time_s = path_stats(self._G, path, bucket)
                routes[path] = {
                    "path": list(path), "distance_m": distance_m,
                    "risk_score": risk_score, "time_s": time_s,
                }

        return list(routes.values())


def choose_routes(candidates):
    """
    Picks "fastest", plus "safest" and "balanced" when they really differ.
    Without a "safest" entry, the fastest route is already about as safe as it gets.
    """
    fastest = min(candidates, key=lambda c: (c["distance_m"], c["risk_score"]))
    chosen = {"fastest": fastest}
    min_saving = MIN_RISK_SAVING * fastest["risk_score"]

    def within(ratio):
        return [c for c in candidates if c["distance_m"] <= fastest["distance_m"] * ratio]

    safest = min(within(SAFEST_MAX_RATIO), key=lambda c: (c["risk_score"], c["distance_m"]))
    risk_saved = fastest["risk_score"] - safest["risk_score"]
    if risk_saved <= min_saving:
        return chosen

    between = [
        c for c in within(BALANCED_MAX_RATIO)
        if c["distance_m"] < safest["distance_m"]
        and fastest["risk_score"] - c["risk_score"] > min_saving
        and c["risk_score"] - safest["risk_score"] > min_saving
    ]
    if between:
        # Best value: most of the safety gain for the least of the detour
        extra_distance = safest["distance_m"] - fastest["distance_m"]
        chosen["balanced"] = max(between, key=lambda c: (
            (fastest["risk_score"] - c["risk_score"]) / risk_saved
            - (c["distance_m"] - fastest["distance_m"]) / extra_distance
        ))
    chosen["safest"] = safest
    return chosen


def safety_percent(distance_m, risk_score):
    """100 is a route with no known risk; 0 is maximum-risk road the whole way."""
    if distance_m <= 0:
        return 100.0
    average_risk = risk_score / (distance_m / 1000)
    return round(100 * (1 - min(average_risk, 1.0)), 1)
