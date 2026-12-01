"""Read local profile and email inputs without exposing filesystem IO to use cases."""

import json
from datetime import datetime, timezone

from ayllin.domain.matching import vacancy_email
from ayllin.infrastructure.config import data_dir
from ayllin.infrastructure.store import connect


class LocalJobRepository:
    def __init__(self, directory=data_dir, connection=connect):
        self._data_dir = directory
        self._connect = connection

    def load(self):
        snapshot_path = self._data_dir() / "job-mail-snapshot.json"
        snapshot = (
            json.loads(snapshot_path.read_text())
            if snapshot_path.exists()
            else {"emails": [], "fetched_at": None, "window": "latest 50 local inbox headers"}
        )
        profile_path = self._data_dir() / "job-profile.json"
        profile = (
            json.loads(profile_path.read_text())
            if profile_path.exists()
            else {"skills": [], "sources": [], "summary": "Resume profile not configured"}
        )
        review_path = self._data_dir() / "job-email-review.json"
        reviews = json.loads(review_path.read_text()) if review_path.exists() else {}
        emails = {e["id"]: dict(e, **reviews.get(e["id"], {})) for e in snapshot["emails"]}
        # Local metadata-only worker continues adding recent vacancy headers without scope expansion.
        with self._connect() as db:
            for row in db.execute(
                "SELECT external_id,title,sender AS context,received_at AS starts_at,source_url FROM vacancy_email_history UNION ALL SELECT external_id,title,context,starts_at,source_url FROM imported_items WHERE provider='gmail' AND kind='email'"
            ):
                if row["external_id"] in emails:
                    continue
                if vacancy_email(row["title"], row["context"]):
                    emails[row["external_id"]] = {
                        "id": row["external_id"],
                        "subject": row["title"],
                        "sender": row["context"],
                        "snippet": "",
                        "detail": "",
                        "received_at": datetime.fromtimestamp(
                            row["starts_at"], timezone.utc
                        ).isoformat()
                        if row["starts_at"]
                        else "",
                        "url": row["source_url"],
                        "detail_source": "Local worker metadata only",
                    }
        return snapshot, profile, list(emails.values())
