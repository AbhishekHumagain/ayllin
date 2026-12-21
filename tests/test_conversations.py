import json
from dataclasses import replace

import httpx
import pytest
from ayllin.api import create_app
from ayllin.application.conversations import ConversationService
from ayllin.bootstrap import build_services
from ayllin.domain.errors import ApplicationError
from ayllin.infrastructure.conversation_store import StoredConversations
from ayllin.infrastructure.ollama import OllamaModel, settings
from ayllin.infrastructure.store import connect, initialize
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("AYLLIN_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AYLLIN_PASSWORD", "chat-test-password")
    monkeypatch.delenv("AYLLIN_OLLAMA_URL", raising=False)
    monkeypatch.delenv("AYLLIN_OLLAMA_MODEL", raising=False)
    initialize()


class Context:
    def retrieve(self, query, history):
        return [
            {
                "id": "S1",
                "provider": "gmail",
                "title": "Python role",
                "url": "https://example.org/job",
                "content": "Python role from a bounded snapshot",
            }
        ]


class Model:
    def __init__(self):
        self.calls = []
        self.result = {"answer": "Consider this Python role.", "source_ids": ["S1"]}

    def complete(self, messages, source_ids=None):
        self.calls.append(messages)
        return self.result

    def status(self):
        return {"ready": True}


def service(model=None):
    return ConversationService(StoredConversations(), model or Model(), Context())


def test_followup_and_explicit_memory_survive_service_restart():
    model = Model()
    first = service(model)
    thread = first.store.create()["id"]
    note = first.store.remember("I prefer remote roles.")
    result = first.reply(thread, "Which job fits?")
    assert result["read_only"] and result["messages"][1]["sources"][0]["id"] == "S1"
    assert "content" not in result["messages"][1]["sources"][0]
    restarted = service(model)
    restarted.reply(thread, "Why that one?")
    call = model.calls[-1]
    assert [m["role"] for m in call] == ["system", "user", "user", "assistant", "user"]
    assert call[-3]["content"] == "Which job fits?"
    assert "I prefer remote roles." in call[1]["content"]
    assert len(restarted.store.history(thread)["messages"]) == 4
    restarted.store.forget(note["id"])
    restarted.reply(thread, "What next?")
    assert "I prefer remote roles." not in model.calls[-1][1]["content"]
    restarted.store.delete(thread)
    with connect() as db:
        assert db.execute("SELECT count(*) FROM conversation_messages").fetchone()[0] == 0
    with pytest.raises(ApplicationError) as error:
        restarted.reply(thread, "Hello")
    assert error.value.status == 404


def test_failed_inference_is_atomic_and_lease_can_be_retried():
    model = Model()
    chat = service(model)
    thread = chat.store.create()["id"]
    model.result = {"answer": "Made-up source", "source_ids": ["invented"]}
    with pytest.raises(ApplicationError):
        chat.reply(thread, "Question")
    assert chat.store.history(thread)["messages"] == []
    model.result = {"answer": "Now valid", "source_ids": []}
    assert chat.reply(thread, "Retry")["messages"][1]["content"] == "Now valid"
    claim = chat.store.claim(thread)
    with pytest.raises(ApplicationError) as error:
        chat.reply(thread, "Overlapping question")
    assert error.value.status == 409
    chat.store.delete(thread)
    with pytest.raises(ApplicationError):
        chat.store.finish(
            thread, claim["token"], "late request", {"content": "late", "sources": []}
        )
    assert chat.store.list() == []


def test_expired_lease_cannot_commit_over_a_new_turn():
    store = StoredConversations()
    thread = store.create()["id"]
    old = store.claim(thread)
    with connect() as db:
        db.execute("UPDATE conversations SET lease_until=0 WHERE id=%s", (thread,))
    current = store.claim(thread)
    with pytest.raises(ApplicationError):
        store.finish(thread, old["token"], "old", {"content": "old", "sources": []})
    store.release(thread, old["token"])
    assert store.finish(thread, current["token"], "current", {"content": "current", "sources": []})


