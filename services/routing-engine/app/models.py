from geoalchemy2 import Geometry
from sqlalchemy.orm import declarative_base
from sqlalchemy import Column, Integer, Float, String

Base = declarative_base()

class RoadSegment(Base):
    __tablename__ = "road_segments"

    id = Column(Integer, primary_key=True)
    osm_id = Column(String, nullable=False, index=True)
    geom = Column(Geometry(geometry_type="LINESTRING", srid=4326), nullable=False)
    length_m = Column(Float, nullable=False)
    highway_type = Column(String, nullable=True)
    base_risk = Column(Float, nullable=False, default=0.0)