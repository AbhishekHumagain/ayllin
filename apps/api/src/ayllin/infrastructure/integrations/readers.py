"""GET-only, bounded snapshots. No bodies, attachments, grades, or writes."""

import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlsplit

import httpx

from ayllin.infrastructure.config import data_dir
from ayllin.infrastructure.integrations.credentials import CANVAS_ORIGIN


class ImportProblem(Exception):
    def __init__(self, message, reconnect=False, delay=300):
        super().__init__(message)
        self.reconnect = reconnect
        self.delay = delay


def timestamp(value):
    if not value:
        return None
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Ambiguous timestamp")
    return result.timestamp()


def graph_time(value):
    if not value:
        return None
    text = value["dateTime"]
    # Prefer: outlook.timezone="UTC" forces even all-day instances into UTC.
    if value.get("timeZone") not in ("UTC", "Etc/UTC"):
        raise ValueError("Unexpected calendar timezone; needs review")
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return (
        parsed.replace(tzinfo=timezone.utc).timestamp()
        if parsed.tzinfo is None
        else parsed.timestamp()
    )


def item(key, kind, title, context="", starts=None, ends=None, all_day=False, status="", url=None):
    return dict(
        external_id=str(key),
        kind=kind,
        title=str(title or "(Untitled)")[:1000],
        context=str(context)[:1000],
        starts_at=starts,
        ends_at=ends,
        all_day=bool(all_day),
        status=status,
        source_url=url,
    )


