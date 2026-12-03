import hashlib

import httpx
import pytest
from ayllin import voice_setup
from ayllin.api import create_app
from fastapi.testclient import TestClient


def test_installer_checks_hash_and_is_idempotent(tmp_path, monkeypatch):
    data = b"non-private model fixture"
    monkeypatch.setattr(
        voice_setup, "ASSETS", {"fixture.onnx": (len(data), hashlib.sha256(data).hexdigest())}
    )
    calls = []

    def handler(request):
        calls.append(request.url)
        return httpx.Response(200, content=data)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        voice_setup.install(tmp_path, client)
        voice_setup.install(tmp_path, client)
    assert len(calls) == 1
    assert (tmp_path / "fixture.onnx").read_bytes() == data


def test_bad_download_retains_existing_file_and_removes_temporary(tmp_path, monkeypatch):
    original = tmp_path / "fixture.onnx"
    original.write_bytes(b"old model")
    monkeypatch.setattr(voice_setup, "ASSETS", {"fixture.onnx": (4, "a" * 64)})
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=b"bad!"))
    ) as client:
        with pytest.raises(ValueError, match="checksum"):
            voice_setup.install(tmp_path, client)
    assert original.read_bytes() == b"old model"
    assert not list(tmp_path.glob(".download-*"))


def test_readiness_is_authenticated_and_does_not_claim_missing_voice(tmp_path, monkeypatch):
    monkeypatch.setenv("AYLLIN_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AYLLIN_PASSWORD", "test-password")
    with TestClient(create_app()) as client:
        assert client.get("/api/voice/status").status_code == 401
        response = client.get("/api/voice/status", auth=("ayllin", "test-password"))
        assert response.status_code == 200
        assert not response.json()["ready"]
        assert not response.json()["model_installed"]
        assert str(tmp_path) not in response.text
