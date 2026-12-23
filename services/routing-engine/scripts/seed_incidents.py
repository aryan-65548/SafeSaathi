import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import random
from datetime import datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.models import HistoricalIncident

engine = create_engine(settings.database_url)
Session = sessionmaker(bind=engine)

LAT_MIN, LAT_MAX = 21.10, 21.25
LON_MIN, LON_MAX = 72.75, 72.90

HOTSPOTS = [
    (21.2055, 72.8311),  # Railway station area
    (21.1959, 72.8307),  # Market / Sahara Darwaja area
    (21.1865, 72.8350),  # Ring Road
    (21.1340, 72.7768),  # Vesu
    (21.1865, 72.7773),  # Adajan
]

CATEGORIES = ["harassment", "theft", "assault", "stalking", "eve-teasing"]

def random_point():
    if random.random() < 0.7:
        lat0, lon0 = random.choice(HOTSPOTS)
        return random.gauss(lat0, 0.006), random.gauss(lon0, 0.006)
    return random.uniform(LAT_MIN, LAT_MAX), random.uniform(LON_MIN, LON_MAX)

def seed(n=3000):
    session = Session()
    now = datetime.utcnow()
    for i in range(n):
        lat, lon = random_point()
        days_ago = random.uniform(0, 730)
        session.add(HistoricalIncident(
            lat=lat,
            lon=lon,
            occurred_at=now - timedelta(days=days_ago),
            category=random.choice(CATEGORIES),
            severity_weight=random.choice([1.0, 1.5, 2.0, 3.0]),
        ))
        if i % 500 == 0:
            session.commit()
            print(f"Seeded {i}...")
    session.commit()
    session.close()
    print(f"Done. Seeded {n} synthetic historical incidents.")

if __name__ == "__main__":
    seed()