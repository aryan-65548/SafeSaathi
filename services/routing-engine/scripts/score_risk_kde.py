import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from datetime import datetime

import h3
import numpy as np
import redis
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.live_risk import RELOAD_CHANNEL
from app.models import HistoricalIncident, RiskCell, RoadSegment
from app.time_buckets import CROSS_BUCKET_WEIGHT, TIME_BUCKETS, get_bucket

engine = create_engine(settings.database_url)
Session = sessionmaker(bind=engine)

BANDWIDTH_M = 500.0
HALF_LIFE_DAYS = 180.0
DECAY_LAMBDA = np.log(2) / HALF_LIFE_DAYS


def decay(occurred_at, now=None):
    """How much an incident still counts: 1.0 today, half after HALF_LIFE_DAYS."""
    age_days = max(((now or datetime.utcnow()) - occurred_at).days, 0)
    return float(np.exp(-DECAY_LAMBDA * age_days))


def haversine_m(lat1, lon1, lat2, lon2):
    R = 6371000.0
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dlambda = np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(phi1) * np.cos(phi2) * np.sin(dlambda / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(a))


def score():
    session = Session()
    now = datetime.utcnow()

    incidents = session.query(HistoricalIncident).all()
    if not incidents:
        print("No incidents found — run scripts/seed_incidents.py first.")
        return

    inc_lat = np.array([i.lat for i in incidents])
    inc_lon = np.array([i.lon for i in incidents])
    inc_decay_weight = np.array([i.severity_weight * i.trust * decay(i.occurred_at, now) for i in incidents])
    inc_bucket = np.array([get_bucket(i.occurred_at) for i in incidents])

    res8_cells = sorted({
        row[0] for row in session.query(RoadSegment.h3_res8)
        .filter(RoadSegment.h3_res8.isnot(None)).distinct()
    })
    print(f"Scoring {len(res8_cells)} res8 cells x {len(TIME_BUCKETS)} buckets...")

    res8_scores = {bucket: {} for bucket in TIME_BUCKETS}

    for idx, cell in enumerate(res8_cells):
        lat, lon = h3.cell_to_latlng(cell)
        dist_m = haversine_m(lat, lon, inc_lat, inc_lon)
        spatial_kernel = np.exp(-(dist_m ** 2) / (2 * BANDWIDTH_M ** 2))

        for bucket in TIME_BUCKETS:
            temporal_match = np.where(inc_bucket == bucket, 1.0, CROSS_BUCKET_WEIGHT)
            score_val = float(np.sum(spatial_kernel * inc_decay_weight * temporal_match))
            res8_scores[bucket][cell] = score_val

        if idx % 200 == 0:
            print(f"  {idx}/{len(res8_cells)} cells scored...")

    now_ts = datetime.utcnow()
    for bucket in TIME_BUCKETS:
        for cell, s in res8_scores[bucket].items():
            existing = session.get(RiskCell, (cell, bucket))
            if existing:
                existing.risk_score = s
                existing.updated_at = now_ts
            else:
                session.add(RiskCell(h3_index=cell, time_bucket=bucket, resolution=8, risk_score=s, updated_at=now_ts))
    session.commit()

    for bucket in TIME_BUCKETS:
        res7_groups = {}
        for cell, s in res8_scores[bucket].items():
            parent = h3.cell_to_parent(cell, 7)
            res7_groups.setdefault(parent, []).append(s)
        for parent, scores in res7_groups.items():
            avg_score = sum(scores) / len(scores)
            existing = session.get(RiskCell, (parent, bucket))
            if existing:
                existing.risk_score = avg_score
                existing.updated_at = now_ts
            else:
                session.add(RiskCell(h3_index=parent, time_bucket=bucket, resolution=7, risk_score=avg_score, updated_at=now_ts))
    session.commit()

    # base_risk on road_segments reflects "day" bucket only — a debug/reference snapshot
    session.execute(text("""
        UPDATE road_segments AS rs
        SET base_risk = rc.risk_score
        FROM risk_cells AS rc
        WHERE rs.h3_res8 = rc.h3_index AND rc.resolution = 8 AND rc.time_bucket = 'day'
    """))
    session.commit()
    session.close()
    redis.from_url(settings.redis_url).publish(RELOAD_CHANNEL, "rescored")
    print("Bucketed risk scoring complete.")


if __name__ == "__main__":
    score()
