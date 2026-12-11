"""Build the real pinned Ayllin download and exercise Swagger after renaming."""

import io
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

from ayllin.application.projects import NetryxaService
from ayllin.infrastructure.netryxa import NETRYXA_REVISION, NetryxaTemplate


def main():
    # Resolve macOS /tmp symlinks so MSBuild uses one canonical project path.
    with tempfile.TemporaryDirectory(prefix="ayllin-netryxa-check-") as directory:
        root = Path(directory).resolve()
        name, payload = NetryxaService(NetryxaTemplate()).download("Inventory")
        print(f"Checking {name} from Netryxa {NETRYXA_REVISION}", flush=True)
        with ZipFile(io.BytesIO(payload)) as archive:
            archive.extractall(root)
        project = root / "Inventory"
        commands = [
            [
                "dotnet",
                "restore",
                "Inventory.sln",
                "--configfile",
                "nuget.config",
                "--disable-parallel",
                "-p:NuGetAuditMode=all",
                "-p:WarningsAsErrors=NU1903%3BNU1904",
            ],
            ["dotnet", "build", "Inventory.sln", "-c", "Release", "--no-restore"],
            [
                sys.executable,
                "tools/check_swagger_startup.py",
                "--dll",
                "Inventory.API/bin/Release/net10.0/Inventory.API.dll",
            ],
        ]
        for command in commands:
            subprocess.run(command, cwd=project, check=True)


if __name__ == "__main__":
    main()
