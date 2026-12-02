import json
import time

import pytest
from ayllin.api import app
from ayllin.bootstrap import build_services
from ayllin.infrastructure.store import connect, initialize
from fastapi.testclient import TestClient

build_dashboard = build_services().dashboard.build_dashboard


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("AYLLIN_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AYLLIN_PASSWORD", "test-only-password")
    initialize()


def test_dashboard_has_no_demo_priorities_and_no_email_bodies(tmp_path):
    (tmp_path / "job-profile.json").write_text(
        json.dumps({"skills": ["python"], "summary": "Python engineer", "sources": []})
    )
    (tmp_path / "job-mail-snapshot.json").write_text(
        json.dumps(
            {
                "emails": [
                    {
                        "id": "job",
                        "subject": "Python developer vacancy",
                        "sender": "jobs@example.org",
                        "snippet": "Python position",
                        "detail": "PRIVATE FULL BODY",
                        "received_at": "2026-11-29T12:00:00Z",
                        "url": "https://mail.google.com/mail/u/0/#all/job",
                    }
                ]
            }
        )
    )
    data = build_dashboard()
    assert data["jobs"][0]["subject"] == "Python developer vacancy"
    assert "PRIVATE FULL BODY" not in json.dumps(data)
    assert all("demo" not in item["title"].lower() for item in data["priorities"])
    assert data["priorities"][0]["category"] == "Job search"


def test_deadlines_ignore_submitted_and_old_and_events_ignore_cancelled():
    now = time.time()
    with connect() as db:
        for eid, kind, date, status in [
            ("due", "assignment", now + 3600, "unsubmitted"),
            ("done", "assignment", now + 3600, "submitted"),
            ("old", "assignment", now - 9 * 86400, "unsubmitted"),
            ("event", "event", now + 7200, "scheduled"),
            ("cancelled", "event", now + 7200, "cancelled"),
        ]:
            db.execute(
                "INSERT INTO imported_items VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (
                    "canvas" if kind == "assignment" else "outlook",
                    eid,
                    kind,
                    eid,
                    "Course",
                    date,
                    date + 3600,
                    0,
                    status,
                    None,
                    now,
                ),
            )
    data = build_dashboard(now)
    assert data["deadline_count"] == 1 and data["event_count"] == 1
    assert {i["title"] for i in data["timeline"]} == {"due", "event"}


def test_resume_access_requires_auth_and_only_configured_indices(tmp_path):
    pdf = tmp_path / "resume.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")
    (tmp_path / "job-profile.json").write_text(json.dumps({"sources": [str(pdf)]}))
    with TestClient(app) as client:
        assert client.get("/api/dashboard").status_code == 401
        assert client.get("/api/resumes/0").status_code == 401
        client.post("/api/login", json={"username": "ayllin", "password": "test-only-password"})
        assert client.get("/api/dashboard").status_code == 200
        response = client.get("/api/resumes/0")
        assert response.status_code == 200 and response.headers["content-type"] == "application/pdf"
        assert response.headers["cache-control"] == "no-store"
        assert client.get("/api/resumes/-1").status_code == 404
        assert client.get("/api/resumes/1").status_code == 404


def test_three_hour_gmail_not_stale_after_five_minutes():
    now = time.time()
    with connect() as db:
        db.execute(
            "INSERT INTO integrations(provider,state,last_success,next_sync) VALUES ('gmail','connected',%s,%s)",
            (now - 600, now + 10200),
        )
    source = next(s for s in build_dashboard(now)["sources"] if s["provider"] == "gmail")
    assert not source["stale"]
