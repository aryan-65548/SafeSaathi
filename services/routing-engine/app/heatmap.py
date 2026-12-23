import h3
from sqlalchemy import text

from app.time_buckets import current_bucket


def get_heatmap_geojson(engine, min_lat, min_lon, max_lat, max_lon, resolution, time_bucket=None):
    bucket = time_bucket or current_bucket()
    poly = h3.LatLngPoly([
        (min_lat, min_lon), (min_lat, max_lon), (max_lat, max_lon), (max_lat, min_lon),
    ])
    cells = list(h3.polygon_to_cells(poly, resolution))
    if not cells:
        return {"type": "FeatureCollection", "features": []}

    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT h3_index, risk_score FROM risk_cells
                WHERE resolution = :res AND time_bucket = :bucket AND h3_index = ANY(:cells)
            """),
            {"res": resolution, "bucket": bucket, "cells": cells},
        ).fetchall()
        max_row = conn.execute(
            text("SELECT MAX(risk_score) AS m FROM risk_cells WHERE resolution = :res AND time_bucket = :bucket"),
            {"res": resolution, "bucket": bucket},
        ).fetchone()
        max_score = max_row.m or 1.0

    features = []
    for row in rows:
        boundary = h3.cell_to_boundary(row.h3_index)
        coords = [[lng, lat] for lat, lng in boundary]
        coords.append(coords[0])
        normalized = min(row.risk_score / max_score, 1.0) if max_score else 0.0
        features.append({
            "type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": [coords]},
            "properties": {"h3_index": row.h3_index, "risk_score": round(normalized, 4)},
        })

    return {"type": "FeatureCollection", "features": features, "time_bucket": bucket}
