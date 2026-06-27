import itertools
import random
import networkx as nx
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
        
        def weight_fn(u, v, _):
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