class Reader:
    def __init__(self, provider, token, transport=None):
        endpoints = {
            "canvas": (CANVAS_ORIGIN, "/api/v1/"),
            "gmail": ("https://gmail.googleapis.com", "/gmail/v1/"),
            "outlook": ("https://graph.microsoft.com", "/v1.0/"),
            "linkedin": ("https://api.linkedin.com", "/v2/"),
        }
        self.origin, self.prefix = endpoints[provider]
        self.client = httpx.Client(
            timeout=15,
            follow_redirects=False,
            transport=transport,
            headers={
                "Authorization": "Bearer " + token,
                "Prefer": 'outlook.timezone="UTC"',
                "Accept": "application/json",
            },
        )
        self.deadline = time.monotonic() + 150
        self.requests = 0

    def get(self, url, params=None):
        parts = urlsplit(url)
        if (
            parts.scheme + "://" + parts.netloc != self.origin
            or not parts.path.startswith(self.prefix)
            or parts.username
            or parts.password
            or parts.fragment
        ):
            raise ImportProblem("Unsafe provider pagination link rejected.")
        self.requests += 1
        if self.requests > 200 or time.monotonic() > self.deadline:
            raise ImportProblem(
                "Import limit reached; previous snapshot retained. Narrow the source before retrying."
            )
        response = self.client.get(url, params=params)
        if response.status_code in (401, 403):
            raise ImportProblem(
                "Access denied or expired. Reconnect the account or check school/organization permissions.",
                reconnect=True,
            )
        if response.status_code == 429:
            wait = response.headers.get("Retry-After", "300")
            raise ImportProblem(
                "Provider rate limit reached. Import deferred.",
                delay=min(3600, max(60, int(wait))) if wait.isdigit() else 300,
            )
        if response.status_code != 200:
            raise ImportProblem(
                "Provider unavailable or request rejected. Previous snapshot retained."
            )
        return response

    def pages(self, url, params=None, canvas=False):
        for _ in range(20):
            response = self.get(url, params)
            payload = response.json()
            yield from (payload if canvas else payload.get("value", []))
            url = (
                response.links.get("next", {}).get("url")
                if canvas
                else payload.get("@odata.nextLink")
            )
            if not url:
                return
            params = None
        raise ImportProblem("Pagination limit reached. Previous snapshot retained.")

    def canvas(self):
        records = []
        courses = list(
            self.pages(
                self.origin + "/api/v1/courses",
                {"enrollment_state": "active", "enrollment_type": "student", "per_page": 100},
                canvas=True,
            )
        )
        for course in courses:
            cid = quote(str(course["id"]), safe="")
            name = course.get("name") or course.get("course_code") or "Course"
            records.append(
                item("course:" + cid, "course", name, url=self.origin + "/courses/" + cid)
            )
            for assignment in self.pages(
                self.origin + "/api/v1/courses/" + cid + "/assignments",
                {"per_page": 100, "include[]": "submission", "override_assignment_dates": "true"},
                canvas=True,
            ):
                aid = quote(str(assignment["id"]), safe="")
                state = (assignment.get("submission") or {}).get("workflow_state", "unknown")
                records.append(
                    item(
                        "assignment:" + cid + ":" + aid,
                        "assignment",
                        assignment.get("name"),
                        name,
                        starts=timestamp(assignment.get("due_at")),
                        status=state,
                        url=self.origin + "/courses/" + cid + "/assignments/" + aid,
                    )
                )
        return records

    def gmail(self):
        root = self.origin + "/gmail/v1/users/me/messages"
        messages = (
            self.get(root, {"maxResults": 50, "labelIds": "INBOX"}).json().get("messages", [])
        )
        records = []
        for message in messages:
            mid = quote(str(message["id"]), safe="")
            data = self.get(
                root + "/" + mid,
                [
                    ("format", "metadata"),
                    ("metadataHeaders", "Subject"),
                    ("metadataHeaders", "From"),
                ],
            ).json()
            headers = {
                h["name"].lower(): h["value"] for h in data.get("payload", {}).get("headers", [])
            }
            if (data_dir() / "job-profile.json").exists():
                from ayllin.domain.matching import vacancy_email

                if not vacancy_email(headers.get("subject", ""), headers.get("from", "")):
                    continue
            records.append(
                item(
                    mid,
                    "email",
                    headers.get("subject"),
                    headers.get("from", ""),
                    starts=int(data["internalDate"]) / 1000,
                    status="unread" if "UNREAD" in data.get("labelIds", []) else "read",
                    url="https://mail.google.com/mail/u/0/#inbox/" + mid,
                )
            )
        return records

    def outlook(self):
        root = self.origin + "/v1.0/me"
        messages = (
            self.get(
                root + "/mailFolders/inbox/messages",
                {
                    "$top": 50,
                    "$orderby": "receivedDateTime desc",
                    "$select": "id,subject,from,receivedDateTime,isRead,webLink",
                },
            )
            .json()
            .get("value", [])
        )
        records = []
        for message in messages:
            sender = (message.get("from") or {}).get("emailAddress", {})
            records.append(
                item(
                    "email:" + message["id"],
                    "email",
                    message.get("subject"),
                    sender.get("address", ""),
                    starts=timestamp(message.get("receivedDateTime")),
                    status="read" if message.get("isRead") else "unread",
                    url=message.get("webLink"),
                )
            )
        now = datetime.now(timezone.utc)
        for event in self.pages(
            root + "/calendarView",
            {
                "startDateTime": now.isoformat(),
                "endDateTime": (now + timedelta(days=30)).isoformat(),
                "$top": 100,
                "$select": "id,subject,start,end,isAllDay,isCancelled,webLink",
            },
        ):
            records.append(
                item(
                    "event:" + event["id"],
                    "event",
                    event.get("subject"),
                    "Outlook calendar",
                    starts=graph_time(event.get("start")),
                    ends=graph_time(event.get("end")),
                    all_day=event.get("isAllDay", False),
                    status="cancelled" if event.get("isCancelled") else "scheduled",
                    url=event.get("webLink"),
                )
            )
        return records

    def linkedin(self):
        data = self.get(self.origin + "/v2/userinfo").json()
        subject = data.get("sub")
        if not isinstance(subject, str) or not subject:
            raise ImportProblem(
                "LinkedIn returned no profile identifier. Check that openid and profile access are enabled.",
                reconnect=True,
            )
        # This is profile import only, not a Ayllin login or identity-verification claim.
        return [
            item(
                subject,
                "profile",
                data.get("name") or "LinkedIn member",
                "LinkedIn basic profile only",
                status="imported",
            )
        ]

    def read(self, provider):
        try:
            return getattr(self, provider)()
        finally:
            self.client.close()
