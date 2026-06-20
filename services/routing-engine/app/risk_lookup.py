import h3
import numpy as np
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
    # Normalize using a 95th-percentile cap rather than the raw max — a
    # single outlier cell (e.g. repeated test pokes at one coordinate)
    # would otherwise dominate the denominator and flatten every other
    # cell's relative risk toward zero. Anything above the cap clips to 1.0.
    bucket_pool = {b: [] for b in TIME_BUCKETS}
    for cell_scores in risk_lookup.values():
        for b, score in cell_scores.items():
            if score > 0:
                bucket_pool[b].append(score)

    bucket_cap = {}
    for b in TIME_BUCKETS:
        scores = bucket_pool[b]
        cap = float(np.percentile(scores, 95)) if scores else 1.0
        bucket_cap[b] = cap if cap > 0 else 1.0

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
        data["risk_by_bucket"] = {
            b: min(bucket_scores.get(b, 0.0) / bucket_cap[b], 1.0) for b in TIME_BUCKETS
        }
    print(f"Attached risk: {matched}/{G.number_of_edges()} edges landed in a scored cell")
    return G
