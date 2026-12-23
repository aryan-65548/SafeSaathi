import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import json
import time
from datetime import datetime, timedelta, timezone

import h3
import numpy as np
import redis
from score_risk_kde import decay
from sqlalchemy import create_engine, text

from app.config import settings
from app.live_risk import UPDATES_CHANNEL
from app.time_buckets import CROSS_BUCKET_WEIGHT, TIME_BUCKETS, get_bucket
from app.trust import MEMORY_DAYS, NEARBY_M, SAME_PERIOD_DAYS, trust_score

STREAM = "incident_reports"
DEAD_LETTER_STREAM = "incident_reports_dead"
GROUP = "risk_workers"
CONSUMER = "worker-1"

BANDWIDTH_M = 500.0
RING_K = 2  # how many H3 rings outward to recompute (covers ~3x bandwidth at res8)
QUEUE_DEPTH_WARNING = 500
RETRY_IDLE_MS = 30_000  # how long a failed message waits before it is retried
MAX_DELIVERIES = 5

r = redis.from_url(settings.redis_url, decode_responses=True)
engine = create_engine(settings.database_url)


class InvalidReport(ValueError):
    """The message can never be processed, so retrying it is pointless."""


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


def parse_report(fields):
    """Reporting-service sends an ISO `occurred_at`; routing-engine sends an epoch `submitted_at`."""
    try:
        lat, lon = float(fields["lat"]), float(fields["lon"])
        severity = float(fields.get("severity_weight", 1.0))
        if "occurred_at" in fields:
            occurred_at = datetime.fromisoformat(fields["occurred_at"])
            if occurred_at.tzinfo:
                occurred_at = occurred_at.astimezone(timezone.utc).replace(tzinfo=None)
        else:
            occurred_at = datetime.utcfromtimestamp(float(fields["submitted_at"]))
    except (KeyError, ValueError, OverflowError, OSError) as e:
        raise InvalidReport(f"malformed report: {e!r}") from e

    # Written so that NaN fails too
    if not (-90 <= lat <= 90 and -180 <= lon <= 180 and 0 < severity <= 5):
        raise InvalidReport(f"out-of-range report: lat={lat} lon={lon} severity={severity}")
    return lat, lon, severity, occurred_at, fields.get("category")


def parse_votes(fields):
    try:
        source_id, upvotes, downvotes = fields["source_id"], int(fields["upvotes"]), int(fields["downvotes"])
    except (KeyError, ValueError) as e:
        raise InvalidReport(f"malformed votes: {e!r}") from e
    if upvotes < 0 or downvotes < 0:
        raise InvalidReport("negative vote count")
    return source_id, upvotes, downvotes


def add_to_cell(conn, h3_index, time_bucket, resolution, delta):
    conn.execute(
        text("""
            INSERT INTO risk_cells (h3_index, time_bucket, resolution, risk_score, updated_at)
            VALUES (:idx, :b, :res, GREATEST(:delta, 0), now())
            ON CONFLICT (h3_index, time_bucket) DO UPDATE
            SET risk_score = GREATEST(risk_cells.risk_score + :delta, 0), updated_at = now()
        """),
        {"idx": h3_index, "b": time_bucket, "res": resolution, "delta": delta},
    )


def change_trust(conn, incident, prior_reports, corroborations, upvotes, downvotes):
    """Saves an incident's new trust and moves the risk around it by the difference."""
    trust = trust_score(incident.established, prior_reports, corroborations, upvotes, downvotes)
    conn.execute(
        text("""
            UPDATE historical_incidents SET trust = :trust, prior_reports = :prior,
                corroborations = :corroborations, upvotes = :up, downvotes = :down
            WHERE id = :id
        """),
        {"trust": trust, "prior": prior_reports, "corroborations": corroborations,
         "up": upvotes, "down": downvotes, "id": incident.id},
    )

    change = (trust - incident.trust) * incident.severity_weight * decay(incident.occurred_at)
    if change == 0:
        return
    incident_bucket = get_bucket(incident.occurred_at)
    cells = affected_cells(incident.lat, incident.lon)
    for cell in cells:
        cell_lat, cell_lon = h3.cell_to_latlng(cell)
        dist_m = haversine_m(cell_lat, cell_lon, incident.lat, incident.lon)
        kernel = float(np.exp(-(dist_m ** 2) / (2 * BANDWIDTH_M ** 2)))
        parent = h3.cell_to_parent(cell, 7)
        for bucket in TIME_BUCKETS:
            weight = 1.0 if bucket == incident_bucket else CROSS_BUCKET_WEIGHT
            delta = kernel * change * weight
            add_to_cell(conn, cell, bucket, 8, delta)
            add_to_cell(conn, parent, bucket, 7, delta * 0.3)  # smaller weight at coarser resolution

    conn.execute(
        text("""
            UPDATE road_segments AS rs
            SET base_risk = rc.risk_score
            FROM risk_cells AS rc
            WHERE rs.h3_res8 = rc.h3_index AND rc.resolution = 8
              AND rc.time_bucket = 'day' AND rc.h3_index = ANY(:cells)
        """),
        {"cells": cells},
    )


