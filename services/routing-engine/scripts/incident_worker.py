import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import json
import time
import h3
import numpy as np
import redis
from sqlalchemy import create_engine, text
from app.config import settings
from app.time_buckets import TIME_BUCKETS, CROSS_BUCKET_WEIGHT, get_bucket
from datetime import datetime

STREAM = "incident_reports"
GROUP = "risk_workers"
CONSUMER = "worker-1"
PUBSUB_CHANNEL = "heatmap_updates"

BANDWIDTH_M = 500.0
RING_K = 2  # how many H3 rings outward to recompute (covers ~3x bandwidth at res8)
QUEUE_DEPTH_WARNING = 500

r = redis.from_url(settings.redis_url, decode_responses=True)
engine = create_engine(settings.database_url)


def haversine_m(lat1, lon1, lat2, lon2):
    R = 6371000.0
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dlambda = np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(phi1) * np.cos(phi2) * np.sin(dlambda / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(a))


def ensure_group():
    try:
        r.xgroup_create(STREAM, GROUP, id="0", mkstream=True)
        print(f"Created consumer group '{GROUP}' on stream '{STREAM}'")
    except redis.exceptions.ResponseError as e:
        if "BUSYGROUP" not in str(e):
            raise


def upsert_cell_delta(conn, h3_index, resolution, delta):
    existing = conn.execute(
        text("SELECT risk_score FROM risk_cells WHERE h3_index = :idx"),
        {"idx": h3_index},
    ).fetchone()
    if existing:
        new_score = existing.risk_score + delta
        conn.execute(
            text("UPDATE risk_cells SET risk_score = :s, updated_at = now() WHERE h3_index = :idx"),
            {"s": new_score, "idx": h3_index},
        )
    else:
        new_score = delta
        conn.execute(
            text("""
                INSERT INTO risk_cells (h3_index, resolution, risk_score, updated_at)
                VALUES (:idx, :res, :s, now())
            """),
            {"idx": h3_index, "res": resolution, "s": new_score},
        )
    return new_score


def process_incident(lat, lon, severity_weight):
    center_cell = h3.latlng_to_cell(lat, lon, 8)
    affected_cells = h3.grid_disk(center_cell, RING_K)

    updated = []
    with engine.begin() as conn:
        for cell in affected_cells:
            cell_lat, cell_lon = h3.cell_to_latlng(cell)
            dist_m = haversine_m(cell_lat, cell_lon, lat, lon)
            kernel = float(np.exp(-(dist_m ** 2) / (2 * BANDWIDTH_M ** 2)))
            delta = kernel * severity_weight
            if delta < 1e-4:
                continue
            new_score = upsert_cell_delta(conn, cell, 8, delta)
            updated.append((cell, new_score))

            parent = h3.cell_to_parent(cell, 7)
            upsert_cell_delta(conn, parent, 7, delta * 0.3)  # smaller weight at coarser resolution

        # Update base_risk on road segments sitting in the touched res8 cells
        if updated:
            cell_ids = [c for c, _ in updated]
            conn.execute(
                text("""
                    UPDATE road_segments AS rs
                    SET base_risk = rc.risk_score
                    FROM risk_cells AS rc
                    WHERE rs.h3_res8 = rc.h3_index AND rc.resolution = 8 AND rc.h3_index = ANY(:cells)
                """),
                {"cells": cell_ids},
            )

    for cell, score in updated:
        boundary = h3.cell_to_boundary(cell)
        coords = [[lng, lat_] for lat_, lng in boundary]
        coords.append(coords[0])
        r.publish(PUBSUB_CHANNEL, json.dumps({
            "h3_index": cell,
            "resolution": 8,
            "risk_score": score,
            "geometry": {"type": "Polygon", "coordinates": [coords]},
        }))

    print(f"  Updated {len(updated)} cells from incident at ({lat:.4f}, {lon:.4f})")

