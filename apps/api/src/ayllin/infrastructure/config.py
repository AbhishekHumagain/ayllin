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


def validate_mode():
    if os.environ.get("AYLLIN_MODE", "demo") != "demo":
        raise RuntimeError("Only demo mode is implemented. Set AYLLIN_MODE=demo.")
