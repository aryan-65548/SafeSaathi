import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import h3
from shapely import wkb
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.models import RoadSegment

engine = create_engine(settings.database_url)
Session = sessionmaker(bind=engine)

def backfill():
    session = Session()
    segments = session.query(RoadSegment).all()
    print(f"Backfilling H3 cells for {len(segments)} segments...")

    for i, seg in enumerate(segments):
        line = wkb.loads(bytes(seg.geom.data))
        midpoint = line.interpolate(0.5, normalized=True)
        seg.h3_res7 = h3.latlng_to_cell(midpoint.y, midpoint.x, 7)
        seg.h3_res8 = h3.latlng_to_cell(midpoint.y, midpoint.x, 8)
        if i % 1000 == 0:
            session.commit()
            print(f"  {i} done...")

    session.commit()
    session.close()
    print("Backfill complete.")

if __name__ == "__main__":
    backfill()