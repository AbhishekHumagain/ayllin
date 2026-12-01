from ayllin.api import create_app
from ayllin.infrastructure.rate_limit import LoginRateLimiter
from fastapi.testclient import TestClient


def test_login_limit_expires_and_is_bounded():
    limiter = LoginRateLimiter(limit=2, window=60, capacity=2)
    assert limiter.allowed("a", now=0)
    assert limiter.allowed("a", now=1)
    assert not limiter.allowed("a", now=2)
    assert limiter.allowed("a", now=61)
    for host in ["b", "c", "d"]:
        assert limiter.allowed(host, now=61)
    assert len(limiter._attempts) == 2


def test_validation_does_not_reflect_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("AYLLIN_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AYLLIN_PASSWORD", "test-password")
    with TestClient(create_app()) as client:
        client.post("/api/login", json={"username": "ayllin", "password": "test-password"})
        response = client.post("/api/connections/canvas", json={"token": "private token value"})
        assert response.status_code == 422
        assert "private token value" not in response.text
        assert client.get("/api/unknown").status_code == 404
        assert client.get("/assets/../../.data/dashboard-password").status_code == 404


def test_api_auth_does_not_depend_on_spa_files(tmp_path, monkeypatch):
    monkeypatch.setenv("AYLLIN_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("AYLLIN_PASSWORD", "test-password")
    with TestClient(create_app(tmp_path / "missing-web")) as client:
        assert client.get("/").status_code == 503
        assert client.get("/api/dashboard").status_code == 401
        assert client.get("/healthz").json()["status"] == "ok"


def test_read_only_worker_has_no_synthetic_priorities(tmp_path, monkeypatch):
    from ayllin.infrastructure.store import connect, initialize
    from ayllin.infrastructure.worker import tick

    monkeypatch.setenv("AYLLIN_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("AYLLIN_MODE", raising=False)
    initialize()
    assert tick() is None
    with connect() as db:
        assert db.execute("SELECT count(*) FROM tasks").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM worker_health").fetchone()[0] == 1


def test_csp_allows_local_speech_blob_only(tmp_path, monkeypatch):
    monkeypatch.setenv("AYLLIN_DATA_DIR", str(tmp_path))
    with TestClient(create_app()) as client:
        policy = client.get("/healthz").headers["content-security-policy"]
        assert "media-src 'self' blob:" in policy
        assert "script-src 'self';" in policy
