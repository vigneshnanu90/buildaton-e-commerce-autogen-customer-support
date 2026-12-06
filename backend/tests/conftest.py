import pytest
from fastapi.testclient import TestClient

from app.config import get_settings


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """App client on a fresh copy of the sample data in a temp folder (never touches backend/data)."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("GMAIL_USER", "")
    monkeypatch.setenv("GMAIL_APP_PASSWORD", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")  # API tests never call a real LLM
    monkeypatch.setenv("CHAT_ENGINE", "rules")
    monkeypatch.setenv("RAG_EMBEDDINGS", "hash")  # offline embeddings: no API calls in tests
    get_settings.cache_clear()
    from app.main import app

    with TestClient(app) as c:  # runs the lifespan, which seeds tmp_path
        yield c
    get_settings.cache_clear()
