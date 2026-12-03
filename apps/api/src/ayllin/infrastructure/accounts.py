"""Local account storage and runtime projections. Never return credentials."""

import json
import time
import uuid
from pathlib import Path

from ayllin.domain.errors import ApplicationError
from ayllin.infrastructure import speech
from ayllin.infrastructure.config import data_dir, mode
from ayllin.infrastructure.integrations.connect import mark_connected
from ayllin.infrastructure.integrations.credentials import CANVAS_ORIGIN, load, save
from ayllin.infrastructure.integrations.sync import overview
from ayllin.infrastructure.notifications import validate_webhook
from ayllin.infrastructure.store import connect


class LocalAccountRepository:
    def save_token(self, provider, token):
        config = {"token": token}
        if provider == "canvas":
            config["origin"] = CANVAS_ORIGIN
        save(provider, config)
        mark_connected(provider)

    def request_sync(self, provider):
        with connect() as db:
            row = db.execute(
                "SELECT state FROM integrations WHERE provider=%s", (provider,)
            ).fetchone()
            if not row or row["state"] == "needs_reauth":
                raise ApplicationError("Connect or reauthorize this account first.")
            db.execute("UPDATE integrations SET next_sync=0 WHERE provider=%s", (provider,))

    def configure_discord(self, url, enabled):
        try:
            url = validate_webhook(url)
        except ValueError as exc:
            raise ApplicationError(str(exc), 422) from exc
        save("discord", {"webhook_url": url, "enabled": enabled})

    def disable_discord(self):
        save("discord", dict(load("discord") or {}, enabled=False))
        with connect() as db:
            db.execute(
                "UPDATE notifications SET discord_state='disabled' WHERE discord_state='pending'"
            )

    def queue_test(self):
        if not (load("discord") or {}).get("enabled"):
            raise ApplicationError("Save and enable your Discord webhook first.")
        with connect() as db:
            db.begin_write()
            if db.execute(
                "SELECT 1 FROM notifications WHERE new_count=0 AND created_at>%s",
                (time.time() - 60,),
            ).fetchone():
                raise ApplicationError("Wait one minute before sending another test.", 429)
            db.execute(
                "INSERT INTO notifications(id,created_at,new_count,discord_state) VALUES (%s,%s,0,'pending')",
                (str(uuid.uuid4()), time.time()),
            )

    def resume(self, index):
        profile = data_dir() / "job-profile.json"
        documents = json.loads(profile.read_text()).get("sources", []) if profile.exists() else []
        if index < 0 or index >= len(documents):
            raise ApplicationError("Resume not found.", 404)
        path = Path(documents[index])
        if not path.is_file() or path.suffix.lower() != ".pdf":
            raise ApplicationError("Resume PDF unavailable.", 404)
        return str(path)

    def healthy(self):
        with connect() as db:
            return db.execute("SELECT 1").fetchone()[0] == 1

    def runtime_status(self):
        with connect() as db:
            tasks = []
            for row in db.execute("SELECT * FROM tasks ORDER BY scheduled_at DESC LIMIT 30"):
                task = dict(row)
                task["result"] = json.loads(task["result"]) if task["result"] else None
                tasks.append(task)
            latest = db.execute(
                "SELECT result FROM tasks WHERE state='succeeded' ORDER BY finished_at DESC LIMIT 1"
            ).fetchone()
            heartbeat = db.execute("SELECT heartbeat FROM worker_health WHERE id=1").fetchone()
        now = time.time()
        beat = heartbeat["heartbeat"] if heartbeat else None
        sources = overview()["sources"]
        return dict(
            mode="read_only" if any(s["state"] != "not_connected" for s in sources) else "demo",
            generated_at=now,
            worker_heartbeat=beat,
            worker_healthy=beat is not None and now - beat < 10,
            priorities=json.loads(latest["result"])["priorities"]
            if latest and mode() == "demo"
            else [],
            tasks=tasks,
            integrations={s["provider"].title(): s["state"].replace("_", " ") for s in sources},
        )


class PiperSpeechEngine:
    def status(self):
        return speech.status()

    def synthesize(self, text):
        return speech.synthesize(text)
