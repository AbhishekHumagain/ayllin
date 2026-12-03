import json
import logging
import time
import uuid

from ayllin.infrastructure.integrations.credentials import PROVIDERS, access_token
from ayllin.infrastructure.integrations.readers import ImportProblem, Reader
from ayllin.infrastructure.store import connect

log = logging.getLogger("ayllin.imports")


def interval_seconds(provider):
    return 10800 if provider == "gmail" else 300


def sync_one(token_fn=access_token, reader_factory=Reader):
    now = time.time()
    owner = str(uuid.uuid4())
    with connect() as db:
        db.begin_write()
        source = db.execute(
            """SELECT provider,last_success FROM integrations WHERE state NOT IN ('needs_reauth','paused')
                               AND next_sync<=%s AND (lease_until IS NULL OR lease_until<%s)
                               ORDER BY next_sync LIMIT 1""",
            (now, now),
        ).fetchone()
        if source is None:
            return None
        provider = source["provider"]
        db.execute(
            "UPDATE integrations SET state='syncing',last_attempt=%s,lease_owner=%s,lease_until=%s WHERE provider=%s",
            (now, owner, now + 240, provider),
        )
    try:
        records = reader_factory(provider, token_fn(provider)).read(provider)
        completed = time.time()
        with connect() as db:
            db.begin_write()
            current = db.execute(
                "SELECT lease_owner FROM integrations WHERE provider=%s", (provider,)
            ).fetchone()
            if not current or current["lease_owner"] != owner:
                return None
            # Replace only after an entire bounded snapshot succeeds. Failed reads retain old data.
            db.execute("DELETE FROM imported_items WHERE provider=%s", (provider,))
            for record in records:
                db.execute(
                    """INSERT INTO imported_items VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT(provider,external_id) DO UPDATE SET kind=excluded.kind,title=excluded.title,
                    context=excluded.context,starts_at=excluded.starts_at,ends_at=excluded.ends_at,
                    all_day=excluded.all_day,status=excluded.status,source_url=excluded.source_url,seen_at=excluded.seen_at""",
                    (
                        provider,
                        record["external_id"],
                        record["kind"],
                        record["title"],
                        record["context"],
                        record["starts_at"],
                        record["ends_at"],
                        int(record["all_day"]),
                        record["status"],
                        record["source_url"],
                        completed,
                    ),
                )
            if provider == "gmail":
                from ayllin.infrastructure.notifications import record_new_mail

                record_new_mail(db, records, baseline=source["last_success"] is None)
            count = db.execute(
                "SELECT count(*) FROM imported_items WHERE provider=%s", (provider,)
            ).fetchone()[0]
            db.execute(
                """UPDATE integrations SET state='connected',last_success=%s,next_sync=%s,item_count=%s,error=NULL,
                          lease_owner=NULL,lease_until=NULL WHERE provider=%s AND lease_owner=%s""",
                (completed, completed + interval_seconds(provider), count, provider, owner),
            )
        log.info(
            json.dumps(
                {
                    "event": "import_succeeded",
                    "provider": provider,
                    "execution_id": owner,
                    "item_count": count,
                }
            )
        )
    except Exception as exc:
        reconnect = isinstance(exc, PermissionError) or (
            isinstance(exc, ImportProblem) and exc.reconnect
        )
        # Credential SDKs raise RefreshError/MsalServiceError; never log raw provider messages.
        if type(exc).__name__ in ("RefreshError", "InteractionRequiredAuthError"):
            reconnect = True
        message = (
            str(exc)
            if isinstance(exc, ImportProblem)
            else (
                "Reconnect this account to restore access."
                if reconnect
                else "Import failed. Previous snapshot retained; check network and configuration."
            )
        )
        delay = max(
            interval_seconds(provider), exc.delay if isinstance(exc, ImportProblem) else 300
        )
        with connect() as db:
            db.execute(
                """UPDATE integrations SET state=%s,error=%s,next_sync=%s,lease_owner=NULL,lease_until=NULL
                          WHERE provider=%s AND lease_owner=%s""",
                (
                    "needs_reauth" if reconnect else "error",
                    message,
                    time.time() + delay,
                    provider,
                    owner,
                ),
            )
        log.warning(
            json.dumps(
                {
                    "event": "import_failed",
                    "provider": provider,
                    "execution_id": owner,
                    "error_type": type(exc).__name__,
                }
            )
        )
    return provider


def overview():
    with connect() as db:
        rows = {
            row["provider"]: dict(row)
            for row in db.execute(
                "SELECT provider,state,last_success,last_attempt,next_sync,item_count,error FROM integrations"
            )
        }
        items = [
            dict(row)
            for row in db.execute(
                "SELECT * FROM imported_items ORDER BY starts_at IS NULL,starts_at LIMIT 1000"
            )
        ]
    return {
        "sources": [
            dict(
                provider=p,
                interval_seconds=interval_seconds(p),
                **{
                    k: v
                    for k, v in rows.get(
                        p,
                        {
                            "state": "not_connected",
                            "last_success": None,
                            "last_attempt": None,
                            "next_sync": None,
                            "item_count": 0,
                            "error": None,
                        },
                    ).items()
                    if k != "provider"
                },
            )
            for p in PROVIDERS
        ],
        "items": items,
        "timezone": "America/Chicago",
    }
