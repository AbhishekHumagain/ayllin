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
