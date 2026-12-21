"""Bounded, cached source access to a reviewed Netryxa revision; no code is executed."""

import io
import re
import stat
import xml.etree.ElementTree as ET
from pathlib import PurePosixPath
from threading import Lock
from zipfile import BadZipFile, ZipFile

import httpx

from ayllin.domain.errors import ApplicationError

NETRYXA_REVISION = "07554b8d4421b0ffc6fe308cabb31da0a38ceaa9"
NETRYXA_ARCHIVE = f"https://codeload.github.com/AbhishekHumagain/Netryxa/zip/{NETRYXA_REVISION}"
MAX_DOWNLOAD = 12 * 1024 * 1024
MAX_EXPANDED = 50 * 1024 * 1024
MAX_FILES = 1500
ROOT_FILES = {
    "Static.sln",
    "Directory.Packages.props",
    "global.json",
    "nuget.config",
    "Dockerfile",
    "docker-compose.yml",
    ".dockerignore",
    ".editorconfig",
    ".gitignore",
    ".env.example",
    "README.md",
    "LICENSE",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "common.proto",
    ".gitlab-ci.yml",
}
EXTENSIONS = {
    ".cs",
    ".csproj",
    ".resx",
    ".json",
    ".proto",
    ".html",
    ".css",
    ".js",
    ".md",
    ".py",
    ".yml",
    ".yaml",
    ".props",
    ".targets",
    ".svg",
    ".png",
    ".ico",
}
SKIP = {"bin", "obj", ".git", ".idea", ".vs", "node_modules", "__pycache__", "Logs", "logs"}
EXTRA_DIRS = {"keycloak", "docs", ".github", "tools", "portal", "tests", ".template.config"}


def patch_framework_packages(payload: bytes) -> bytes:
    # Keep the pinned .NET 10 family on the fixed patch level for CVE-2026-133289.
    # https://github.com/dotnet/announcements/issues/550
    try:
        root = ET.fromstring(payload)
    except ET.ParseError:
        raise ValueError("Invalid central package configuration") from None
    changed = False
    for package in root.iter("PackageVersion"):
        version = re.fullmatch(r"10\.0\.(\d+)", package.get("Version", ""))
        if (
            package.get("Include", "").startswith(("Microsoft.", "System."))
            and version
            and int(version[1]) < 16
        ):
            package.set("Version", "10.0.16")
            changed = True
    return ET.tostring(root, encoding="utf-8") if changed else payload


def read_template(payload: bytes) -> tuple[tuple[str, bytes], ...]:
    if len(payload) > MAX_DOWNLOAD:
        raise ValueError("Template download exceeds size limit")
    with ZipFile(io.BytesIO(payload)) as archive:
        entries = archive.infolist()
        if len(entries) > MAX_FILES or sum(entry.file_size for entry in entries) > MAX_EXPANDED:
            raise ValueError("Template contents exceed size limit")
        roots = {PurePosixPath(entry.filename).parts[0] for entry in entries if entry.filename}
        if len(roots) != 1:
            raise ValueError("Unexpected template root")
        paths = []
        for entry in entries:
            if (
                "\\" in entry.filename
                or entry.filename.startswith("/")
                or any(part in {"", ".", ".."} for part in entry.filename.rstrip("/").split("/"))
                or stat.S_ISLNK(entry.external_attr >> 16)
            ):
                raise ValueError("Invalid template path")
            if entry.is_dir():
                continue
            relative = PurePosixPath(*PurePosixPath(entry.filename).parts[1:])
            paths.append((entry, relative))
        projects = {
            path.parts[0]
            for _, path in paths
            if len(path.parts) == 2
            and path.parts[0].startswith("Static.")
            and path.name == path.parts[0] + ".csproj"
        }
        files = []
        seen = set()
        for entry, path in paths:
            if not path.parts or SKIP.intersection(path.parts):
                continue
            if path.name.startswith(".env") and path.name != ".env.example":
                continue
            allowed = (
                path.name in ROOT_FILES
                if len(path.parts) == 1
                else (
                    path.parts[0] in projects | EXTRA_DIRS
                    and (path.suffix in EXTENSIONS or path.name == "Dockerfile")
                )
            )
            if not allowed:
                continue
            key = str(path)
            if key in seen:
                raise ValueError("Duplicate template path")
            seen.add(key)
            data = archive.read(entry)
            if key == "Directory.Packages.props":
                data = patch_framework_packages(data)
            files.append((key, data))
        if not {"Static.sln", "Static.API/Static.API.csproj", "LICENSE"}.issubset(seen):
            raise ValueError("Incomplete Netryxa template")
        return tuple(sorted(files))


class NetryxaTemplate:
    def __init__(self):
        self._files = None
        self._lock = Lock()

    def files(self) -> tuple[tuple[str, bytes], ...]:
        with self._lock:
            if self._files is None:
                try:
                    chunks = bytearray()
                    with httpx.stream(
                        "GET", NETRYXA_ARCHIVE, timeout=20, follow_redirects=False
                    ) as response:
                        response.raise_for_status()
                        for chunk in response.iter_bytes():
                            chunks.extend(chunk)
                            if len(chunks) > MAX_DOWNLOAD:
                                raise ValueError("Template download exceeds size limit")
                    self._files = read_template(bytes(chunks))
                except (httpx.HTTPError, ValueError, BadZipFile, UnicodeError, OSError) as exc:
                    raise ApplicationError(
                        "The Netryxa template is temporarily unavailable. Please try again.", 503
                    ) from exc
            return self._files
