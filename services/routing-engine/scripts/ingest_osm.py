import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import h3
import osmnx as ox
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.models import RoadSegment

engine = create_engine(settings.database_url)
Session = sessionmaker(bind=engine)

def ingest_surat():
    print("Downloading Surat road network from OSM...")
    G = ox.graph_from_place("Surat, Gujarat, India", network_type="drive")
    gdf_edges = ox.graph_to_gdfs(G, nodes=False, edges=True)

    session = Session()
    count = 0
    for _, row in gdf_edges.iterrows():
        midpoint = row["geometry"].interpolate(0.5, normalized=True)
        segment = RoadSegment(
            osm_id=str(row.get("osmid", "unknown")),
            geom=f"SRID=4326;{row['geometry'].wkt}",
            length_m=row.get("length", 0.0),
            highway_type=str(row.get("highway", "")),
            h3_res7=h3.latlng_to_cell(midpoint.y, midpoint.x, 7),
            h3_res8=h3.latlng_to_cell(midpoint.y, midpoint.x, 8),
        )
        session.add(segment)
        count += 1
        if count % 500 == 0:
            session.commit()
            print(f"Committed {count} segments...")
    session.commit()
    session.close()
    print(f"Done. Ingested {count} road segments.")

if __name__ == "__main__":
    ingest_surat()