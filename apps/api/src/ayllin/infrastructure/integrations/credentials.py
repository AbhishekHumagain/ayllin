import json
import os
import tempfile
from pathlib import Path

from ayllin.infrastructure.config import data_dir

PROVIDERS = ("canvas", "gmail", "outlook", "linkedin")
CANVAS_ORIGIN = "https://canvas.msstate.edu"
GOOGLE_SCOPES = ["https://www.googleapis.com/auth/gmail.metadata"]
MS_SCOPES = ["Mail.ReadBasic", "Calendars.ReadBasic"]


def credential_path(provider):
    if provider not in PROVIDERS and provider != "discord":
        raise ValueError("Unknown provider")
    directory = data_dir() / "credentials"
    directory.mkdir(mode=0o700, exist_ok=True)
    return directory / (provider + ".json")


def load(provider):
    path = credential_path(provider)
    return json.loads(path.read_text()) if path.exists() else None


def save(provider, value):
    path = credential_path(provider)
    write_private_json(path, value)


def write_private_json(path, value):
    fd, temporary = tempfile.mkstemp(dir=str(path.parent))
    try:
        with os.fdopen(fd, "w") as handle:
            json.dump(value, handle)
        os.replace(temporary, path)
    finally:
        if Path(temporary).exists():
            Path(temporary).unlink()


def access_token(provider):
    value = load(provider)
    if value is None:
        raise PermissionError("Account not connected")
    if provider in ("canvas", "linkedin"):
        return value["token"]
    if provider == "gmail":
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials

        credentials = Credentials.from_authorized_user_info(value, scopes=GOOGLE_SCOPES)
        if not credentials.valid:
            credentials.refresh(
                lambda *args, **kwargs: Request()(*args, **dict(kwargs, timeout=15))
            )
            save(provider, json.loads(credentials.to_json()))
        return credentials.token
    import msal

    cache = msal.SerializableTokenCache()
    cache.deserialize(value["cache"])
    app = msal.PublicClientApplication(
        value["client_id"],
        authority="https://login.microsoftonline.com/common",
        token_cache=cache,
        timeout=15,
    )
    accounts = app.get_accounts()
    result = app.acquire_token_silent(MS_SCOPES, account=accounts[0]) if accounts else None
    if cache.has_state_changed:
        save(provider, dict(value, cache=cache.serialize()))
    if not result or "access_token" not in result:
        raise PermissionError("Reconnect Outlook")
    return result["access_token"]
