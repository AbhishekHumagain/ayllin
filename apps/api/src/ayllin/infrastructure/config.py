import os
import secrets
from pathlib import Path


def data_dir():
    path = Path(os.environ.get("AYLLIN_DATA_DIR", os.environ.get("LUMI_DATA_DIR", ".data")))
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    return path


def password():
    configured = os.environ.get("AYLLIN_PASSWORD") or os.environ.get("LUMI_PASSWORD")
    if configured:
        return configured
    path = data_dir() / "dashboard-password"
    try:
        with open(path, "x", opener=lambda p, flags: os.open(p, flags, 0o600)) as handle:
            handle.write(secrets.token_urlsafe(24))
    except FileExistsError:
        pass
    return path.read_text().strip()


def mode():
    return os.environ.get("AYLLIN_MODE", "read_only")


def validate_mode():
    if mode() not in {"demo", "read_only"}:
        raise RuntimeError("Use AYLLIN_MODE=read_only, or demo for synthetic scheduler tests.")


def browser_origins():
    """Explicit UI origins permitted through the same-origin frontend proxy."""
    from urllib.parse import urlsplit

    origins = set()
    for value in os.environ.get("AYLLIN_BROWSER_ORIGINS", "").split(","):
        origin = value.strip()
        if not origin:
            continue
        parsed = urlsplit(origin)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or "*" in parsed.netloc
            or parsed.username
            or parsed.password
            or parsed.path
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError(
                "AYLLIN_BROWSER_ORIGINS must contain exact HTTPS origins without paths."
            )
        origins.add(origin)
    return origins


def secure_cookies():
    return os.environ.get("AYLLIN_SECURE_COOKIES", "").lower() == "true"
