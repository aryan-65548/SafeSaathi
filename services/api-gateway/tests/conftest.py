"""
These tests need a Postgres and a Redis. They run the real migrations in a
temporary schema, and only touch Redis keys that belong to test accounts.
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
os.environ["JWT_SECRET"] = "test-secret"
os.environ["ENV"] = "test"
os.environ["SMTP_USER"] = ""
os.environ["SMTP_PASSWORD"] = ""
os.environ["CORS_ORIGINS"] = "http://localhost:3000, https://app.example.com"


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


def clear_rate_limits():
    from app.rate_limit import _redis_client

    # "testclient" is the address FastAPI's TestClient reports, so no real user is affected
    for key in _redis_client.scan_iter("ratelimit:*:testclient:*"):
        _redis_client.delete(key)


class Api:
    """A client whose requests each arrive as if the last minute's limits had passed."""

    def __init__(self, client):
        self.client = client

    def __call__(self, method, path, token=None, **json):
        clear_rate_limits()
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        return self.client.request(method, f"/auth{path}", json=json or None, headers=headers)

    def login(self, email, password="password123"):
        return self("POST", "/login", email=email, password=password)

    def refresh(self, token):
        return self("POST", "/refresh", refresh_token=token)

    def reset(self, email, otp, password="newpassword1"):
        return self("POST", "/reset-password", email=email, otp=otp, new_password=password)


@pytest.fixture
def api(database):
    from fastapi.testclient import TestClient

    from app.main import app

    return Api(TestClient(app))


@pytest.fixture
def email(api):
    """A new account with the password "password123"."""
    from app.rate_limit import _redis_client

    address = f"{uuid.uuid4().hex}@example.com"
    assert api("POST", "/signup", email=address, password="password123").status_code == 201
    yield address
    for key in _redis_client.scan_iter(f"password-reset:{address}*"):
        _redis_client.delete(key)


@pytest.fixture
def outbox(monkeypatch):
    """Reset codes that would have been emailed, newest last."""
    from app import auth_routes

    sent = []
    monkeypatch.setattr(auth_routes, "send_otp_email", lambda address, code: sent.append((address, code)))
    return sent
