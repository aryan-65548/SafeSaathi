import os
from datetime import datetime

import pytest

os.environ["DATABASE_URL"] = "postgresql://unused:unused@localhost:1/unused"
os.environ["REDIS_URL"] = "redis://localhost:1"
os.environ["JWT_SECRET"] = "test-secret"

from fastapi.testclient import TestClient  # noqa: E402

from app import main  # noqa: E402
from app.models import IncidentReportModel  # noqa: E402
from app.nlp_engine import redact_pii  # noqa: E402

TEXT = "A man near the station said call me on 98765 43210 at night"


class FakeDB:
    """Just enough of a session to store and return reports."""

    def __init__(self, *rows):
        self.rows = list(rows)

    def add(self, row):
        row.id, row.upvotes, row.downvotes = 1, 0, 0
        self.rows.append(row)

    def commit(self):
        pass

    def refresh(self, row):
        pass

    def query(self, model):
        return self

    def filter(self, *args):
        return self

    def order_by(self, *args):
        return self

    def first(self):
        return self.rows[0]

    def all(self):
        return self.rows


def client(monkeypatch, *rows):
    db = FakeDB(*rows)
    monkeypatch.setattr(main, "r_client", None)
    monkeypatch.setitem(main.app.dependency_overrides, main.get_db, lambda: db)
    monkeypatch.setitem(main.app.dependency_overrides, main.get_current_user, lambda: {"user_id": 1, "role": "user"})
    return TestClient(main.app), db


@pytest.mark.parametrize("number", [
    "9876543210", "98765 43210", "98765-43210", "987-654-3210", "+91 98765 43210",
    "+919876543210", "09876543210", "98 76 54 32 10", "0261-2244100", "(0261) 2244100",
])
def test_phone_numbers_are_redacted(number):
    assert redact_pii(f"call {number} now") == "call [REDACTED_PHONE] now"


@pytest.mark.parametrize("text", [
    "on 2026-12-23 at 17:30", "bus 1204 to 395007", "at 21.170240, 72.831061", "he took 15000 rupees",
])
def test_other_numbers_are_kept(text):
    assert redact_pii(text) == text


def test_new_report_does_not_expose_phone_number(monkeypatch):
    api, db = client(monkeypatch)
    response = api.post("/incidents/report", json={"raw_text": TEXT, "lat": 21.17, "lon": 72.83})
    assert response.status_code == 201
    assert "43210" not in response.text
    assert "43210" not in str(db.rows[0].timeline)


def test_old_rows_with_a_leaky_timeline_are_safe_to_read(monkeypatch):
    old = IncidentReportModel(
        id=1, user_id=None, anonymous=True, raw_text=TEXT, redacted_text=redact_pii(TEXT),
        category="harassment", severity=3, lat=21.17, lon=72.83, upvotes=0, downvotes=0,
        timeline={"who": TEXT, "what": TEXT, "where": TEXT, "when": TEXT}, created_at=datetime(2026, 1, 1),
    )
    api, _ = client(monkeypatch, old)
    assert "43210" not in api.get("/incidents").text

    shown = []
    paragraph = main.Paragraph
    monkeypatch.setattr(main, "Paragraph", lambda text, style: (shown.append(text), paragraph(text, style))[1])
    assert api.get("/incidents/1/pdf").content.startswith(b"%PDF")
    assert "[redacted_phone]" in " ".join(shown).lower()
    assert "43210" not in " ".join(shown)
