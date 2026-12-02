"""Worker heartbeat, read-only imports and outbox delivery; demo scheduling is opt-in."""

import json
import logging
import signal
import threading
import time

from ayllin.infrastructure.config import mode
from ayllin.infrastructure.store import connect, enqueue, initialize

log = logging.getLogger("ayllin.worker")
stop = threading.Event()


def tick(now=None):
    now = time.time() if now is None else now
    with connect() as db:
        db.begin_write()
        db.execute(
            "INSERT INTO worker_health VALUES (1, %s) ON CONFLICT(id) DO UPDATE SET heartbeat=excluded.heartbeat",
            (now,),
        )
        if mode() != "demo":
            return None
        # Only this idempotent synthetic task may recover automatically.
        expired = db.execute(
            "SELECT id,attempts FROM tasks WHERE state='running' AND lease_until<=%s", (now,)
        ).fetchall()
        for task in expired:
            state = "queued" if task["attempts"] < 3 else "failed"
            db.execute(
                "UPDATE tasks SET state=%s, error='Worker lease expired', finished_at=%s WHERE id=%s",
                (state, now if state == "failed" else None, task["id"]),
            )
            db.execute(
                "INSERT INTO audit(task_id,event,created_at) VALUES (%s,%s,%s)",
                (task["id"], "lease_expired", now),
            )
        for schedule in db.execute("SELECT * FROM schedules WHERE next_run<=%s", (now,)).fetchall():
            enqueue(db, now)
            db.execute(
                "UPDATE schedules SET next_run=%s WHERE id=%s",
                (now + schedule["interval_seconds"], schedule["id"]),
            )
        task = db.execute(
            "SELECT * FROM tasks WHERE state='queued' AND scheduled_at<=%s ORDER BY scheduled_at LIMIT 1",
            (now,),
        ).fetchone()
        if task is None:
            return None
        task_id = task["id"]
        db.execute(
            "UPDATE tasks SET state='running', started_at=%s, lease_until=%s, attempts=attempts+1 WHERE id=%s",
            (now, now + 30, task_id),
        )
        db.execute(
            "INSERT INTO audit(task_id,event,created_at) VALUES (%s, 'running', %s)", (task_id, now)
        )
    # Deliberately synthetic and repeatable: safe after a lost worker lease.
    result = {
        "summary": "Ayllin prepared your demo daily priorities.",
        "priorities": [
            {
                "title": "Review a sample Canvas assignment",
                "source": "Canvas demo",
                "reason": "Sample deadline tomorrow",
            },
            {
                "title": "Review a sample job match",
                "source": "Jobs demo",
                "reason": "Matches sample Python skills",
            },
            {
                "title": "Plan a personal project session",
                "source": "Manual demo",
                "reason": "Scheduled daily routine",
            },
        ],
    }
    with connect() as db:
        db.execute(
            "UPDATE tasks SET state='succeeded', finished_at=%s, lease_until=NULL, result=%s, error=NULL WHERE id=%s AND state='running'",
            (time.time(), json.dumps(result), task_id),
        )
        db.execute(
            "INSERT INTO audit(task_id,event,created_at) VALUES (%s, 'succeeded', %s)",
            (task_id, time.time()),
        )
    log.info(json.dumps({"event": "task_succeeded", "execution_id": task_id}))
    return task_id


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    initialize()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())

    def imports_loop():
        from ayllin.infrastructure.integrations.sync import sync_one

        while not stop.is_set():
            try:
                sync_one()
            except Exception as exc:
                log.error(
                    json.dumps({"event": "import_loop_failed", "error_type": type(exc).__name__})
                )
            stop.wait(2)

    def alerts_loop():
        from ayllin.infrastructure.notifications import deliver_one

        while not stop.is_set():
            try:
                deliver_one()
            except Exception as exc:
                log.error(
                    json.dumps(
                        {"event": "notification_loop_failed", "error_type": type(exc).__name__}
                    )
                )
            stop.wait(2)

    # Suppress HTTP client URL logs, which can contain notification webhook secrets.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    threading.Thread(target=alerts_loop, name="ayllin-alerts", daemon=True).start()
    threading.Thread(target=imports_loop, name="ayllin-read-only-imports", daemon=True).start()
    while not stop.is_set():
        try:
            tick()
        except Exception as exc:
            log.error(json.dumps({"event": "worker_tick_failed", "error_type": type(exc).__name__}))
        stop.wait(1)


if __name__ == "__main__":
    main()
