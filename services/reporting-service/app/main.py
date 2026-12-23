import re
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional
from fastapi import BackgroundTasks, FastAPI, Depends, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import AwareDatetime, BaseModel, Field, field_validator
from sqlalchemy.orm import Session
import redis

from app.config import settings
from app.models import IncidentReportModel, OutboxEvent, ReportVote
from app.outbox import SessionLocal, publish_pending, r_client, retry_until
from app.reporter import is_established, reporter_fields
from app.token_verify import get_current_user
from app.nlp_engine import CATEGORIES, redact_pii, classify_incident, extract_timeline
from app.pdf import build_report_pdf

@asynccontextmanager
async def lifespan(app: FastAPI):
    stopped = threading.Event()
    threading.Thread(target=retry_until, args=(stopped,), daemon=True).start()
    yield
    stopped.set()

app = FastAPI(title="SafeSaathi Incident Reporting Service", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

REPORTS_PER_HOUR = 10

Category = Literal[tuple(CATEGORIES)]

# Pydantic schemas
class IncidentReportCreate(BaseModel):
    raw_text: str = Field(max_length=5000)
    lat: float = Field(ge=-90, le=90, allow_inf_nan=False)
    lon: float = Field(ge=-180, le=180, allow_inf_nan=False)
    anonymous: bool = True
    category: Optional[Category] = None  # the reporter's own choice; detected from the text if left out
    occurred_at: Optional[AwareDatetime] = None  # now, if left out

    @field_validator("raw_text")
    @classmethod
    def clean_text(cls, value):
        # Invisible control characters break the database and PDF export
        value = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", " ", value).strip()
        if not value:
            raise ValueError("Please describe what happened")
        return value

    @field_validator("occurred_at")
    @classmethod
    def check_time(cls, value):
        if value is None:
            return None
        now = datetime.now(timezone.utc)
        if value > now + timedelta(minutes=5):  # allows for a slightly fast clock
            raise ValueError("The incident time can't be in the future")
        if value < now - timedelta(days=365):
            raise ValueError("Only incidents from the last year can be reported")
        return min(value, now)

def public_location(report: IncidentReportModel):
    """Rounded to about 100 m, so a report doesn't point at someone's front door."""
    return round(report.lat, 3), round(report.lon, 3)

def public_time(report: IncidentReportModel):
    """To the hour: an exact time and place can identify the person who reported it."""
    return (report.occurred_at or report.created_at).replace(minute=0, second=0, microsecond=0)

def redacted_view(report: IncidentReportModel):
    """
    The text and timeline that are safe to show other users. Computed on read
    because older rows have a stored timeline built from the unredacted text.
    """
    text = redact_pii(report.redacted_text or "")
    return text, extract_timeline(text)

@app.get("/health")
def health_check():
    return {"status": "ok", "service": "reporting-service"}

def limit_reports(user: dict = Depends(get_current_user)):
    """Stops floods. Skipped if Redis is down: real reports matter more, and trust scoring still applies."""
    key = f"report-limit:{reporter_fields(user)['reporter']}"
    try:
        with r_client.pipeline() as pipe:
            pipe.set(key, 0, ex=3600, nx=True)
            pipe.incr(key)
            count = pipe.execute()[1]
    except redis.RedisError:
        return
    if count > REPORTS_PER_HOUR:
        raise HTTPException(429, "You've sent several reports in the last hour. Please try again later. In danger, call 112.")

@app.post("/incidents/report", status_code=201, dependencies=[Depends(limit_reports)])
def report_incident(
    payload: IncidentReportCreate,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    user_payload: dict = Depends(get_current_user)
):
    # Determine associated user ID if not anonymous
    assoc_user_id = None
    if not payload.anonymous and user_payload:
        assoc_user_id = user_payload.get("user_id")

    # NLP processing pipeline
    redacted = redact_pii(payload.raw_text)
    nlp_results = classify_incident(payload.raw_text, payload.category)
    timeline_extracted = extract_timeline(redacted)

    now = datetime.utcnow()
    occurred_at = payload.occurred_at.astimezone(timezone.utc).replace(tzinfo=None) if payload.occurred_at else now

    # Save to database
    report = IncidentReportModel(
        user_id=assoc_user_id,
        anonymous=payload.anonymous,
        raw_text=payload.raw_text,
        redacted_text=redacted,
        category=nlp_results["category"],
        severity=nlp_results["severity"],
        lat=payload.lat,
        lon=payload.lon,
        timeline=timeline_extracted,
        occurred_at=occurred_at,
        created_at=now
    )
    db.add(report)
    db.flush()  # assigns the ID
    db.add(OutboxEvent(payload={
        "source_id": f"report-{report.id}",
        "lat": str(payload.lat),
        "lon": str(payload.lon),
        "category": nlp_results["category"],
        "severity_weight": str(float(nlp_results["severity"])),
        "occurred_at": occurred_at.isoformat(),
        **reporter_fields(user_payload),
    }))
    db.commit()
    background.add_task(publish_pending)

    return {
        "id": report.id,
        "category": report.category,
        "category_confident": nlp_results["confident"],
        "severity": report.severity,
        "redacted_text": report.redacted_text,
        "timeline": report.timeline,
        "upvotes": report.upvotes,
        "downvotes": report.downvotes
    }

@app.get("/incidents")
def list_incidents(
    limit: int = Query(50, ge=1, le=100),
    before: Optional[int] = Query(None, description="Only reports older than this ID, for loading the next page"),
    category: Optional[Category] = None,
    db: Session = Depends(get_db),
    user_payload: dict = Depends(get_current_user)
):
    # Only return redacted versions to the client for privacy
    query = db.query(IncidentReportModel)
    if before is not None:
        query = query.filter(IncidentReportModel.id < before)
    if category:
        query = query.filter(IncidentReportModel.category == category)
    # By ID, not date: pages stay correct while new reports arrive
    incidents = query.order_by(IncidentReportModel.id.desc()).limit(limit).all()
    
    my_votes = dict(
        db.query(ReportVote.report_id, ReportVote.value)
        .filter(ReportVote.user_id == user_payload["user_id"], ReportVote.report_id.in_([i.id for i in incidents]))
        .all()
    )

    response_list = []
    for inc in incidents:
        redacted_text, timeline = redacted_view(inc)
        lat, lon = public_location(inc)
        response_list.append({
            "id": inc.id,
            "anonymous": inc.anonymous,
            "category": inc.category,
            "severity": inc.severity,
            "lat": lat,
            "lon": lon,
            "redacted_text": redacted_text,
            "timeline": timeline,
            "upvotes": inc.upvotes,
            "downvotes": inc.downvotes,
            "my_vote": my_votes.get(inc.id, 0),
            # "Z" marks these as UTC; without it browsers assume local time
            "occurred_at": public_time(inc).isoformat() + "Z",
            "created_at": inc.created_at.replace(minute=0, second=0, microsecond=0).isoformat() + "Z"
        })
    return response_list

def cast_vote(db: Session, background: BackgroundTasks, incident_id: int, user: dict, value: int):
    """One vote per person: repeating it changes nothing, and the opposite vote replaces it."""
    user_id = user["user_id"]
    # Locked so simultaneous votes can't miscount
    report = db.query(IncidentReportModel).filter(IncidentReportModel.id == incident_id).with_for_update().first()
    if not report:
        raise HTTPException(status_code=404, detail="Incident report not found")
    if report.user_id == user_id:
        raise HTTPException(status_code=400, detail="You can't vote on your own report")

    vote = db.get(ReportVote, (incident_id, user_id))
    previous = vote.value if vote else 0
    if vote:
        vote.value = value
        vote.established = is_established(user)
    else:
        db.add(ReportVote(report_id=incident_id, user_id=user_id, value=value, established=is_established(user)))
    report.upvotes += (value == 1) - (previous == 1)
    report.downvotes += (value == -1) - (previous == -1)

    if value != previous:
        db.flush()
        counted = [v for (v,) in db.query(ReportVote.value).filter_by(report_id=incident_id, established=True)]
        db.add(OutboxEvent(payload={
            "type": "votes",
            "source_id": f"report-{incident_id}",
            "upvotes": str(counted.count(1)),
            "downvotes": str(counted.count(-1)),
        }))
        background.add_task(publish_pending)
    db.commit()
    return {"id": report.id, "upvotes": report.upvotes, "downvotes": report.downvotes, "my_vote": value}

@app.post("/incidents/{incident_id}/upvote")
def upvote_incident(
    incident_id: int,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    user_payload: dict = Depends(get_current_user)
):
    return cast_vote(db, background, incident_id, user_payload, 1)

@app.post("/incidents/{incident_id}/downvote")
def downvote_incident(
    incident_id: int,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    user_payload: dict = Depends(get_current_user)
):
    return cast_vote(db, background, incident_id, user_payload, -1)

@app.get("/incidents/{incident_id}/pdf")
def get_incident_pdf(
    incident_id: int,
    db: Session = Depends(get_db),
    user_payload: dict = Depends(get_current_user)
):
    # Fetch report
    report = db.query(IncidentReportModel).filter(IncidentReportModel.id == incident_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Incident report not found")

    redacted_text, timeline = redacted_view(report)

    pdf_bytes = build_report_pdf(report, redacted_text, timeline, public_location(report), public_time(report))

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=safesaathi_report_{report.id}.pdf"}
    )
