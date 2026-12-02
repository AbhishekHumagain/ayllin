"""Import an offline SQLite snapshot into an empty PostgreSQL database atomically."""

import argparse
import sqlite3
from pathlib import Path

from ayllin.infrastructure.store import connect, database_url, initialize

TABLES = (
    "tasks",
    "schedules",
    "audit",
    "integrations",
    "imported_items",
    "seen_vacancy_emails",
    "vacancy_email_history",
    "notifications",
)


def migrate_snapshot(source: Path):
    from psycopg import sql

    if not database_url():
        raise ValueError("Set AYLLIN_DATABASE_URL to the PostgreSQL destination.")
    if not source.is_file():
        raise ValueError("Source database is unavailable.")
    initialize()
    counts = {}
    with sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True) as src:
        if src.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("Source integrity check failed.")
        src.execute("BEGIN")
        with connect() as dst:
            dst.begin_write()
            # Lock against all writers during one-time import; readers keep seeing prior committed state.
            for table in TABLES:
                dst.raw.execute(
                    sql.SQL("LOCK TABLE {} IN ACCESS EXCLUSIVE MODE").format(sql.Identifier(table))
                )
                if dst.raw.execute(
                    sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table))
                ).fetchone()[0]:
                    raise ValueError("Destination must be empty. Nothing was imported.")
            available = {
                r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            if not set(TABLES).issubset(available):
                raise ValueError("Source must be a fully migrated Ayllin database.")
            for table in TABLES:
                columns = [r[1] for r in src.execute(f'PRAGMA table_info("{table}")')]
                insert = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                    sql.Identifier(table),
                    sql.SQL(",").join(map(sql.Identifier, columns)),
                    sql.SQL(",").join(sql.Placeholder() for _ in columns),
                )
                count = 0
                for row in src.execute(f'SELECT * FROM "{table}"'):
                    dst.raw.execute(insert, row)
                    count += 1
                counts[table] = count
            dst.execute(
                "SELECT setval(pg_get_serial_sequence('audit','id'), GREATEST(COALESCE((SELECT MAX(id) FROM audit),1),1), EXISTS(SELECT 1 FROM audit))"
            )
            dst.execute("UPDATE integrations SET lease_owner=NULL,lease_until=NULL")
            dst.execute("UPDATE integrations SET state='ready',next_sync=0 WHERE state='syncing'")
            dst.execute(
                "UPDATE notifications SET discord_state='unknown',error='Migrated interrupted delivery; inspect Discord before retrying.' WHERE discord_state='sending'"
            )
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument(
        "--source-worker-stopped",
        action="store_true",
        required=True,
        help="Confirm the source worker is stopped for the cutover.",
    )
    args = parser.parse_args()
    for table, count in migrate_snapshot(args.source).items():
        print(f"{table}: {count}")
    print("Snapshot imported atomically. Source file was not changed.")
