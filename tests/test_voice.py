import pytest
from ayllin.api import app
from ayllin.infrastructure.store import initialize
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("AYLLIN_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AYLLIN_PASSWORD", "test-only-password")
    initialize()


def test_voice_auth_read_only_intents_and_origin():
    with TestClient(app) as client:
        assert client.post("/api/voice/query", json={"query": "status"}).status_code == 401
        client.post("/api/login", json={"username": "ayllin", "password": "test-only-password"})
        for query, topic in [
            ("Any job emails?", "jobs"),
            ("Discord notification status", "notifications"),
            ("Project progress", "project"),
            ("Priorities today", "priorities"),
            ("Send this email and apply", "read_only"),
        ]:
            response = client.post("/api/voice/query", json={"query": query})
            assert response.status_code == 200
            assert response.json()["topic"] == topic and response.json()["read_only"]
        assert (
            client.post(
                "/api/voice/query",
                json={"query": "status"},
                headers={"Origin": "https://other.example"},
            ).status_code
            == 403
        )
        assert client.post("/api/voice/query", json={"query": "x" * 301}).status_code == 422
        assert client.post("/api/voice/query", json={"query": "   "}).status_code == 422


def test_voice_does_not_claim_wake_word_is_implemented():
    from ayllin.bootstrap import build_services

    reply = build_services().voice.reply
    answer = reply("project status")["answer"]
    assert "not implemented" in answer
    assert "not yet verified" in answer


def test_nepali_replies_and_language_validation():
    with TestClient(app) as client:
        client.post("/api/login", json={"username": "ayllin", "password": "test-only-password"})
        for query, topic in [
            ("जागिरका इमेल", "jobs"),
            ("सूचना", "notifications"),
            ("परियोजनाको प्रगति", "project"),
            ("आजको प्राथमिकता", "priorities"),
            ("इमेल पठाऊ", "read_only"),
        ]:
            response = client.post("/api/voice/query", json={"query": query, "language": "ne-NP"})
            assert response.status_code == 200
            data = response.json()
            assert data["language"] == "ne-NP" and data["topic"] == topic and data["read_only"]
            assert any("\u0900" <= c <= "\u097f" for c in data["answer"])
        assert (
            client.post(
                "/api/voice/query", json={"query": "hello", "language": "unsupported"}
            ).status_code
            == 422
        )
