import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from ayllin.infrastructure.config import data_dir, mode, validate_mode


@contextmanager
def connect():
    db = sqlite3.connect(str(data_dir() / "ayllin.db"), timeout=10)
    db.row_factory = sqlite3.Row
    try:
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


def initialize():
    validate_mode()
    if (data_dir() / "lumi.db").exists() and not (data_dir() / "ayllin.db").exists():
        raise RuntimeError(
            "Existing Lumi data found. Stop the old worker and run python scripts/database.py .data/lumi.db .data/ayllin.db before starting Ayllin."
        )
    with connect() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY)")
        for migration in sorted((Path(__file__).parent / "migrations").glob("*.sql")):
            if not db.execute(
                "SELECT 1 FROM schema_migrations WHERE version=?", (migration.name,)
            ).fetchone():
                # Each migration and its version marker commit atomically.
                db.executescript(
                    "BEGIN IMMEDIATE;\n"
                    + migration.read_text()
                    + "\nINSERT INTO schema_migrations VALUES ('"
                    + migration.name
                    + "');\nCOMMIT;"
                )
        if mode() == "demo":
            db.execute(
                "INSERT OR IGNORE INTO schedules VALUES ('daily-demo', 60, ?)", (time.time(),)
            )


def enqueue(db, when):
    task_id = str(uuid.uuid4())
    db.execute(
        "INSERT INTO tasks(id,kind,state,scheduled_at) VALUES (?, 'demo_summary','queued',?)",
        (task_id, when),
    )
    db.execute(
        "INSERT INTO audit(task_id,event,created_at) VALUES (?, 'queued', ?)", (task_id, when)
    )
    return task_id
