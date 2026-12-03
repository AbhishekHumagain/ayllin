"""Private credential import. No credentials are returned, logged, or exported."""

import json
import secrets
import threading

from google.oauth2.credentials import Credentials

from ayllin.domain.errors import ApplicationError
from ayllin.infrastructure.config import data_dir
from ayllin.infrastructure.integrations.connect import mark_connected
from ayllin.infrastructure.integrations.credentials import (
    GOOGLE_SCOPES,
    load,
    save,
    write_private_json,
)
from ayllin.infrastructure.store import connect

_lock = threading.Lock()


def normalize_credentials(provider, value):
    if provider == "linkedin":
        token = value.get("token")
        if (
            not isinstance(token, str)
            or not token
            or not token.isascii()
            or len(token) > 4096
            or any(c.isspace() for c in token)
        ):
            raise ApplicationError("LinkedIn credential format is invalid.", 422)
        return {"token": token}
    try:
        for key in ("client_id", "client_secret", "refresh_token"):
            field = value.get(key)
            if not isinstance(field, str) or not field or len(field) > 4096:
                raise ValueError("Invalid credential field")
        if value.get("expiry") is not None and not isinstance(value["expiry"], str):
            raise ValueError("Invalid expiry")
        if set(value.get("scopes", [])) != set(GOOGLE_SCOPES):
            raise ValueError("Scope mismatch")
        if (
            value.get("token_uri", "https://oauth2.googleapis.com/token")
            != "https://oauth2.googleapis.com/token"
        ):
            raise ValueError("Unknown token endpoint")
        result = Credentials.from_authorized_user_info(value, scopes=GOOGLE_SCOPES)
        return json.loads(result.to_json())
    except (ValueError, TypeError, KeyError):
        raise ApplicationError(
            "Gmail requires an existing metadata-only Desktop OAuth credential.", 422
        ) from None


def normalize_profile(profile):
    if not isinstance(profile.get("summary", ""), str) or len(profile.get("summary", "")) > 8000:
        raise ApplicationError("Invalid matching profile.", 422)
    for key, maximum in [("skills", 100), ("preferences_unconfirmed", 30)]:
        values = profile.get(key, [])
        if (
            not isinstance(values, list)
            or len(values) > maximum
            or any(not isinstance(v, str) or len(v) > 500 for v in values)
        ):
            raise ApplicationError("Invalid matching profile.", 422)
    # Local filesystem paths never become cloud resume permissions.
    result = {
        k: v
        for k, v in profile.items()
        if k
        in {
            "summary",
            "skills",
            "experience_years",
            "priorities",
            "preferences_unconfirmed",
            "note",
        }
    }
    result["sources"] = []
    return result


class LocalConnectionImporter:
    def restore(self, credentials, profile):
        if len(json.dumps({"credentials": credentials, "profile": profile}).encode()) > 24000:
            raise ApplicationError("Connection transfer is too large.", 413)
        normalized = {
            provider: normalize_credentials(provider, value)
            for provider, value in credentials.items()
        }
        clean_profile = normalize_profile(profile) if profile is not None else None
        with _lock:
            pending = {}
            for provider, value in normalized.items():
                current = load(provider)
                if current is None:
                    pending[provider] = value
                    continue
                fields = (
                    ("token",)
                    if provider == "linkedin"
                    else ("client_id", "client_secret", "refresh_token")
                )
                same = all(
                    secrets.compare_digest(
                        str(current.get(key, "")).encode(), str(value.get(key, "")).encode()
                    )
                    for key in fields
                )
                if not same:
                    raise ApplicationError(
                        "A different target connection already exists. Existing credentials were retained.",
                        409,
                    )
            profile_imported = (
                clean_profile is not None and not (data_dir() / "job-profile.json").exists()
            )
            if profile_imported:
                write_private_json(data_dir() / "job-profile.json", clean_profile)
            for provider, value in pending.items():
                save(provider, value)
                mark_connected(provider)
            # Repair a retry after a process exit between file save and database registration.
            for provider in normalized.keys() - pending.keys():
                with connect() as db:
                    registered = db.execute(
                        "SELECT provider FROM integrations WHERE provider=%s", (provider,)
                    ).fetchone()
                if registered is None:
                    mark_connected(provider)
        return {"ok": True, "providers": sorted(normalized), "profile_imported": profile_imported}
