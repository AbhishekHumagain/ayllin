"""Guard inward dependency direction and exercise use cases without real IO."""

import ast
from pathlib import Path

import pytest
from ayllin.application.accounts import AccountService, SpeechService
from ayllin.application.jobs import JobEmailService
from ayllin.domain.errors import ApplicationError


def test_inner_layers_do_not_import_frameworks_or_adapters():
    root = Path("apps/api/src/ayllin")
    forbidden = (
        "fastapi",
        "sqlite3",
        "httpx",
        "pathlib",
        "os",
        "ayllin.infrastructure",
        "ayllin.bootstrap",
        "ayllin.presentation",
    )
    for layer in ("domain", "application"):
        for path in (root / layer).rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text())):
                names = (
                    [node.module]
                    if isinstance(node, ast.ImportFrom)
                    else [n.name for n in node.names]
                    if isinstance(node, ast.Import)
                    else []
                )
                for name in names:
                    assert not name or not name.startswith(forbidden), (path, name)
                    if layer == "domain":
                        assert not name or not name.startswith("ayllin.application"), (path, name)


class FakeRepository:
    def load(self):
        return (
            {"fetched_at": None},
            {"skills": ["python"]},
            [
                {
                    "id": "1",
                    "subject": "Python engineer vacancy",
                    "sender": "Example",
                    "url": "https://example.org/job",
                    "snippet": "Python APIs",
                    "received_at": "",
                },
                {"id": "2", "subject": "Your monthly receipt", "url": "", "sender": "Example"},
            ],
        )


class FakeImports:
    def overview(self):
        return {"sources": [{"provider": "gmail"}]}


class FakeNotifications:
    def status(self):
        return {"enabled": False}


def test_job_service_runs_with_in_memory_ports():
    result = JobEmailService(FakeRepository(), FakeImports(), FakeNotifications()).list_jobs()
    assert result["email_count"] == result["group_count"] == 1
    assert result["emails"][0]["relevance_score"] > 0


def test_unsupported_provider_does_not_touch_storage():
    service = AccountService(object(), FakeNotifications())
    with pytest.raises(ApplicationError) as error:
        service.connect("unknown", "token")
    assert error.value.status == 404


def test_speech_failure_hides_private_adapter_details():
    class FailingEngine:
        def synthesize(self, text):
            raise RuntimeError("secret file and token")

    with pytest.raises(ApplicationError) as error:
        SpeechService(FailingEngine()).synthesize("hello")
    assert "secret" not in str(error.value)
