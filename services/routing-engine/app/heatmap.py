import h3
from sqlalchemy import text


def get_heatmap_geojson(engine, min_lat, min_lon, max_lat, max_lon, resolution):
    poly = h3.LatLngPoly([
        (min_lat, min_lon),
        (min_lat, max_lon),
        (max_lat, max_lon),
        (max_lat, min_lon),
    ])
    cells = list(h3.polygon_to_cells(poly, resolution))

    if not cells:
        return {"type": "FeatureCollection", "features": []}

    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT h3_index, risk_score
                FROM risk_cells
                WHERE resolution = :res AND h3_index = ANY(:cells)
            """),
            {"res": resolution, "cells": cells},
        ).fetchall()

    features = []
    for row in rows:
        boundary = h3.cell_to_boundary(row.h3_index)
        coords = [[lng, lat] for lat, lng in boundary]
        coords.append(coords[0])  # close the polygon ring
        features.append({
            "type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": [coords]},
            "properties": {"h3_index": row.h3_index, "risk_score": row.risk_score},
        })

    return {"type": "FeatureCollection", "features": features}