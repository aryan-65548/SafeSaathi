from datetime import datetime

from geoalchemy2 import Geometry
from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, true
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class RoadSegment(Base):
    __tablename__ = "road_segments"

    id = Column(Integer, primary_key=True)
    osm_id = Column(String, nullable=False, index=True)
    geom = Column(Geometry(geometry_type="LINESTRING", srid=4326), nullable=False)
    length_m = Column(Float, nullable=False)
    highway_type = Column(String, nullable=True)
    base_risk = Column(Float, nullable=False, default=0.0)
    h3_res7 = Column(String, nullable=True, index=True)
    h3_res8 = Column(String, nullable=True, index=True)


class RiskCell(Base):
    __tablename__ = "risk_cells"

    h3_index = Column(String, primary_key=True)
    time_bucket = Column(String, primary_key=True, default="day")
    resolution = Column(Integer, nullable=False)
    risk_score = Column(Float, nullable=False, default=0.0)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class HistoricalIncident(Base):
    __tablename__ = "historical_incidents"

    id = Column(Integer, primary_key=True)
    lat = Column(Float, nullable=False)
    lon = Column(Float, nullable=False)
    occurred_at = Column(DateTime, nullable=False)
    category = Column(String, nullable=True)
    severity_weight = Column(Float, nullable=False, default=1.0)
    source_id = Column(String, nullable=True, unique=True)  # Redis stream ID; NULL for seeded rows

    # How far a live report is believed, from 0 to 1; see app/trust.py. Seeded rows count in full.
    trust = Column(Float, nullable=False, default=1.0, server_default="1")
    reporter = Column(String, nullable=True)  # keyed hash, erased after trust.MEMORY_DAYS
    established = Column(Boolean, nullable=False, default=True, server_default=true())
    received_at = Column(DateTime, nullable=True, index=True)  # NULL for seeded rows
    prior_reports = Column(Integer, nullable=False, default=0, server_default="0")
    corroborations = Column(Integer, nullable=False, default=0, server_default="0")
    upvotes = Column(Integer, nullable=False, default=0, server_default="0")
    downvotes = Column(Integer, nullable=False, default=0, server_default="0")
