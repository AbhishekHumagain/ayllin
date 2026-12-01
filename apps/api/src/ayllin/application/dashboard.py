"""Application read model for priorities and connected sources."""

import time

from ayllin.application.jobs import JobEmailService
from ayllin.application.ports import ActivityRepository, ImportOverview


class DashboardService:
    def __init__(
        self, imports: ImportOverview, jobs: JobEmailService, activity: ActivityRepository
    ):
        self.imports = imports
        self.jobs = jobs
        self.activity = activity

    def build_dashboard(self, now=None):
        now = time.time() if now is None else now
        imports = self.imports.overview()
        jobs = self.jobs.list_jobs()
        sources = []
        for source in imports["sources"]:
            source = dict(source)
            source["stale"] = bool(
                source["last_success"]
                and now - source["last_success"] > source["interval_seconds"] + 300
            )
            sources.append(source)
        priorities = []
        for source in sources:
            if source["state"] in ("error", "needs_reauth"):
                priorities.append(
                    {
                        "title": "Check " + source["provider"].title() + " connection",
                        "reason": source["error"] or "This source needs attention.",
                        "category": "Connection",
                        "urgency": "Attention",
                        "url": "/connections",
                        "timestamp": None,
                    }
                )
        assignments = [
            item
            for item in imports["items"]
            if item["kind"] == "assignment"
            and item["status"] not in ("submitted", "graded", "excused")
        ]
        deadlines = sorted(
            (
                item
                for item in assignments
                if item["starts_at"] is not None
                and now - 7 * 86400 <= item["starts_at"] <= now + 7 * 86400
            ),
            key=lambda i: i["starts_at"],
        )
        events = sorted(
            (
                item
                for item in imports["items"]
                if item["kind"] == "event"
                and item["status"] != "cancelled"
                and item["starts_at"] is not None
                and (item["ends_at"] or item["starts_at"]) >= now
                and item["starts_at"] <= now + 7 * 86400
            ),
            key=lambda i: i["starts_at"],
        )
        for item in deadlines[:3]:
            priorities.append(
                {
                    "title": item["title"],
                    "reason": item["context"] or "Canvas assignment",
                    "category": "Coursework",
                    "urgency": "Overdue" if item["starts_at"] < now else "Due soon",
                    "url": item["source_url"],
                    "timestamp": item["starts_at"],
                }
            )
        for item in events[:2]:
            priorities.append(
                {
                    "title": item["title"],
                    "reason": "Upcoming Outlook calendar event",
                    "category": "Calendar",
                    "urgency": "Upcoming",
                    "url": item["source_url"],
                    "timestamp": item["starts_at"],
                }
            )
        # Only project fields needed by the dashboard; do not send stored email body excerpts.
        top_jobs = [
            {
                key: email.get(key)
                for key in (
                    "id",
                    "subject",
                    "role_title",
                    "sender",
                    "url",
                    "received_at",
                    "relevance_score",
                    "match_band",
                    "reasons",
                    "gaps",
                    "evidence",
                    "repeats",
                )
            }
            for email in jobs["emails"][:6]
        ]
        if top_jobs:
            first = top_jobs[0]
            priorities.append(
                {
                    "title": "Review: " + (first["role_title"] or first["subject"]),
                    "reason": first["reasons"][0]
                    if first["reasons"]
                    else "Top available vacancy email match",
                    "category": "Job search",
                    "urgency": "Review",
                    "url": "/job-emails",
                    "timestamp": None,
                }
            )
        if not jobs["notifications"]["enabled"]:
            priorities.append(
                {
                    "title": "Enable vacancy alerts",
                    "reason": "Connect your designated Discord channel to receive new-email counts.",
                    "category": "Notifications",
                    "urgency": "Setup",
                    "url": "/connections",
                    "timestamp": None,
                }
            )
        profile = jobs["profile"]
        resume_sources = self.activity.resume_documents(profile.get("sources", []))
        beat, activity = self.activity.worker_activity()
        linked_profile = next(
            (
                item["title"]
                for item in imports["items"]
                if item["provider"] == "linkedin" and item["kind"] == "profile"
            ),
            None,
        )
        return {
            "generated_at": now,
            "timezone": "America/Chicago",
            "worker_healthy": bool(beat and now - beat["heartbeat"] < 10),
            "priorities": priorities[:7],
            "jobs": top_jobs,
            "job_count": jobs["email_count"],
            "job_groups": jobs["group_count"],
            "search_snapshot_at": jobs["fetched_at"],
            "gmail": jobs["sync"],
            "sources": sources,
            "resume": {
                "summary": profile.get("summary", "No resume profile saved yet."),
                "skills": profile.get("skills", []),
                "documents": resume_sources,
                "preferences_unconfirmed": profile.get("preferences_unconfirmed", []),
            },
            "linkedin": {
                "name": linked_profile,
                "scope": "Basic profile: name and member ID. Jobs arrive separately through email.",
            },
            "notifications": jobs["notifications"],
            "timeline": (deadlines[:4] + events[:4]),
            "activity": activity,
            "deadline_count": len(deadlines),
            "event_count": len(events),
        }
