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

        lengths = np.array([data.get("length", 1.0) for data in shortest.values()], dtype=float)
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
