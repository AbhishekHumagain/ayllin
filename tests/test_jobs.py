import json

import pytest
from ayllin.api import app
from ayllin.bootstrap import build_services
from ayllin.domain.matching import evaluate, vacancy_email
from ayllin.infrastructure.store import initialize
from fastapi.testclient import TestClient

list_jobs = build_services().jobs.list_jobs


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("AYLLIN_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AYLLIN_PASSWORD", "test-only-password")
    initialize()


def test_filter_excludes_receipts_security_and_marketing():
    for title in [
        "Thank you for your application with Example",
        "Your verification code",
        "A World of Opportunities Awaits with Friday Flyday",
        "Your connection reacted to this post: We are hiring",
    ]:
        assert not vacancy_email(title)
    assert vacancy_email("Software Engineer - Remote Opportunity")
    assert vacancy_email("Your latest Oracle jobs")
    assert not vacancy_email("Your offers are waiting")


def test_match_prefers_documented_skills_and_flags_gaps():
    profile = {"skills": ["python", "sql", "data pipelines", "typescript"]}
    relevant = {
        "subject": "Senior Software Engineer Python",
        "primary_excerpt": "Python SQL data pipelines API debugging",
        "role_title": "Senior Software Engineer",
        "detail": "read",
    }
    specialist = {
        "subject": "GPU Software Engineer",
        "primary_excerpt": "CUDA WebGPU GLSL C++ kernels",
        "role_title": "GPU Software Engineer",
        "detail": "read",
    }
    assert (
        evaluate(relevant, profile)["relevance_score"]
        > evaluate(specialist, profile)["relevance_score"]
    )
    assert any("CUDA" in gap for gap in evaluate(specialist, profile)["gaps"])


def test_secondary_roles_do_not_boost_primary_and_digest_is_limited():
    profile = {"skills": ["python", "sql", "power bi"]}
    email = {
        "subject": "Designer remote opportunity",
        "primary_excerpt": "Graphic design",
        "role_title": "Designer",
        "detail": "Similar opportunities: Python SQL Power BI",
    }
    assert not evaluate(email, profile)["reasons"][0].startswith("Documented skill")
    digest = {
        "subject": "Your latest jobs",
        "snippet": "Senior backend software engineer Python SQL Power BI data pipelines",
    }
    assert evaluate(digest, profile)["relevance_score"] <= 28


def test_rank_order_deduplication_and_auth(tmp_path):
    (tmp_path / "job-profile.json").write_text(
        json.dumps({"skills": ["python", "sql"], "summary": "Python and SQL", "sources": []})
    )
    entries = [
        {
            "id": "a",
            "subject": "Senior Software Engineer Python SQL vacancy",
            "sender": "hiring@example.org",
            "snippet": "Python SQL APIs",
            "received_at": "2026-11-29T12:00:00Z",
            "url": "https://mail.google.com/mail/u/0/#all/a",
        },
        {
            "id": "b",
            "subject": "Senior Software Engineer Python SQL vacancy",
            "sender": "hiring@example.org",
            "snippet": "Python SQL APIs",
            "received_at": "2026-11-28T12:00:00Z",
            "url": "https://mail.google.com/mail/u/0/#all/b",
        },
        {
            "id": "c",
            "subject": "Scientist vacancy",
            "sender": "other@example.org",
            "snippet": "Chemistry specialist",
            "received_at": "2026-11-29T12:00:00Z",
            "url": "https://mail.google.com/mail/u/0/#all/c",
        },
    ]
    (tmp_path / "job-mail-snapshot.json").write_text(json.dumps({"emails": entries}))
    data = list_jobs()
    assert data["group_count"] == 2 and data["email_count"] == 3
    assert data["emails"][0]["id"] == "a" and data["emails"][0]["repeats"] == 2
    assert len(data["emails"][0]["related_messages"]) == 2
    with TestClient(app) as client:
        assert client.get("/api/job-emails").status_code == 401
        client.post("/api/login", json={"username": "ayllin", "password": "test-only-password"})
        assert client.get("/job-emails").status_code == 200
        assert client.get("/api/job-emails").json()["group_count"] == 2


def test_worker_vacancy_filter_is_opt_in(tmp_path):
    import httpx
    from ayllin.infrastructure.integrations.readers import Reader

    (tmp_path / "job-profile.json").write_text("{}")

    def handler(request):
        if request.url.path.endswith("/messages"):
            return httpx.Response(200, json={"messages": [{"id": "job"}, {"id": "personal"}]})
        subject = (
            "Software Engineer vacancy"
            if request.url.path.endswith("/job")
            else "Your monthly statement"
        )
        return httpx.Response(
            200,
            json={
                "internalDate": "1700000000000",
                "payload": {"headers": [{"name": "Subject", "value": subject}]},
            },
        )

    records = Reader("gmail", "token", httpx.MockTransport(handler)).read("gmail")
    assert len(records) == 1 and records[0]["external_id"] == "job"


def test_group_uses_newest_digest_not_highest_old_score(tmp_path):
    (tmp_path / "job-profile.json").write_text(json.dumps({"skills": ["python", "sql"]}))
    entries = [
        {
            "id": "old",
            "subject": "Your latest jobs",
            "sender": "same@example.org",
            "snippet": "Senior software engineer Python SQL",
            "received_at": "2026-11-28T12:00:00Z",
            "url": "https://mail.google.com/mail/u/0/#all/old",
        },
        {
            "id": "new",
            "subject": "Your latest jobs",
            "sender": "same@example.org",
            "snippet": "Administrative assistant",
            "received_at": "2026-11-29T12:00:00Z",
            "url": "https://mail.google.com/mail/u/0/#all/new",
        },
    ]
    (tmp_path / "job-mail-snapshot.json").write_text(json.dumps({"emails": entries}))
    result = list_jobs()["emails"][0]
    assert result["id"] == "new"
    assert result["relevance_score"] == 0
    assert result["repeats"] == 2
