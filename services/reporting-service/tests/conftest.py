"""
Tests using the `api` fixture need a Postgres and a Redis, and are skipped
without them. They run the real migrations in a temporary schema.
"""
import os
import uuid

import pytest

SCHEMA = f"test_{uuid.uuid4().hex}"
DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
REDIS_URL = os.environ.get("TEST_REDIS_URL")
READY = bool(DATABASE_URL and REDIS_URL)

# Set before the app is imported, so a developer's .env is never used
os.environ["DATABASE_URL"] = (
    f"{DATABASE_URL}?options=-csearch_path={SCHEMA}" if READY else "postgresql://unused:unused@localhost:1/unused"
)
os.environ["REDIS_URL"] = REDIS_URL if READY else "redis://localhost:1"
os.environ["JWT_SECRET"] = uuid.uuid4().hex

STORY = "A man followed me near the station"


@pytest.fixture(scope="session")
def database():
    if not READY:
        pytest.skip("TEST_DATABASE_URL and TEST_REDIS_URL are not set")

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, text

    admin = create_engine(DATABASE_URL)
    with admin.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA {SCHEMA}"))
    try:
        command.upgrade(Config("alembic.ini"), "head")
        yield create_engine(os.environ["DATABASE_URL"])
    finally:
        with admin.begin() as conn:
            conn.execute(text(f"DROP SCHEMA {SCHEMA} CASCADE"))


def clear_report_limits():
    from app import main  # not outbox: some tests swap its client for a broken one
    from app.reporter import reporter_fields

    # Hashed with this run's own secret, so these can't belong to a real user

    for user_id in (1, 2, 3, 7654321):
        main.r_client.delete(f"report-limit:{reporter_fields({'user_id': user_id})['reporter']}")


class Api:
    def __init__(self, client):
        self.client = client
        self.user = {"user_id": 1, "role": "user"}
        self.unlimited = True

    def report(self, raw_text=STORY, lat=21.17, lon=72.83, **extra):
        if self.unlimited:
            clear_report_limits()
        return self.client.post("/incidents/report", json={"raw_text": raw_text, "lat": lat, "lon": lon, **extra})

    def stream(self):
        """Messages the risk worker would receive, oldest first."""
        from app import outbox

        return [fields for _, fields in outbox.r_client.xrange(outbox.STREAM)]

    def pdf(self, report_id):
        return self.client.get(f"/incidents/{report_id}/pdf")


@pytest.fixture
def api(database, monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy import text

    from app import main, outbox

    with database.begin() as conn:
        conn.execute(text("TRUNCATE incident_reports_service, outbox_events CASCADE"))
    # The real stream feeds a developer's live map, so tests never write to it
    monkeypatch.setattr(outbox, "STREAM", f"test:{uuid.uuid4().hex}")
    api = Api(TestClient(main.app))
    monkeypatch.setitem(main.app.dependency_overrides, main.get_current_user, lambda: api.user)
    yield api
    outbox.r_client.delete(outbox.STREAM)
    clear_report_limits()
