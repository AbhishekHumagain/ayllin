"""Private, count-only Discord alerts. No automatic retries after uncertain sends."""

import json
import logging
import re
import time
import uuid

import httpx

from ayllin.infrastructure.integrations.credentials import load
from ayllin.infrastructure.store import connect

log = logging.getLogger("ayllin.infrastructure.notifications")
logging.getLogger("httpx").setLevel(logging.WARNING)


def validate_webhook(url):
    if not re.fullmatch(r"https://discord\.com/api(?:/v10)?/webhooks/[0-9]+/[A-Za-z0-9_-]+", url):
        raise ValueError(
            "Use the HTTPS webhook URL copied from Discord Server Settings → Integrations. Queries and non-Discord hosts are not accepted."
        )
    return url


def record_new_mail(db, records, baseline=False):
    new_ids = []
    now = time.time()
    for record in records:
        if record["kind"] != "email":
            continue
        from ayllin.domain.matching import vacancy_email

        if not vacancy_email(record["title"], record["context"]):
            continue
        inserted = db.execute(
            "INSERT INTO seen_vacancy_emails VALUES (%s,%s) ON CONFLICT(external_id) DO NOTHING",
            (record["external_id"], now),
        ).rowcount
        db.execute(
            """INSERT INTO vacancy_email_history VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT(external_id)
                      DO UPDATE SET title=excluded.title,sender=excluded.sender,received_at=excluded.received_at,source_url=excluded.source_url""",
            (
                record["external_id"],
                record["title"],
                record["context"],
                record["starts_at"],
                record["source_url"],
                now,
            ),
        )
        if inserted:
            new_ids.append(record["external_id"])
    if new_ids and not baseline:
        config = load("discord") or {}
        state = "pending" if config.get("enabled") else "disabled"
        db.execute(
            "INSERT INTO notifications(id,created_at,new_count,discord_state) VALUES (%s,%s,%s,%s)",
            (str(uuid.uuid4()), now, len(new_ids), state),
        )


def deliver_one(transport=None):
    config = load("discord") or {}
    if not config.get("enabled"):
        return None
    url = validate_webhook(config["webhook_url"])
    now = time.time()
    with connect() as db:
        db.begin_write()
        # A crashed sender may already have delivered. Do not resend blindly.
        db.execute(
            "UPDATE notifications SET discord_state='unknown',error='Delivery interrupted; inspect Discord before retrying.' WHERE discord_state='sending' AND last_attempt<%s",
            (now - 60,),
        )
        row = db.execute(
            "SELECT * FROM notifications WHERE discord_state='pending' AND next_attempt<=%s ORDER BY created_at LIMIT 1",
            (now,),
        ).fetchone()
        if row is None:
            return None
        db.execute(
            "UPDATE notifications SET discord_state='sending',last_attempt=%s WHERE id=%s",
            (now, row["id"]),
        )
    count = row["new_count"]
    content = (
        f"Ayllin found {count} new vacancy-related email(s). Open Ayllin → Job emails to review ranked matches."
        if count
        else "Ayllin Discord test: alerts are working. Gmail checks every 3 hours and alerts only when new vacancy emails are found."
    )
    content += "\nAlert ID: " + row["id"]
    state, error, message_id, retry = "unknown", None, None, 0
    try:
        # URL-bearing HTTP logs are suppressed above; never log webhook exceptions or URLs.
        request = httpx.Request(
            "POST", url + "?wait=true", json={"content": content, "allowed_mentions": {"parse": []}}
        )
        with httpx.Client(timeout=15, follow_redirects=False, transport=transport) as client:
            response = client.send(request)
        if response.status_code == 200:
            state = "sent"
            message_id = str(response.json().get("id", "")) or None
        elif response.status_code == 429:
            # Explicit rate-limit response means no message was accepted.
            state = "pending"
            try:
                retry = max(1, min(3600, float(response.json().get("retry_after", 60))))
            except (ValueError, TypeError):
                retry = 60
            error = "Discord rate limited this alert; deferred."
        elif response.status_code in (400, 401, 403, 404):
            state, error = (
                "failed",
                "Discord rejected this webhook. Check its permissions or replace it.",
            )
        else:
            error = "Unconfirmed Discord delivery. Inspect the channel; no automatic resend."
    except Exception:
        error = "Discord delivery was not confirmed. Inspect the channel; no automatic resend."
    with connect() as db:
        db.execute(
            "UPDATE notifications SET discord_state=%s,error=%s,message_id=%s,next_attempt=%s WHERE id=%s",
            (state, error, message_id, time.time() + retry, row["id"]),
        )
    log.info(
        json.dumps({"event": "discord_delivery", "notification_id": row["id"], "state": state})
    )
    return row["id"]


def status():
    config = load("discord") or {}
    with connect() as db:
        recent = [
            dict(r)
            for r in db.execute(
                "SELECT id,created_at,new_count,discord_state,error FROM notifications ORDER BY created_at DESC LIMIT 10"
            )
        ]
    return {
        "configured": bool(config.get("webhook_url")),
        "enabled": bool(config.get("enabled")),
        "recent": recent,
    }
