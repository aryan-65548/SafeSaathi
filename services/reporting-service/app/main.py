import io
import json
from datetime import datetime
from fastapi import FastAPI, Depends, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
import redis

from app.config import settings
from app.models import Base, IncidentReportModel
from app.token_verify import get_current_user
from app.nlp_engine import redact_pii, classify_incident, extract_timeline

# ReportLab imports for PDF generation
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

# Database Connection Setup
engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Redis client
try:
    r_client = redis.from_url(settings.redis_url, decode_responses=True)
except Exception as e:
    print(f"Failed to connect to Redis: {e}")
    r_client = None

app = FastAPI(title="SafeSaathi Incident Reporting Service")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Pydantic schemas
class IncidentReportCreate(BaseModel):
    raw_text: str
    lat: float
    lon: float
    anonymous: bool = True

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

@app.post("/incidents/report", status_code=201)
def report_incident(
    payload: IncidentReportCreate,
    db: Session = Depends(get_db),
    user_payload: dict = Depends(get_current_user)
):
    # Determine associated user ID if not anonymous
    assoc_user_id = None
    if not payload.anonymous and user_payload:
        assoc_user_id = user_payload.get("user_id")

    # NLP processing pipeline
    redacted = redact_pii(payload.raw_text)
    nlp_results = classify_incident(payload.raw_text)
    timeline_extracted = extract_timeline(redacted)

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
        created_at=datetime.utcnow()
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    # Push to Redis stream "incident_reports" for routing-engine ingestion
    if r_client:
        try:
            redis_msg = {
                "lat": str(payload.lat),
                "lon": str(payload.lon),
                "category": nlp_results["category"],
                "severity_weight": str(float(nlp_results["severity"])),
                "occurred_at": datetime.utcnow().isoformat()
            }
            # Add to Redis Stream
            r_client.xadd("incident_reports", redis_msg)
        except Exception as e:
            print(f"Error publishing to Redis stream: {e}")

    return {
        "id": report.id,
        "category": report.category,
        "severity": report.severity,
        "redacted_text": report.redacted_text,
        "timeline": report.timeline,
        "upvotes": report.upvotes,
        "downvotes": report.downvotes
    }

@app.get("/incidents")
def list_incidents(
    db: Session = Depends(get_db),
    user_payload: dict = Depends(get_current_user)
):
    # Only return redacted versions to the client for privacy
    incidents = db.query(IncidentReportModel).order_by(IncidentReportModel.created_at.desc()).all()
    
    response_list = []
    for inc in incidents:
        redacted_text, timeline = redacted_view(inc)
        response_list.append({
            "id": inc.id,
            "anonymous": inc.anonymous,
            "category": inc.category,
            "severity": inc.severity,
            "lat": inc.lat,
            "lon": inc.lon,
            "redacted_text": redacted_text,
            "timeline": timeline,
            "upvotes": inc.upvotes,
            "downvotes": inc.downvotes,
            "created_at": inc.created_at.isoformat()
        })
    return response_list

@app.post("/incidents/{incident_id}/upvote")
def upvote_incident(
    incident_id: int,
    db: Session = Depends(get_db),
    user_payload: dict = Depends(get_current_user)
):
    report = db.query(IncidentReportModel).filter(IncidentReportModel.id == incident_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Incident report not found")
    report.upvotes += 1
    db.commit()
    db.refresh(report)
    return {"id": report.id, "upvotes": report.upvotes, "downvotes": report.downvotes}

@app.post("/incidents/{incident_id}/downvote")
def downvote_incident(
    incident_id: int,
    db: Session = Depends(get_db),
    user_payload: dict = Depends(get_current_user)
):
    report = db.query(IncidentReportModel).filter(IncidentReportModel.id == incident_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Incident report not found")
    report.downvotes += 1
    db.commit()
    db.refresh(report)
    return {"id": report.id, "upvotes": report.upvotes, "downvotes": report.downvotes}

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

    # Generate PDF in memory
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40)
    
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=15
    )
    
    sub_title_style = ParagraphStyle(
        'SubTitle',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor("#64748b"),
        spaceAfter=25
    )

    body_style = ParagraphStyle(
        'BodyTextCustom',
        parent=styles['BodyText'],
        fontSize=11,
        leading=16,
        textColor=colors.HexColor("#334155")
    )
    
    heading2_style = ParagraphStyle(
        'Heading2Custom',
        parent=styles['Heading2'],
        fontSize=14,
        leading=18,
        textColor=colors.HexColor("#1e293b"),
        spaceBefore=15,
        spaceAfter=10
    )

    story = []

    # Title
    story.append(Paragraph(f"SafeSaathi Incident Report #{report.id}", title_style))
    story.append(Paragraph(f"Generated on: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')} | Anonymized Document", sub_title_style))
    
    # Metadata Table
    meta_data = [
        [Paragraph("<b>Category:</b>", body_style), Paragraph(report.category.upper(), body_style)],
        [Paragraph("<b>Severity Level:</b>", body_style), Paragraph(f"{report.severity} / 5", body_style)],
        [Paragraph("<b>Coordinates:</b>", body_style), Paragraph(f"Lat: {report.lat:.4f}, Lon: {report.lon:.4f}", body_style)],
        [Paragraph("<b>Date Reported:</b>", body_style), Paragraph(report.created_at.strftime("%Y-%m-%d %H:%M:%S"), body_style)],
        [Paragraph("<b>Privacy Mode:</b>", body_style), Paragraph("ANONYMOUS REPORT" if report.anonymous else f"User ID: {report.user_id}", body_style)],
    ]
    
    t = Table(meta_data, colWidths=[150, 350])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#f8fafc")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#e2e8f0")),
        ('PADDING', (0,0), (-1,-1), 8),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    
    story.append(t)
    story.append(Spacer(1, 20))

    # Event Timeline Section (NER)
    story.append(Paragraph("Structured Event Timeline (NER)", heading2_style))
    
    timeline_data = [
        [Paragraph("<b>WHO (Actor):</b>", body_style), Paragraph(timeline.get("who", "Unknown"), body_style)],
        [Paragraph("<b>WHAT (Action):</b>", body_style), Paragraph(timeline.get("what", "Unknown"), body_style)],
        [Paragraph("<b>WHERE (Location):</b>", body_style), Paragraph(timeline.get("where", "Unknown"), body_style)],
        [Paragraph("<b>WHEN (Timeframe):</b>", body_style), Paragraph(timeline.get("when", "Unknown"), body_style)],
    ]
    t_timeline = Table(timeline_data, colWidths=[150, 350])
    t_timeline.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#f1f5f9")),
        ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#cbd5e1")),
        ('PADDING', (0,0), (-1,-1), 8),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
    ]))
    
    story.append(t_timeline)
    story.append(Spacer(1, 20))

    # Narrative Section
    story.append(Paragraph("Redacted Narrative Narrative", heading2_style))
    narrative_p = Paragraph(redacted_text or "No text provided.", body_style)
    story.append(narrative_p)

    doc.build(story)
    
    pdf_bytes = buffer.getvalue()
    buffer.close()

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=safesaathi_report_{report.id}.pdf"}
    )
