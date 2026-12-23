import os
import uuid

import pytest

# These tests need a real Postgres and Redis, and never fall back to .env.
DB_URL = os.environ.get("TEST_DATABASE_URL")
REDIS_URL = os.environ.get("TEST_REDIS_URL")

os.environ["DATABASE_URL"] = DB_URL or "postgresql://unused:unused@localhost:1/unused"
os.environ["REDIS_URL"] = REDIS_URL or "redis://localhost:1"
os.environ["JWT_SECRET"] = "test-secret"

import redis  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402

from app.models import Base, HistoricalIncident, RiskCell  # noqa: E402


@pytest.fixture
def db():
    """An engine whose tables live in a temporary schema, dropped afterwards."""
    if not DB_URL:
        pytest.skip("TEST_DATABASE_URL not set")
    schema = f"test_{uuid.uuid4().hex}"
    admin = create_engine(DB_URL)
    with admin.begin() as conn:
        conn.execute(text(f"CREATE SCHEMA {schema}"))
    engine = create_engine(DB_URL, connect_args={"options": f"-csearch_path={schema}"})
    Base.metadata.create_all(engine, tables=[RiskCell.__table__, HistoricalIncident.__table__])
    with engine.begin() as conn:
        # Only the columns scoring uses, so the tests don't require PostGIS
        conn.execute(text("CREATE TABLE road_segments (id serial, h3_res8 text, base_risk float DEFAULT 0)"))
    yield engine
    engine.dispose()
    with admin.begin() as conn:
        conn.execute(text(f"DROP SCHEMA {schema} CASCADE"))
    admin.dispose()


@pytest.fixture
def worker(db, monkeypatch):
    """The incident worker, pointed at the temporary schema and unique Redis keys."""
    if not REDIS_URL:
        pytest.skip("TEST_REDIS_URL not set")
    import incident_worker

    prefix = f"test:{uuid.uuid4().hex}:"
    client = redis.from_url(REDIS_URL, decode_responses=True)
    monkeypatch.setattr(incident_worker, "r", client)
    monkeypatch.setattr(incident_worker, "engine", db)
    monkeypatch.setattr(incident_worker, "STREAM", prefix + "stream")
    monkeypatch.setattr(incident_worker, "DEAD_LETTER_STREAM", prefix + "dead")
    monkeypatch.setattr(incident_worker, "UPDATES_CHANNEL", prefix + "updates")
    monkeypatch.setattr(incident_worker, "RETRY_IDLE_MS", 0)
    incident_worker.ensure_group()
    yield incident_worker
    client.delete(incident_worker.STREAM, incident_worker.DEAD_LETTER_STREAM)
    client.close()
