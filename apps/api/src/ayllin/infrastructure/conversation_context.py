"""Allowlisted, bounded retrieval from existing read-only projections; no credentials or file paths."""

import json
import re
from datetime import datetime, timezone


class ConnectedConversationContext:
    def __init__(self, dashboard, jobs, imports, notes):
        self.dashboard = dashboard
        self.jobs = jobs
        self.imports = imports
        self.notes = notes

    def retrieve(self, query, history):
        data = self.dashboard.build_dashboard()
        jobs = self.jobs.list_jobs()
        records = []
        budget = 12000

        def add(title, provider, content, url=None, observed_at=None):
            nonlocal budget

            # Individual external strings are bounded before serializing the reference envelope.
            def bounded(value):
                if isinstance(value, str):
                    return value[:1200]
                if isinstance(value, list):
                    return [bounded(v) for v in value[:20]]
                if isinstance(value, dict):
                    return {k: bounded(v) for k, v in value.items()}
                return value

            record = {
                "id": f"S{len(records) + 1}",
                "title": str(title)[:160],
                "provider": provider,
                "observed_at": observed_at,
                "content": bounded(content),
            }
            if isinstance(url, str) and url.startswith("https://"):
                record["url"] = url[:1000]
            size = len(json.dumps(record, ensure_ascii=False))
            if size <= budget:
                records.append(record)
                budget -= size

        add(
            "Workspace status and priorities",
            "ayllin",
            {
                "current_time": datetime.now(timezone.utc).isoformat(),
                "timezone": data["timezone"],
                "worker_healthy": data["worker_healthy"],
                "priorities": data["priorities"],
                "job_email_count": data["job_count"],
                "deadline_count": data["deadline_count"],
                "event_count": data["event_count"],
                "sources": [
                    {
                        k: s.get(k)
                        for k in (
                            "provider",
                            "state",
                            "last_success",
                            "next_sync",
                            "stale",
                            "item_count",
                        )
                    }
                    for s in data["sources"]
                ],
                "limits": "Gmail: latest 50 inbox headers, vacancy filtering. Missing fields are unknown. Connection state does not imply live or complete data.",
            },
            observed_at=data["generated_at"],
        )
        add(
            "Owner resume matching profile",
            "resume",
            {k: data["resume"].get(k) for k in ("summary", "skills", "preferences_unconfirmed")},
        )
        add("LinkedIn basic profile", "linkedin", data["linkedin"])
        add("Discord notification state", "discord", data["notifications"])
        add(
            "Recorded Ayllin project status",
            "project",
            {"note": self.notes.latest(), "wake_word_implemented": False},
        )
        terms = set(
            re.findall(
                r"[a-z0-9+#]{3,}",
                (
                    query + " " + " ".join(m["content"] for m in history if m["role"] == "user")
                ).lower(),
            )
        )

        def overlap(item):
            return len(terms & set(re.findall(r"[a-z0-9+#]{3,}", json.dumps(item).lower())))

        candidates = []
        current_terms = set(re.findall(r"[a-z0-9+#]{3,}", query.lower()))
        calendar_intent = bool(
            re.search(r"deadline|calendar|event|course|class|assignment|meeting", query, re.I)
        )
        job_intent = bool(re.search(r"job|vacanc|role|resume|résumé|career", query, re.I))
        for job in jobs["emails"]:
            content = {
                k: job.get(k)
                for k in (
                    "subject",
                    "sender",
                    "role_title",
                    "received_at",
                    "relevance_score",
                    "match_band",
                    "reasons",
                    "gaps",
                    "evidence",
                )
            }
            score = (
                overlap(content)
                + 3
                * len(
                    current_terms & set(re.findall(r"[a-z0-9+#]{3,}", json.dumps(content).lower()))
                )
                + (30 if job_intent else 0)
            )
            candidates.append(
                (
                    score,
                    job.get("relevance_score", 0),
                    job.get("role_title") or job["subject"],
                    "gmail",
                    content,
                    job.get("url"),
                    job.get("received_at"),
                )
            )
        # Gmail evidence comes exclusively from the vacancy-filtered service above.
        items = [
            i for i in self.imports.overview()["items"] if i["provider"] in {"canvas", "outlook"}
        ]
        for item in items:
            content = {
                k: item.get(k)
                for k in ("kind", "title", "context", "starts_at", "ends_at", "all_day", "status")
            }
            score = (
                overlap(content)
                + 3
                * len(
                    current_terms & set(re.findall(r"[a-z0-9+#]{3,}", json.dumps(content).lower()))
                )
                + (30 if calendar_intent and item.get("kind") in {"event", "assignment"} else 0)
            )
            candidates.append(
                (
                    score,
                    0,
                    item["title"],
                    item["provider"],
                    content,
                    item.get("source_url"),
                    item.get("seen_at"),
                )
            )
        for _, _, title, provider, content, url, observed in sorted(
            candidates, key=lambda c: (-c[0], -c[1])
        )[:12]:
            add(title, provider, content, url, observed)
        return records
