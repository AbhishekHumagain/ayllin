import json
import time

import httpx
import pytest
from ayllin.api import create_app
from ayllin.infrastructure.integrations.credentials import load, save
from ayllin.infrastructure.integrations.sync import sync_one
from ayllin.infrastructure.store import connect, initialize
from ayllin.transfer import pause_local, payload, send, validate_server
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("AYLLIN_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AYLLIN_PASSWORD", "test-password")
    initialize()


def gmail():
    return {
        "token": "private-access-token",
        "refresh_token": "private-refresh-token",
        "client_id": "desktop-client",
        "client_secret": "private-client-secret",
        "token_uri": "https://oauth2.googleapis.com/token",
        "scopes": ["https://www.googleapis.com/auth/gmail.metadata"],
    }


def test_import_auth_origin_private_files_and_idempotency(tmp_path):
    body = {
        "credentials": {"gmail": gmail(), "linkedin": {"token": "private-linkedin-token"}},
        "profile": {"summary": "Python engineer", "skills": ["Python"], "sources": ["/etc/passwd"]},
    }
    with TestClient(create_app()) as client:
        assert client.post("/api/connections/import", json=body).status_code == 401
        client.post("/api/login", json={"username": "ayllin", "password": "test-password"})
        assert (
            client.post(
                "/api/connections/import",
                headers={"Origin": "https://untrusted.example"},
                json=body,
            ).status_code
            == 403
        )
        response = client.post("/api/connections/import", json=body)
        assert response.status_code == 200
        assert response.json()["providers"] == ["gmail", "linkedin"]
        assert "private-" not in response.text
        assert (tmp_path / "credentials/gmail.json").stat().st_mode & 0o777 == 0o600
        assert json.loads((tmp_path / "job-profile.json").read_text())["sources"] == []
        # Refreshing the cloud access token does not invalidate a safe transfer retry.
        current = load("gmail")
        current["token"] = "new-private-access"
        save("gmail", current)
        assert client.post("/api/connections/import", json=body).status_code == 200
        assert load("gmail")["token"] == "new-private-access"
        with connect() as db:
            assert (
                db.execute("SELECT count(*) FROM integrations WHERE state='ready'").fetchone()[0]
                == 2
            )
        body["credentials"]["linkedin"]["token"] = "another-private-account"
        assert client.post("/api/connections/import", json=body).status_code == 409
        assert load("linkedin")["token"] == "private-linkedin-token"


def test_invalid_import_does_not_partially_save_credentials(tmp_path):
    body = {
        "credentials": {
            "linkedin": {"token": "private-token"},
            "gmail": dict(gmail(), scopes=["https://www.googleapis.com/auth/gmail.readonly"]),
        }
    }
    with TestClient(create_app()) as client:
        response = client.post(
            "/api/connections/import", auth=("ayllin", "test-password"), json=body
        )
        assert response.status_code == 422
        assert "private-" not in response.text
        assert not (tmp_path / "credentials/linkedin.json").exists()
        assert not (tmp_path / "credentials/gmail.json").exists()


def test_transfer_rejects_other_hosts_and_does_not_follow_redirects():
    for origin in [
        "http://api.ayllin.abhishekhumagain.com.np",
        "https://attacker.example",
        "https://api.ayllin.abhishekhumagain.com.np/path",
        "https://token@api.ayllin.abhishekhumagain.com.np",
    ]:
        with pytest.raises(ValueError):
            validate_server(origin)
    assert (
        validate_server("https://api.ayllin.abhishekhumagain.com.np/")
        == "https://api.ayllin.abhishekhumagain.com.np"
    )
    calls = []

    def redirect(request):
        calls.append(request.url.host)
        return httpx.Response(
            307, headers={"location": "https://attacker.example/api/connections/import"}
        )

    with httpx.Client(
        base_url="https://api.ayllin.abhishekhumagain.com.np",
        transport=httpx.MockTransport(redirect),
        follow_redirects=False,
    ) as client:
        with pytest.raises(RuntimeError, match="redirected"):
            send(client, {"credentials": {"linkedin": {"token": "private-token"}}})
    assert calls == ["api.ayllin.abhishekhumagain.com.np"]


def test_payload_omits_resume_paths_and_pause_preserves_history(tmp_path):
    save("linkedin", {"token": "private-token"})
    (tmp_path / "job-profile.json").write_text(
        json.dumps({"skills": ["Python"], "sources": ["/private/resume.pdf"]})
    )
    data = payload(["linkedin"], True)
    assert "sources" not in data["profile"]
    with connect() as db:
        db.execute(
            "INSERT INTO integrations(provider,state,next_sync) VALUES ('linkedin','connected',%s)",
            (time.time() - 1,),
        )
    pause_local(["linkedin"])
    assert load("linkedin")["token"] == "private-token"
    assert sync_one(lambda _: pytest.fail("Paused source must not request credentials")) is None


def test_retry_registers_existing_credential_after_interrupted_import():
    save("linkedin", {"token": "private-token"})
    with TestClient(create_app()) as client:
        response = client.post(
            "/api/connections/import",
            auth=("ayllin", "test-password"),
            json={"credentials": {"linkedin": {"token": "private-token"}}},
        )
        assert response.status_code == 200
    with connect() as db:
        assert (
            db.execute("SELECT state FROM integrations WHERE provider='linkedin'").fetchone()[0]
            == "ready"
        )
