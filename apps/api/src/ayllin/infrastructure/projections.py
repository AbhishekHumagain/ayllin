"""Adapters for existing integration snapshots and private local documents."""

import re
from pathlib import Path

from ayllin.infrastructure import notifications
from ayllin.infrastructure.integrations import sync
from ayllin.infrastructure.store import connect


class StoredImportOverview:
    def overview(self):
        return sync.overview()


class LocalNotificationStatus:
    def status(self):
        return notifications.status()


class StoredActivityRepository:
    def worker_activity(self):
        with connect() as db:
            row = db.execute("SELECT heartbeat FROM worker_health WHERE id=1").fetchone()
            activity = [
                dict(r)
                for r in db.execute(
                    "SELECT provider,state,last_success,item_count FROM integrations WHERE last_success IS NOT NULL ORDER BY last_success DESC LIMIT 4"
                )
            ]
        return (dict(row) if row else None), activity

    def resume_documents(self, paths):
        return [
            {
                "name": Path(path).name,
                "url": f"/api/resumes/{index}",
                "available": Path(path).is_file(),
            }
            for index, path in enumerate(paths)
        ]


class MarkdownProjectNotes:
    def __init__(self, path: Path):
        self.path = path

    def latest(self):
        if not self.path.is_file():
            return None
        headings = re.findall(r"^## (.+)$", self.path.read_text(), re.M)
        return headings[-1] if headings else None