def record_incident(source_id, lat, lon, severity_weight, occurred_at, category=None, reporter=None, established=True):
    """
    Saves the incident and raises nearby risk scores in one transaction, along
    with the trust of earlier reports it supports. Returns False, changing
    nothing, if this message was already recorded.
    """
    with engine.begin() as conn:
        inserted = conn.execute(
            text("""
                INSERT INTO historical_incidents
                    (source_id, lat, lon, occurred_at, category, severity_weight, reporter, established, received_at, trust)
                VALUES (:source_id, :lat, :lon, :occurred_at, :category, :severity, :reporter, :established, :now, 0)
                ON CONFLICT (source_id) DO NOTHING
                RETURNING *
            """),
            {"source_id": source_id, "lat": lat, "lon": lon, "occurred_at": occurred_at, "category": category,
             "severity": severity_weight, "reporter": reporter, "established": established, "now": datetime.utcnow()},
        ).fetchone()
        if inserted is None:
            return False

        conn.execute(text("UPDATE historical_incidents SET reporter = NULL WHERE received_at < :cutoff AND reporter IS NOT NULL"),
                     {"cutoff": datetime.utcnow() - timedelta(days=MEMORY_DAYS)})
        # About 1.2 km around: everything within NEARBY_M of a report within NEARBY_M
        lon_margin = 0.011 / max(np.cos(np.radians(lat)), 0.01)
        recent = conn.execute(
            text("""
                SELECT * FROM historical_incidents
                WHERE reporter IS NOT NULL AND abs(lat - :lat) < 0.011 AND abs(lon - :lon) < :lon_margin ORDER BY id
            """),
            {"lat": lat, "lon": lon, "lon_margin": float(lon_margin)},
        ).fetchall()

        def near(a, b):
            # A plain bool: Postgres rejects sums of NumPy ones
            return bool(haversine_m(a.lat, a.lon, b.lat, b.lon) <= NEARBY_M)

        prior = sum(i.reporter == reporter and i.id < inserted.id and near(i, inserted) for i in recent)
        change_trust(conn, inserted, prior, supporters(inserted, recent, near), 0, 0)
        if established and reporter and prior == 0:
            for earlier in recent:
                if earlier.id == inserted.id or earlier.reporter == reporter or not near(earlier, inserted):
                    continue
                # Never fewer than before: a supporter's hash may have been erased since
                support = max(earlier.corroborations, supporters(earlier, recent, near))
                change_trust(conn, earlier, earlier.prior_reports, support, earlier.upvotes, earlier.downvotes)
    return True


def supporters(incident, recent, near):
    """How many other established people reported something near this place and time."""
    return len({
        i.reporter for i in recent
        if i.established and i.reporter != incident.reporter and near(i, incident)
        and abs(i.occurred_at - incident.occurred_at) <= timedelta(days=SAME_PERIOD_DAYS)
    })


def record_votes(source_id, upvotes, downvotes):
    """Applies a report's current vote totals and returns its location."""
    with engine.begin() as conn:
        incident = conn.execute(
            text("SELECT * FROM historical_incidents WHERE source_id = :id FOR UPDATE"), {"id": source_id}).fetchone()
        if incident is None:
            raise LookupError(f"votes arrived before {source_id}")  # retried, in case the report is being retried too
        change_trust(conn, incident, incident.prior_reports, incident.corroborations, upvotes, downvotes)
    return incident.lat, incident.lon


def affected_cells(lat, lon, rings=RING_K):
    return sorted(h3.grid_disk(h3.latlng_to_cell(lat, lon, 8), rings))


