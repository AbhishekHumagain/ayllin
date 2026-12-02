import json
import time

import pytest
from ayllin.api import app
from ayllin.infrastructure.store import connect, enqueue, initialize
from ayllin.infrastructure.worker import tick
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("AYLLIN_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AYLLIN_PASSWORD", "test-only-password")
    monkeypatch.setenv("AYLLIN_MODE", "demo")
    initialize()


def test_scheduled_execution_persists_and_does_not_duplicate():
    now = time.time()
    task_id = tick(now)
    initialize()  # restart initialization must preserve history and schedule
    assert tick(now + 1) is None
    with connect() as db:
        task = db.execute("SELECT * FROM tasks WHERE id=%s", (task_id,)).fetchone()
        assert task["state"] == "succeeded"
        assert len(json.loads(task["result"])["priorities"]) == 3
        assert db.execute("SELECT count(*) FROM tasks").fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM audit").fetchone()[0] == 3


def test_expired_demo_execution_recovers():
    now = time.time()
    with connect() as db:
        db.execute("UPDATE schedules SET next_run=%s", (now + 1000,))
        task_id = enqueue(db, now - 60)
        db.execute(
            "UPDATE tasks SET state='running', attempts=1,lease_until=%s WHERE id=%s",
            (now - 1, task_id),
        )
    assert tick(now) == task_id
    with connect() as db:
        task = db.execute("SELECT * FROM tasks WHERE id=%s", (task_id,)).fetchone()
        assert task["attempts"] == 2
        assert task["state"] == "succeeded"


def test_recovery_attempts_are_bounded():
    now = time.time()
    with connect() as db:
        db.execute("UPDATE schedules SET next_run=%s", (now + 1000,))
        task_id = enqueue(db, now)
        db.execute(
            "UPDATE tasks SET state='running',attempts=3,lease_until=%s WHERE id=%s",
            (now - 1, task_id),
        )
    assert tick(now) is None
    with connect() as db:
        assert (
            db.execute("SELECT state FROM tasks WHERE id=%s", (task_id,)).fetchone()[0] == "failed"
        )


def test_dashboard_authentication_and_persisted_result():
    tick()
    with TestClient(app) as client:
        assert client.get("/").status_code == 200
        assert client.get("/api/status").status_code == 401
        assert client.get("/api/status", auth=("ayllin", "wrong")).status_code == 401
        response = client.get("/api/status", auth=("ayllin", "test-only-password"))
        assert response.status_code == 200
        assert response.json()["tasks"][0]["state"] == "succeeded"
        assert response.json()["worker_healthy"] is True
        assert response.headers["cache-control"] == "no-store"
        assert client.get("/", auth=("ayllin", "test-only-password")).status_code == 200


def test_live_mode_fails_closed(monkeypatch):
    monkeypatch.setenv("AYLLIN_MODE", "live")
    with pytest.raises(RuntimeError):
        initialize()


def test_backup_restore(tmp_path):
    import os

    if os.environ.get("AYLLIN_TEST_POSTGRES_URL"):
        pytest.skip("SQLite file backup is tested in the SQLite run.")
    from scripts.database import copy_database

    tick()
    backup = tmp_path / "backup.db"
    restored = tmp_path / "restored.db"
    copy_database(tmp_path / "ayllin.db", backup)
    copy_database(backup, restored)
    import sqlite3

    with sqlite3.connect(str(restored)) as db:
        assert db.execute("SELECT count(*) FROM tasks WHERE state='succeeded'").fetchone()[0] == 1
    with pytest.raises(ValueError):
        copy_database(backup, restored)


def test_generated_password_persists_with_private_permissions(monkeypatch, tmp_path):
    from ayllin.infrastructure.config import password

    monkeypatch.delenv("AYLLIN_PASSWORD")
    first = password()
    assert len(first) >= 24
    assert password() == first
    assert (tmp_path / "dashboard-password").stat().st_mode & 0o777 == 0o600


def test_form_login_cookie_and_logout():
    with TestClient(app) as client:
        assert client.get("/login").status_code == 200
        assert (
            client.post("/api/login", json={"username": "ayllin", "password": "bad"}).status_code
            == 401
        )
        assert client.get("/api/status").status_code == 401
        response = client.post(
            "/api/login", json={"username": "ayllin", "password": "test-only-password"}
        )
        assert response.status_code == 200
        assert "HttpOnly" in response.headers["set-cookie"]
        assert "SameSite=strict" in response.headers["set-cookie"]
        assert client.get("/").status_code == 200
        assert client.get("/api/status").status_code == 200
        assert client.post("/api/logout").status_code == 200
        assert client.get("/api/status").status_code == 401


def test_session_tampering_expiry_and_password_change(monkeypatch):
    from ayllin.infrastructure.auth import MAX_AGE, new_session, valid_session

    issued = time.time()
    monkeypatch.setattr("ayllin.infrastructure.auth.time.time", lambda: issued)
    token = new_session()
    assert valid_session(token)
    assert not valid_session(token + "x")
    monkeypatch.setattr("ayllin.infrastructure.auth.time.time", lambda: issued + MAX_AGE + 1)
    assert not valid_session(token)
    monkeypatch.setattr("ayllin.infrastructure.auth.time.time", lambda: issued)
    monkeypatch.setenv("AYLLIN_PASSWORD", "changed-password")
    assert not valid_session(token)


def test_cross_origin_login_rejected():
    with TestClient(app) as client:
        response = client.post(
            "/api/login",
            headers={"Origin": "https://other.example"},
            json={"username": "ayllin", "password": "test-only-password"},
        )
        assert response.status_code == 403
        assert "ayllin_session" not in client.cookies
