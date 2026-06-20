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


def make_weight_fn(alpha=1.0, beta=0.0, bucket="day"):
    """
    Non-mutating, bucket-aware scalarized weight function for shortest-path search.
    Picks risk for the requested time-of-day bucket (day/evening/night) off the
    edge's precomputed risk_by_bucket dict, attached once at graph-load time.
    """
    def weight_fn(u, v, d):
        return min(
            alpha * edge.get("length", 1.0) + beta * edge.get("risk_by_bucket", {}).get(bucket, 0.0)
            for edge in d.values()
        )
    return weight_fn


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