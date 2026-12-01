import io
import wave

import pytest
from ayllin.api import app
from ayllin.infrastructure.store import initialize
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("AYLLIN_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AYLLIN_PASSWORD", "test-only-password")
    initialize()


def wave_bytes():
    output = io.BytesIO()
    with wave.open(output, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(22050)
        audio.writeframes(b"\x00\x00" * 200)
    return output.getvalue()


def test_speech_auth_origin_limits_and_audio(monkeypatch):
    seen = []

    def fake(text):
        seen.append(text)
        return wave_bytes()

    monkeypatch.setattr("ayllin.infrastructure.speech.synthesize", fake)
    with TestClient(app) as client:
        assert client.post("/api/voice/speech", json={"text": "Hello"}).status_code == 401
        assert not seen
        client.post("/api/login", json={"username": "ayllin", "password": "test-only-password"})
        assert (
            client.post(
                "/api/voice/speech",
                json={"text": "Hello"},
                headers={"Origin": "https://other.example"},
            ).status_code
            == 403
        )
        assert client.post("/api/voice/speech", json={"text": "x" * 1501}).status_code == 422
        response = client.post("/api/voice/speech", json={"text": "Hello"})
        assert response.status_code == 200 and response.content[:4] == b"RIFF"
        assert response.headers["content-type"] == "audio/wav"
        assert response.headers["cache-control"] == "no-store"
        assert seen == ["Hello"]


def test_missing_voice_and_busy_are_actionable(monkeypatch):
    with TestClient(app) as client:
        client.post("/api/login", json={"username": "ayllin", "password": "test-only-password"})
        for exception, code in [
            (FileNotFoundError("private path"), 503),
            (ImportError("private path"), 503),
            (BlockingIOError(), 429),
        ]:

            def fail(text):
                raise exception

            monkeypatch.setattr("ayllin.infrastructure.speech.synthesize", fail)
            response = client.post("/api/voice/speech", json={"text": "Hello"})
            assert response.status_code == code
            assert "private path" not in response.text
