import json
import time

import httpx
import pytest
from ayllin.api import app
from ayllin.infrastructure.integrations.connect import mark_connected
from ayllin.infrastructure.integrations.credentials import save
from ayllin.infrastructure.integrations.readers import item
from ayllin.infrastructure.integrations.sync import sync_one
from ayllin.infrastructure.notifications import deliver_one, record_new_mail, validate_webhook
from ayllin.infrastructure.store import connect, initialize
from fastapi.testclient import TestClient

URL = "https://discord.com/api/webhooks/123456/test-secret-token"


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("AYLLIN_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AYLLIN_PASSWORD", "test-only-password")
    initialize()


def records():
    return [item("one", "email", "Python developer vacancy", "recruiter", starts=1)]


def test_gmail_three_hours_and_durable_dedup():
    mark_connected("gmail")

    class Read:
        def read(self, _):
            return records()

    def factory(*_):
        return Read()

    before = time.time()
    sync_one(lambda _: "token", factory)
    with connect() as db:
        source = db.execute("SELECT * FROM integrations WHERE provider='gmail'").fetchone()
        assert source["next_sync"] >= before + 10800
        assert (
            db.execute("SELECT count(*) FROM notifications").fetchone()[0] == 0
        )  # initial import is baseline
        db.execute("UPDATE integrations SET next_sync=0")
    initialize()  # restarting preserves seen IDs
    sync_one(lambda _: "token", factory)
    with connect() as db:
        assert db.execute("SELECT count(*) FROM notifications").fetchone()[0] == 0
        record_new_mail(db, [item("two", "email", "Data engineer vacancy", "recruiter")])
        record_new_mail(db, [item("two", "email", "Data engineer vacancy", "recruiter")])
        assert db.execute("SELECT count(*) FROM notifications").fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM vacancy_email_history").fetchone()[0] == 2


def queue():
    save("discord", {"webhook_url": URL, "enabled": True})
    with connect() as db:
        record_new_mail(db, records())


def test_count_only_discord_success_no_repeat(caplog):
    queue()
    calls = []

    def handler(request):
        calls.append(request)
        body = json.loads(request.content)
        assert body["allowed_mentions"] == {"parse": []}
        assert "Python" not in body["content"] and "recruiter" not in body["content"]
        return httpx.Response(200, json={"id": "message"})

    caplog.set_level("INFO")
    deliver_one(httpx.MockTransport(handler))
    assert deliver_one(httpx.MockTransport(handler)) is None
    assert len(calls) == 1
    assert "test-secret-token" not in caplog.text
    with connect() as db:
        assert db.execute("SELECT discord_state FROM notifications").fetchone()[0] == "sent"


def test_timeout_unknown_never_blindly_retried():
    queue()
    calls = []

    def handler(request):
        calls.append(request)
        raise httpx.ReadTimeout("uncertain")

    deliver_one(httpx.MockTransport(handler))
    assert deliver_one(httpx.MockTransport(handler)) is None
    assert len(calls) == 1
    with connect() as db:
        assert db.execute("SELECT discord_state FROM notifications").fetchone()[0] == "unknown"


def test_crash_after_claim_not_retried():
    queue()
    with connect() as db:
        db.execute(
            "UPDATE notifications SET discord_state='sending',last_attempt=%s", (time.time() - 61,)
        )
    assert deliver_one(httpx.MockTransport(lambda _: pytest.fail("Must not send"))) is None
    with connect() as db:
        assert db.execute("SELECT discord_state FROM notifications").fetchone()[0] == "unknown"


def test_settings_auth_and_safe_destination():
    for bad in [
        "http://discord.com/api/webhooks/1/x",
        "https://attacker.example/api/webhooks/1/x",
        URL + "?wait=true",
        URL + "#x",
    ]:
        with pytest.raises(ValueError):
            validate_webhook(bad)
    with TestClient(app) as c:
        assert c.post("/api/notifications/discord", json={"webhook_url": URL}).status_code == 401
        c.post("/api/login", json={"username": "ayllin", "password": "test-only-password"})
        assert (
            c.post(
                "/api/notifications/discord",
                json={"webhook_url": URL},
                headers={"Origin": "https://evil.example"},
            ).status_code
            == 403
        )
        assert c.post("/api/notifications/discord", json={"webhook_url": URL}).status_code == 200
        assert "test-secret-token" not in c.get("/api/notifications").text
        assert c.post("/api/notifications/discord/test").status_code == 200
        assert c.post("/api/notifications/discord/test").status_code == 429
        c.post("/api/notifications/discord/disable")
        assert not c.get("/api/notifications").json()["enabled"]
