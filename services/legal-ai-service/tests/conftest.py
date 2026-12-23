import os
import uuid

import pytest

# Set before the app is imported, so a developer's .env is never used
os.environ["REDIS_URL"] = os.environ.get("TEST_REDIS_URL", "redis://localhost:1")
os.environ["JWT_SECRET"] = uuid.uuid4().hex
os.environ["GROQ_API_KEY"] = ""


@pytest.fixture(scope="session")
def search():
    """The real search. Downloads a 1 GB model the first time."""
    from app.retrieval import LawSearch

    return LawSearch()


@pytest.fixture
def client(search):
    from app.main import app
    from app.token_verify import get_current_user
    from fastapi.testclient import TestClient

    app.dependency_overrides[get_current_user] = lambda: {"user_id": uuid.uuid4().int, "role": "user"}
    app.state.search = search
    yield TestClient(app)  # not as a context manager, which would load the model again
    app.dependency_overrides.clear()


@pytest.fixture
def ask(client):
    def send(message, history=()):
        response = client.post("/legal/chat", json={"message": message, "history": list(history)})
        assert response.status_code == 200, response.text
        return response.json()

    return send


@pytest.fixture
def groq(monkeypatch):
    """Stands in for Groq: set `reply` (or an exception), and read what was sent."""
    from types import SimpleNamespace

    from app import answers

    fake = SimpleNamespace(reply="", sent=None)

    def create(**request):
        fake.sent = request
        if isinstance(fake.reply, Exception):
            raise fake.reply
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=fake.reply))])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(answers, "Groq", lambda **_: client)
    monkeypatch.setattr(answers.settings, "groq_api_key", "test")
    return fake
