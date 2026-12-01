"""Application use case: rank and group vacancy email evidence."""

from datetime import datetime

from ayllin.application.ports import ImportOverview, JobRepository, NotificationStatus
from ayllin.domain.matching import evaluate, vacancy_email


class JobEmailService:
    def __init__(
        self, repository: JobRepository, imports: ImportOverview, notifications: NotificationStatus
    ):
        self.repository = repository
        self.imports = imports
        self.notifications = notifications

    def list_jobs(self):
        snapshot, profile, raw_emails = self.repository.load()
        emails = {email["id"]: email for email in raw_emails}
        results = [
            evaluate(e, profile)
            for e in emails.values()
            if vacancy_email(e["subject"], e.get("sender", ""), e.get("snippet", ""))
        ]
        results.sort(
            key=lambda e: (
                -e["relevance_score"],
                -(
                    datetime.fromisoformat(e["received_at"].replace("Z", "+00:00")).timestamp()
                    if e.get("received_at")
                    else 0
                ),
                e["id"],
            )
        )
        # Deduplicate exact repeated subject/sender alerts, retaining all original message links.
        grouped = {}
        for result in results:
            key = (result.get("sender", "").lower(), result["subject"].lower())
            link = {"url": result["url"], "received_at": result.get("received_at")}
            if key not in grouped:
                grouped[key] = dict(result, repeats=1, related_messages=[link])
            else:
                previous = grouped[key]
                related = previous["related_messages"] + [link]
                # Prefer the newest email, not the highest keyword score of an older digest.
                if result.get("received_at", "") > previous.get("received_at", ""):
                    grouped[key] = dict(
                        result, repeats=previous["repeats"] + 1, related_messages=related
                    )
                else:
                    previous["repeats"] += 1
                    previous["related_messages"] = related
        entries = sorted(
            grouped.values(),
            key=lambda e: (
                -e["relevance_score"],
                -(
                    datetime.fromisoformat(e["received_at"].replace("Z", "+00:00")).timestamp()
                    if e.get("received_at")
                    else 0
                ),
                e["id"],
            ),
        )
        gmail_sync = next(s for s in self.imports.overview()["sources"] if s["provider"] == "gmail")
        return {
            "sync": gmail_sync,
            "notifications": self.notifications.status(),
            "profile": profile,
            "emails": entries,
            "email_count": len(results),
            "group_count": len(grouped),
            "fetched_at": snapshot.get("fetched_at"),
            "window": snapshot.get("window"),
            "search_complete": snapshot.get("search_complete", False),
            "note": "Email-level ranking, not a complete individual-vacancy extraction. Selected bodies were read through the connected Gmail tool; standalone worker remains metadata-only. No Gmail labels or messages were changed.",
        }