def test_http_auth_origin_validation_and_deletion():
    services = replace(build_services(), conversations=service())
    with TestClient(create_app(services=services)) as client:
        for route in ["/api/conversations", "/api/memories", "/api/chat/status"]:
            assert client.get(route).status_code == 401
        client.post("/api/login", json={"username": "ayllin", "password": "chat-test-password"})
        assert (
            client.post(
                "/api/conversations", headers={"Origin": "https://other.example"}
            ).status_code
            == 403
        )
        thread = client.post("/api/conversations").json()["id"]
        route = f"/api/conversations/{thread}/messages"
        assert client.post(route, json={"content": "   "}).status_code == 422
        assert client.post(route, json={"content": "Hi", "role": "system"}).status_code == 422
        assert client.post(route, json={"content": "Hi"}).status_code == 200
        assert len(client.get(f"/api/conversations/{thread}").json()["messages"]) == 2
        note = client.post("/api/memories", json={"content": "Remote roles please"}).json()
        assert (
            client.delete(
                f"/api/memories/{note['id']}", headers={"Origin": "https://other.example"}
            ).status_code
            == 403
        )
        assert client.delete(f"/api/memories/{note['id']}").status_code == 200
        assert client.get("/api/memories").json()["memories"] == []
        assert client.delete(f"/api/conversations/{thread}").status_code == 200
        assert client.get(f"/api/conversations/{thread}").status_code == 404


def test_context_is_allowlisted_and_vacancy_only():
    from ayllin.infrastructure.conversation_context import ConnectedConversationContext

    class Dashboard:
        def build_dashboard(self):
            return {
                "timezone": "America/Chicago",
                "worker_healthy": True,
                "priorities": [],
                "job_count": 1,
                "deadline_count": 0,
                "event_count": 0,
                "sources": [],
                "generated_at": 1,
                "resume": {
                    "summary": "Python",
                    "skills": ["Python"],
                    "sources": ["/private/resume.pdf"],
                },
                "linkedin": {"name": "Owner"},
                "notifications": {"enabled": False},
                "credentials": "DO NOT SEND THIS SECRET",
            }

    class Jobs:
        def list_jobs(self):
            return {
                "emails": [
                    {
                        "subject": "Python vacancy",
                        "sender": "Employer",
                        "url": "https://example.org",
                        "token": "PRIVATE TOKEN",
                    }
                ]
            }

    class Imports:
        def overview(self):
            return {
                "items": [
                    {"provider": "gmail", "kind": "email", "title": "Private unrelated receipt"}
                ]
            }

    class Notes:
        def latest(self):
            return "Development note"

    records = ConnectedConversationContext(Dashboard(), Jobs(), Imports(), Notes()).retrieve(
        "jobs", []
    )
    text = json.dumps(records)
    assert "Python vacancy" in text
    assert "PRIVATE TOKEN" not in text and "DO NOT SEND" not in text
    assert "/private/" not in text and "Private unrelated receipt" not in text
    assert len(text) < 13000


def test_ollama_protocol_limits_and_safe_failures(monkeypatch):
    seen = []

    def respond(request):
        seen.append(request)
        return httpx.Response(
            200,
            json={
                "done": True,
                "message": {"role": "assistant", "content": '{"answer":"Hello","source_ids":[]}'},
            },
        )

    model = OllamaModel(httpx.MockTransport(respond))
    assert (
        model.complete([{"role": "user", "content": "Hi"}], source_ids=["S1", "M1"])["answer"]
        == "Hello"
    )
    body = json.loads(seen[0].content)
    assert body["stream"] is False and body["think"] is False and body["format"]["type"] == "object"
    assert body["format"]["properties"]["source_ids"]["items"]["enum"] == ["S1", "M1"]
    assert seen[0].url.path == "/api/chat"
    model = OllamaModel(
        httpx.MockTransport(
            lambda _: httpx.Response(307, headers={"location": "https://untrusted.example"})
        )
    )
    with pytest.raises(ApplicationError):
        model.complete([])
    assert not model.status()["ready"]
    for invalid in [
        "http://untrusted.example",
        "https://user:secret@example.org",
        "http://localhost:11434/path",
    ]:
        monkeypatch.setenv("AYLLIN_OLLAMA_URL", invalid)
        with pytest.raises(ApplicationError):
            settings()
    monkeypatch.setenv("AYLLIN_OLLAMA_URL", "http://127.0.0.1:11434")
    monkeypatch.setenv("AYLLIN_OLLAMA_MODEL", "model:cloud")
    with pytest.raises(ApplicationError):
        settings()
