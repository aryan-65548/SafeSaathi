import itertools
import networkx as nx
import random
import numpy as np

SPEED_MAP = {
    "motorway": 80, "trunk": 60, "primary": 50,
    "secondary": 40, "tertiary": 30, "residential": 20,
    "unclassified": 20, "service": 10, "living_street": 10,
}
DEFAULT_SPEED_KMH = 20


def get_speed(highway_type) -> float:
    if isinstance(highway_type, list):
        highway_type = highway_type[0]
    return SPEED_MAP.get(highway_type, DEFAULT_SPEED_KMH)


def edge_best(G, u, v):
    edges = G.get_edge_data(u, v)
    return min(edges.values(), key=lambda d: d.get("length", 1.0))


def path_stats(G, path, bucket="day"):
    total_length = 0.0
    total_risk = 0.0
    total_time_s = 0.0
    for i in range(len(path) - 1):
        d = edge_best(G, path[i], path[i + 1])
        length = d.get("length", 0.0)
        risk = d.get("risk_by_bucket", {}).get(bucket, 0.0)
        speed = get_speed(d.get("highway", ""))
        total_length += length
        total_risk += risk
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

        # Merge consecutive edges on the same street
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
                "🔴 High risk" if risk > 0.7
                else "🟠 Moderate risk" if risk > 0.4
                else "🟡 Low risk" if risk > 0.15
                else "🟢 Safe"
            ),
            "lat": G.nodes[path[i]]["y"],
            "lon": G.nodes[path[i]]["x"],
        })
        i = j

    return steps


def path_geometry(G, path):
    return [[float(G.nodes[n]["y"]), float(G.nodes[n]["x"])] for n in path]

def k_diverse_routes(G, G_simple, orig, dest, bucket="day", k=6, penalty_factor=3.0):
    """
    Generates k diverse candidate routes via iterative edge-penalization
    ("plateau method") instead of true Yen's k-shortest-simple-paths.
    Yen's algorithm proved too slow on this graph (~13s/request at 221k
    edges) since it effectively reruns a constrained search per candidate.
    This approach costs only k independent Dijkstra runs: find a path,
    penalize its edges, search again — each iteration is pushed toward a
    genuinely different route without Yen's combinatorial overhead.
    """
    weights = {(u, v): d["length"] for u, v, d in G_simple.edges(data=True)}

    def weight_fn(u, v, _):
        return weights.get((u, v), 1.0)

    candidates = []
    seen_paths = set()

    for _ in range(k):
        try:
            path = nx.shortest_path(G_simple, orig, dest, weight=weight_fn)
        except nx.NetworkXNoPath:
            break

        path_key = tuple(path)
        if path_key in seen_paths:
            break
        seen_paths.add(path_key)

        distance_m, risk_score, time_s = path_stats(G, path, bucket)
        candidates.append({
            "path": path,
            "distance_m": distance_m,
            "risk_score": risk_score,
            "time_s": time_s,
        })

        for u, v in zip(path[:-1], path[1:]):
            if (u, v) in weights:
                weights[(u, v)] *= penalty_factor

    return candidates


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
        if H.has_edge(u, v):
            if length < H[u][v]["length"]:
                H[u][v]["length"] = length
        else:
            H.add_edge(u, v, length=length)
    return H

def safest_single_route(G, orig, dest, bucket="day", beta=3000.0):
    """
    One dedicated, heavily risk-weighted search — guarantees a genuinely
    risk-minimized candidate exists in the pool, rather than hoping the
    distance-diversified k_diverse_routes candidates happen to include one.
    Runs directly on the MultiDiGraph (fine for plain shortest_path, unlike
    Yen's algorithm which required the collapsed simple graph).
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
    independent safety_pct — rather than comparing only the 3 variants
    returned for one specific trip (which made "fastest" land at an
    uninformative flat 0% almost every time, since it's near-guaranteed
    to be the riskiest of just three self-selected options).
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