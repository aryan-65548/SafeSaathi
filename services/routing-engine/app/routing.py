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
HEADING_M = 15  # looking this far along a road ignores small kinks at junctions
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


def edge_points(G, u, v):
    """The road from u to v as (lat, lon) points, following its curves."""
    geometry = edge_best(G, u, v).get("geometry")
    if geometry is not None:
        return [(lat, lon) for lon, lat in geometry.coords]
    return [(G.nodes[n]["y"], G.nodes[n]["x"]) for n in (u, v)]


def metres_from(lat, lon, to_lat, to_lon):
    """(north, east) in metres between two points. Ignores the earth's curve, which is fine within a city."""
    return (to_lat - lat) * 111_320, (to_lon - lon) * 111_320 * np.cos(np.radians(lat))


def heading(points):
    """Compass direction from the first point to one about HEADING_M further on."""
    lat, lon = points[0]
    for next_lat, next_lon in points[1:]:
        north, east = metres_from(lat, lon, next_lat, next_lon)
        if np.hypot(north, east) >= HEADING_M:
            break
    return float(np.degrees(np.arctan2(east, north)) % 360)


def turn_between(before, after):
    angle = (after - before + 180) % 360 - 180
    if abs(angle) < 45:
        return "straight"
    if abs(angle) > 150:
        return "uturn"
    return "right" if angle > 0 else "left"


def build_steps(G, path, bucket="day"):
    """
    One step per turn or change of street name, then the arrival. Most of
    Surat's roads have no name, so names alone would hide nearly every turn.
    `path_index` is where the step begins in path_geometry(G, path).
    """
    steps = []
    path_index = 0
    arriving = None  # heading at the end of the previous road
    previous_name = None
    for u, v in zip(path, path[1:]):
        d = edge_best(G, u, v)
        name = d.get("name")
        street = name or d.get("highway", "unnamed road")
        if isinstance(street, list):
            street = street[0]
        if isinstance(name, list):
            name = name[0]
        points = edge_points(G, u, v)
        leaving = heading(points)
        turn = "start" if arriving is None else turn_between(arriving, leaving)

        if turn != "straight" or name != previous_name:
            steps.append({
                "street": street, "turn": turn, "bearing": round(leaving) % 360,
                "distance_m": 0.0, "duration_s": 0.0, "risk": 0.0, "path_index": path_index,
                "lat": G.nodes[u]["y"], "lon": G.nodes[u]["x"],
            })
        length = d.get("length", 0.0)
        steps[-1]["distance_m"] += length
        steps[-1]["duration_s"] += length / 1000 / get_speed(d.get("highway", "")) * 3600
        steps[-1]["risk"] = max(steps[-1]["risk"], d.get("risk_by_bucket", {}).get(bucket, 0.0))
        arriving = (heading(points[::-1]) + 180) % 360
        previous_name = name
        path_index += len(points) - 1

    if steps:
        steps.append({
            "street": steps[-1]["street"], "turn": "arrive", "bearing": round(arriving) % 360,
            "distance_m": 0.0, "duration_s": 0.0, "risk": 0.0, "path_index": path_index,
            "lat": G.nodes[path[-1]]["y"], "lon": G.nodes[path[-1]]["x"],
        })
    for step in steps:
        risk = step["risk"]
        step["distance_m"] = round(step["distance_m"])
        step["duration_s"] = round(step["duration_s"], 1)
        step["risk"] = round(risk, 3)
        step["risk_label"] = (
            " High risk" if risk > 0.7
            else " Moderate risk" if risk > 0.4
            else " Low risk" if risk > 0.15
            else " Safe"
        )
    return steps


def path_geometry(G, path):
    points = [(G.nodes[path[0]]["y"], G.nodes[path[0]]["x"])]
    for u, v in zip(path, path[1:]):
        points.extend(edge_points(G, u, v)[1:])
    # To about 10 cm: navigation sends the path back with every update
    return [[round(float(lat), 6), round(float(lon), 6)] for lat, lon in points]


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