def publish_scores(cells):
    """
    Broadcasts the current absolute scores, so receiving an update twice is harmless.
    `risk_score` is raw (for routing); `heatmap_score` is on the 0-1 scale /heatmap uses.
    """
    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT h3_index, time_bucket, risk_score FROM risk_cells
                WHERE resolution = 8 AND h3_index = ANY(:cells)
            """),
            {"cells": cells},
        ).fetchall()
        max_scores = dict(conn.execute(text(
            "SELECT time_bucket, MAX(risk_score) FROM risk_cells WHERE resolution = 8 GROUP BY time_bucket"
        )).fetchall())

    updates = {}
    for row in rows:
        if row.h3_index not in updates:
            coords = [[lng, lat] for lat, lng in h3.cell_to_boundary(row.h3_index)]
            coords.append(coords[0])
            updates[row.h3_index] = {
                "h3_index": row.h3_index,
                "geometry": {"type": "Polygon", "coordinates": [coords]},
                "scores": {},
            }
        max_score = max_scores[row.time_bucket] or 1.0
        updates[row.h3_index]["scores"][row.time_bucket] = {
            "risk_score": row.risk_score,
            "heatmap_score": round(row.risk_score / max_score, 4),
        }
    r.publish(UPDATES_CHANNEL, json.dumps({"cells": list(updates.values())}))


def finish(msg_id):
    # Delete as well as ack: the incident is in Postgres now, and this keeps
    # XLEN equal to the real backlog.
    r.xack(STREAM, GROUP, msg_id)
    r.xdel(STREAM, msg_id)


def dead_letter(msg_id, fields, reason):
    # This stream is kept, so it must not hold the reporter's hash
    fields = {k: v for k, v in fields.items() if k != "reporter"}
    r.xadd(DEAD_LETTER_STREAM, {**fields, "original_id": msg_id, "error": str(reason)[:500]})
    finish(msg_id)
    print(f"  DEAD-LETTERED {msg_id}: {reason}")


def handle_message(msg_id, fields):
    try:
        if fields.get("type") == "votes":
            lat, lon = record_votes(*parse_votes(fields))
            is_new = True
        else:
            lat, lon, severity, occurred_at, category = parse_report(fields)
            # The reporting service may send a report twice, with a new message ID each time
            source_id = fields.get("source_id") or msg_id
            is_new = record_incident(source_id, lat, lon, severity, occurred_at, category,
                                     fields.get("reporter"), fields.get("established", "1") == "1")
        # Also publish for duplicates: the previous attempt may have died
        # between committing and publishing. One ring wider than a single
        # report reaches, as the trust of its neighbours may have changed.
        publish_scores(affected_cells(lat, lon, RING_K + 1))
        finish(msg_id)
        print(f"  {'Recorded' if is_new else 'Already recorded'} {msg_id}")
    except InvalidReport as e:
        dead_letter(msg_id, fields, e)
    except Exception as e:  # noqa: BLE001 - one bad message must not stop the worker
        # Not acked, so retry_stale picks it up again after RETRY_IDLE_MS.
        print(f"  ERROR processing {msg_id}, will retry: {e}")


def retry_stale():
    """Reprocesses messages that failed earlier or were in flight when a worker died."""
    stale = r.xpending_range(STREAM, GROUP, min="-", max="+", count=20, idle=RETRY_IDLE_MS)
    for entry in stale:
        msg_id = entry["message_id"]
        for _, fields in r.xclaim(STREAM, GROUP, CONSUMER, RETRY_IDLE_MS, [msg_id]):
            if entry["times_delivered"] >= MAX_DELIVERIES:
                dead_letter(msg_id, fields, f"failed {entry['times_delivered']} times")
            else:
                handle_message(msg_id, fields)


def poll_once(block_ms=5000):
    retry_stale()

    queue_depth = r.xlen(STREAM)
    if queue_depth > QUEUE_DEPTH_WARNING:
        print(f"  WARNING: queue depth {queue_depth} exceeds {QUEUE_DEPTH_WARNING}")

    for _, entries in r.xreadgroup(GROUP, CONSUMER, {STREAM: ">"}, count=20, block=block_ms) or []:
        for msg_id, fields in entries:
            handle_message(msg_id, fields)


def run():
    ensure_group()
    print("Worker started. Listening on stream...")
    while True:
        try:
            poll_once()
        except redis.exceptions.RedisError as e:
            print(f"  Redis error, retrying: {e}")
            time.sleep(2)


if __name__ == "__main__":
    run()
