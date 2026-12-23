import io
from datetime import datetime, timedelta
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

styles = getSampleStyleSheet()
TITLE = ParagraphStyle("DocTitle", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=20,
                       leading=24, textColor=colors.HexColor("#0f172a"), spaceAfter=15)
SUBTITLE = ParagraphStyle("SubTitle", parent=styles["Normal"], fontSize=10,
                          textColor=colors.HexColor("#64748b"), spaceAfter=25)
BODY = ParagraphStyle("BodyTextCustom", parent=styles["BodyText"], fontSize=11, leading=16,
                      textColor=colors.HexColor("#334155"))
HEADING = ParagraphStyle("Heading2Custom", parent=styles["Heading2"], fontSize=14, leading=18,
                         textColor=colors.HexColor("#1e293b"), spaceBefore=15, spaceAfter=10)


def india_time(utc):
    return utc + timedelta(hours=5, minutes=30)


def plain(text, style=BODY):
    """
    ReportLab reads Paragraph text as markup, and an <img> tag in it makes the
    server fetch any address. Everything that isn't fixed text goes through here.
    """
    return Paragraph(escape(str(text)).replace("\n", "<br/>"), style)


def details_table(rows, background, border):
    table = Table([[Paragraph(f"<b>{label}:</b>", BODY), plain(value)] for label, value in rows], colWidths=[150, 350])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(background)),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor(border)),
        ("PADDING", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return table


def build_report_pdf(report, text, timeline, location, occurred_at) -> bytes:
    """Any user can download this, so pass only redacted text and the public location and time."""
    story = [
        plain(f"SafeSaathi Incident Report #{report.id}", TITLE),
        plain(f"Generated on: {datetime.utcnow():%Y-%m-%d %H:%M:%S} UTC | Anonymized Document", SUBTITLE),
        details_table([
            ("Category", report.category.upper()),
            ("Severity Level", f"{report.severity} / 5"),
            ("Coordinates", f"Lat: {location[0]:.3f}, Lon: {location[1]:.3f} (approximate)"),
            ("Date of Incident", f"{india_time(occurred_at):%Y-%m-%d %H:%M} IST (approximate)"),
            ("Date Reported", f"{india_time(report.created_at):%Y-%m-%d}"),
            ("Privacy Mode", "ANONYMOUS REPORT" if report.anonymous else "Reported from an account"),
        ], "#f8fafc", "#e2e8f0"),
        Spacer(1, 20),
        plain("Event Timeline", HEADING),
        details_table([
            ("WHO (Actor)", timeline.get("who", "Unknown")),
            ("WHAT (Action)", timeline.get("what", "Unknown")),
            ("WHERE (Location)", timeline.get("where", "Unknown")),
            ("WHEN (Timeframe)", timeline.get("when", "Unknown")),
        ], "#f1f5f9", "#cbd5e1"),
        Spacer(1, 20),
        plain("Redacted Narrative", HEADING),
        plain(text or "No text provided."),
    ]
    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=letter, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40).build(story)
    return buffer.getvalue()
