from datetime import datetime
from geoalchemy2 import Geometry
from sqlalchemy.orm import declarative_base
from sqlalchemy import Column, Integer, Float, String, DateTime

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

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    email = Column(String, nullable=False, unique=True, index=True)
    hashed_password = Column(String, nullable=False)
    role = Column(String, nullable=False, default="user")  # user | ngo_admin | responder
    failed_login_attempts = Column(Integer, nullable=False, default=0)
    locked_until = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False, index=True)
    token_hash = Column(String, nullable=False, unique=True, index=True)
    revoked = Column(Integer, nullable=False, default=0)  # 0/1, simple bool-as-int for portability
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=False)