"""Account and runtime use cases, isolated from credential files and SQLite."""

from ayllin.application.ports import AccountRepository, NotificationStatus, SpeechEngine
from ayllin.domain.errors import ApplicationError


class AccountService:
    def __init__(self, repository: AccountRepository, notifications: NotificationStatus):
        self.repository = repository
        self.notifications = notifications

    def connect(self, provider: str, token: str):
        if provider not in {"canvas", "linkedin"}:
            raise ApplicationError("Unsupported token provider.", 404)
        self.repository.save_token(provider, token.strip())
        return {
            "ok": True,
            "message": "Saved locally. The worker will verify read-only access shortly.",
        }

    def sync(self, provider: str):
        if provider not in {"canvas", "gmail", "outlook", "linkedin"}:
            raise ApplicationError("Unknown provider.", 404)
        self.repository.request_sync(provider)
        return {"ok": True}

    def configure_discord(self, url: str, enabled: bool):
        self.repository.configure_discord(url, enabled)
        return {
            "ok": True,
            "message": "Saved locally. Alerts will be sent only for new vacancy emails.",
        }

    def disable_discord(self):
        self.repository.disable_discord()
        return {"ok": True}

    def test_discord(self):
        self.repository.queue_test()
        return {"ok": True, "message": "One test alert queued for your designated Discord channel."}

    def resume(self, index: int) -> str:
        return self.repository.resume(index)

    def runtime_status(self):
        return self.repository.runtime_status()

    def health(self):
        if not self.repository.healthy():
            raise ApplicationError("Storage is unavailable.", 503)
        return {"status": "ok", "service": "ayllin-web"}


class SpeechService:
    def __init__(self, engine: SpeechEngine):
        self.engine = engine

    def status(self):
        return self.engine.status()

    def synthesize(self, text: str) -> bytes:
        try:
            return self.engine.synthesize(text)
        except BlockingIOError as exc:
            raise ApplicationError("Local voice is busy. Try again shortly.", 429) from exc
        except (FileNotFoundError, ImportError) as exc:
            raise ApplicationError(
                "Install the local male voice engine/model on the Ayllin server first.", 503
            ) from exc
        except Exception as exc:
            raise ApplicationError(
                "Local speech generation failed. Text replies remain available.", 503
            ) from exc
