import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import h3
import numpy as np
from datetime import datetime
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.config import settings
from app.models import RoadSegment, RiskCell, HistoricalIncident

engine = create_engine(settings.database_url)
Session = sessionmaker(bind=engine)

BANDWIDTH_M = 500.0
HALF_LIFE_DAYS = 180.0
DECAY_LAMBDA = np.log(2) / HALF_LIFE_DAYS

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
    inc_weight = np.array([i.severity_weight for i in incidents])
    inc_age_days = np.array([(now - i.occurred_at).days for i in incidents])
    inc_effective_weight = inc_weight * np.exp(-DECAY_LAMBDA * inc_age_days)

    res8_cells = sorted({
        row[0] for row in session.query(RoadSegment.h3_res8)
        .filter(RoadSegment.h3_res8.isnot(None)).distinct()
    })
    print(f"Scoring {len(res8_cells)} res8 cells against {len(incidents)} incidents...")

    res8_scores = {}
    for idx, cell in enumerate(res8_cells):
        lat, lon = h3.cell_to_latlng(cell)
        dist_m = haversine_m(lat, lon, inc_lat, inc_lon)
        kernel = np.exp(-(dist_m ** 2) / (2 * BANDWIDTH_M ** 2))
        res8_scores[cell] = float(np.sum(kernel * inc_effective_weight))
        if idx % 200 == 0:
            print(f"  {idx}/{len(res8_cells)} cells scored...")

    max_score = max(res8_scores.values()) or 1.0
    for cell in res8_scores:
        res8_scores[cell] /= max_score

    for cell, s in res8_scores.items():
        existing = session.get(RiskCell, cell)
        if existing:
            existing.risk_score = s
            existing.updated_at = now
        else:
            session.add(RiskCell(h3_index=cell, resolution=8, risk_score=s, updated_at=now))
    session.commit()

    res7_groups = {}
    for cell, s in res8_scores.items():
        parent = h3.cell_to_parent(cell, 7)
        res7_groups.setdefault(parent, []).append(s)

    for parent, scores in res7_groups.items():
        avg_score = sum(scores) / len(scores)
        existing = session.get(RiskCell, parent)
        if existing:
            existing.risk_score = avg_score
            existing.updated_at = now
        else:
            session.add(RiskCell(h3_index=parent, resolution=7, risk_score=avg_score, updated_at=now))
    session.commit()

    session.execute(text("""
        UPDATE road_segments AS rs
        SET base_risk = rc.risk_score
        FROM risk_cells AS rc
        WHERE rs.h3_res8 = rc.h3_index AND rc.resolution = 8
    """))
    session.commit()
    session.close()
    print("Risk scoring complete.")

if __name__ == "__main__":
    score()