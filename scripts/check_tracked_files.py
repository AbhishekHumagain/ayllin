"""Fail CI if local secrets, runtime data or generated outputs enter version control."""

import subprocess
from pathlib import PurePosixPath

paths = subprocess.check_output(["git", "ls-files", "-z"]).decode().split("\0")
for name in filter(None, paths):
    path = PurePosixPath(name)
    prohibited = {".data", ".local-history", ".venv", "node_modules", ".gradle", "credentials"}
    if (
        prohibited.intersection(path.parts)
        or path.name == "local.properties"
        or (path.name.startswith(".env") and path.name != ".env.example")
        or path.suffix in {".db", ".onnx", ".wav", ".pem", ".key", ".jks"}
    ):
        raise SystemExit(f"Private/generated file tracked: {name}")
print("Tracked file privacy checks passed.")
