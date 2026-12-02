"""Transactional storage with local SQLite and hosted PostgreSQL backends."""

import os
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

from ayllin.infrastructure.config import data_dir, mode, validate_mode
from ayllin.infrastructure.database import (
    MIGRATION_LOCK,
    PostgresConnection,
    SqliteConnection,
    record_factory,
)


def database_url():
    return os.environ.get("AYLLIN_DATABASE_URL", "").strip()


@contextmanager
def connect():
    url = database_url()
    if url:
        import psycopg

        # No fallback to an empty SQLite DB when a configured PostgreSQL server is unavailable.
        raw = psycopg.connect(
            url,
            connect_timeout=10,
            row_factory=record_factory,
            options="-c statement_timeout=15000 -c lock_timeout=10000",
        )
        adapter = PostgresConnection(raw)
    else:
        raw = sqlite3.connect(str(data_dir() / "ayllin.db"), timeout=10)
        raw.row_factory = sqlite3.Row
        adapter = SqliteConnection(raw)
    try:
        yield adapter
        raw.commit()
    except BaseException:
        raw.rollback()
        raise
    finally:
        raw.close()


def initialize():
    validate_mode()
    postgres = bool(database_url())
    if (
        not postgres
        and (data_dir() / "lumi.db").exists()
        and not (data_dir() / "ayllin.db").exists()
    ):
        raise RuntimeError(
            "Existing Lumi data found. Stop the old worker and migrate with scripts/database.py before starting Ayllin."
        )
    folder = "postgres_migrations" if postgres else "migrations"
    with connect() as db:
        if postgres:
            db.execute("SELECT pg_advisory_xact_lock(%s)", (MIGRATION_LOCK,))
        else:
            db.execute("PRAGMA journal_mode=WAL")
            db.raw.commit()
            db.begin_write()
        db.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY)")
        for migration in sorted((Path(__file__).parent / folder).glob("*.sql")):
            if db.execute(
                "SELECT 1 FROM schema_migrations WHERE version=%s", (migration.name,)
            ).fetchone():
                continue
            # Migration files contain schema statements only; each file and marker share a transaction.
            for statement in migration.read_text().split(";"):
                if statement.strip():
                    db.execute(statement)
            db.execute("INSERT INTO schema_migrations VALUES (%s)", (migration.name,))
        if mode() == "demo":
            db.execute(
                "INSERT INTO schedules VALUES ('daily-demo',60,%s) ON CONFLICT(id) DO NOTHING",
                (time.time(),),
            )


def enqueue(db, when):
    task_id = str(uuid.uuid4())
    db.execute(
        "INSERT INTO tasks(id,kind,state,scheduled_at) VALUES (%s,'demo_summary','queued',%s)",
        (task_id, when),
    )
    db.execute(
        "INSERT INTO audit(task_id,event,created_at) VALUES (%s,'queued',%s)", (task_id, when)
    )
    return task_id