def upsert_cell_delta(conn, h3_index, time_bucket, resolution, delta):
    existing = conn.execute(
        text("SELECT risk_score FROM risk_cells WHERE h3_index = :idx AND time_bucket = :b"),
        {"idx": h3_index, "b": time_bucket},
    ).fetchone()
    if existing:
        new_score = existing.risk_score + delta
        conn.execute(
            text("UPDATE risk_cells SET risk_score = :s, updated_at = now() WHERE h3_index = :idx AND time_bucket = :b"),
            {"s": new_score, "idx": h3_index, "b": time_bucket},
        )
    else:
        new_score = delta
        conn.execute(
            text("""
                INSERT INTO risk_cells (h3_index, time_bucket, resolution, risk_score, updated_at)
                VALUES (:idx, :b, :res, :s, now())
            """),
            {"idx": h3_index, "b": time_bucket, "res": resolution, "s": new_score},
        )
    return new_score


def process_incident(lat, lon, severity_weight, occurred_at):
    center_cell = h3.latlng_to_cell(lat, lon, 8)
    affected_cells = h3.grid_disk(center_cell, RING_K)
    incident_bucket = get_bucket(occurred_at)

    updated = []
    with engine.begin() as conn:
        for cell in affected_cells:
            cell_lat, cell_lon = h3.cell_to_latlng(cell)
            dist_m = haversine_m(cell_lat, cell_lon, lat, lon)
            kernel = float(np.exp(-(dist_m ** 2) / (2 * BANDWIDTH_M ** 2)))
            if kernel < 1e-4:
                continue

            for bucket in TIME_BUCKETS:
                weight = 1.0 if bucket == incident_bucket else CROSS_BUCKET_WEIGHT
                delta = kernel * severity_weight * weight
                new_score = upsert_cell_delta(conn, cell, bucket, 8, delta)
                if bucket == incident_bucket:
                    updated.append((cell, new_score))

                parent = h3.cell_to_parent(cell, 7)
                upsert_cell_delta(conn, parent, bucket, 7, delta * 0.3)

        if updated:
            cell_ids = [c for c, _ in updated]
            conn.execute(
                text("""
                    UPDATE road_segments AS rs
                    SET base_risk = rc.risk_score
                    FROM risk_cells AS rc
                    WHERE rs.h3_res8 = rc.h3_index AND rc.resolution = 8
                      AND rc.time_bucket = 'day' AND rc.h3_index = ANY(:cells)
                """),
                {"cells": cell_ids},
            )

    for cell, score in updated:
        boundary = h3.cell_to_boundary(cell)
        coords = [[lng, lat_] for lat_, lng in boundary]
        coords.append(coords[0])
        r.publish(PUBSUB_CHANNEL, json.dumps({
            "h3_index": cell,
            "resolution": 8,
            "time_bucket": incident_bucket,
            "risk_score": score,
            "geometry": {"type": "Polygon", "coordinates": [coords]},
        }))

    print(f"  Updated {len(updated)} cells (bucket={incident_bucket}) from incident at ({lat:.4f}, {lon:.4f})")


def run():
    ensure_group()
    print("Worker started. Listening on stream...")
    while True:
        queue_depth = r.xlen(STREAM)
        if queue_depth > QUEUE_DEPTH_WARNING:
            print(f"  WARNING: queue depth {queue_depth} exceeds {QUEUE_DEPTH_WARNING}")

        messages = r.xreadgroup(GROUP, CONSUMER, {STREAM: ">"}, count=20, block=5000)
        if not messages:
            continue

        for stream_name, entries in messages:
            for msg_id, fields in entries:
                try:
                    lat = float(fields["lat"])
                    lon = float(fields["lon"])
                    severity = float(fields.get("severity_weight", 1.0))
                    submitted_ts = float(fields.get("submitted_at", time.time()))
                    occurred_at = datetime.utcfromtimestamp(submitted_ts)
                    process_incident(lat, lon, severity, occurred_at)
                    process_incident(lat, lon, severity)
                    r.xack(STREAM, GROUP, msg_id)
                except Exception as e:
                    print(f"  ERROR processing {msg_id}: {e}")
                    # Deliberately not ACKing on failure — message stays pending
                    # and can be claimed/retried, rather than silently lost.


if __name__ == "__main__":
    run()