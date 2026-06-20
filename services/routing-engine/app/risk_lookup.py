import h3
from sqlalchemy import create_engine, text
from app.config import settings
from app.time_buckets import TIME_BUCKETS


def load_risk_lookup():
    engine = create_engine(settings.database_url)
    with engine.connect() as conn:
        rows = conn.execute(text(
            "SELECT h3_index, time_bucket, risk_score FROM risk_cells WHERE resolution = 8"
        )).fetchall()
    lookup = {}
    for row in rows:
        lookup.setdefault(row.h3_index, {})[row.time_bucket] = row.risk_score
    return lookup


def attach_risk_to_graph(G, risk_lookup):
    matched = 0
    for u, v, k, data in G.edges(keys=True, data=True):
        if "geometry" in data:
            midpoint = data["geometry"].interpolate(0.5, normalized=True)
            lat, lon = midpoint.y, midpoint.x
        else:
            lat = (G.nodes[u]["y"] + G.nodes[v]["y"]) / 2
            lon = (G.nodes[u]["x"] + G.nodes[v]["x"]) / 2
        cell = h3.latlng_to_cell(lat, lon, 8)
        bucket_scores = risk_lookup.get(cell, {})
        if bucket_scores:
            matched += 1
        data["risk_by_bucket"] = {b: bucket_scores.get(b, 0.0) for b in TIME_BUCKETS}
    print(f"Attached risk: {matched}/{G.number_of_edges()} edges landed in a scored cell")
    return G
