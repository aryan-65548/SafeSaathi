from datetime import datetime
from sqlalchemy import Column, ForeignKey, Integer, SmallInteger, String, Float, Boolean, DateTime, Text, JSON
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class IncidentReportModel(Base):
    __tablename__ = "incident_reports_service"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=True) # Nullable if reporting anonymously
    anonymous = Column(Boolean, default=False)
    
    raw_text = Column(Text, nullable=False)
    redacted_text = Column(Text, nullable=True)
    
    category = Column(String(50), nullable=False) # harassment/theft/assault/stalking/eve-teasing/SOS
    severity = Column(Integer, default=3) # 1-5
    
    lat = Column(Float, nullable=False)
    lon = Column(Float, nullable=False)
    
    upvotes = Column(Integer, default=0, nullable=False)
    downvotes = Column(Integer, default=0, nullable=False)
    
    timeline = Column(JSON, nullable=True) # Extracted who/what/where/when structured data
    occurred_at = Column(DateTime, nullable=True)  # UTC, as reported by the user
    created_at = Column(DateTime, default=datetime.utcnow)


class ReportVote(Base):
    __tablename__ = "report_votes"

    report_id = Column(Integer, ForeignKey("incident_reports_service.id", ondelete="CASCADE"), primary_key=True)
    user_id = Column(Integer, primary_key=True)
    value = Column(SmallInteger, nullable=False)  # 1 or -1
    established = Column(Boolean, default=True, nullable=False)  # see reporter.is_established
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class OutboxEvent(Base):
    """A message waiting to be sent to the risk worker. Deleted once sent."""
    __tablename__ = "outbox_events"

    id = Column(Integer, primary_key=True)
    payload = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
