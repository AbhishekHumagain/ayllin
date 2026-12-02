"""Generate a private VPS .env once; never print credentials or overwrite existing config."""

import argparse
import os
import re
import secrets
from pathlib import Path


def configure(directory: Path, network: str, image: str):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", network):
        raise ValueError("Invalid Docker network name.")
    if not re.fullmatch(r"ghcr\.io/abhishekhumagain/ayllin:[a-f0-9]{40}", image):
        raise ValueError("Use the full 40-character commit SHA image tag.")
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    db_password = secrets.token_urlsafe(32)
    password = secrets.token_urlsafe(32)
    text = "\n".join(
        [
            f"AYLLIN_EDGE_NETWORK={network}",
            f"AYLLIN_IMAGE={image}",
            f"POSTGRES_PASSWORD={db_password}",
            f"AYLLIN_DATABASE_URL=postgresql://ayllin:{db_password}@ayllin-db:5432/ayllin",
            f"AYLLIN_PASSWORD={password}",
            "AYLLIN_BROWSER_ORIGINS=https://ayllin.abhishekhumagain.com.np,https://api.ayllin.abhishekhumagain.com.np",
            "",
        ]
    )
    path = directory / ".env"
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w") as stream:
        stream.write(text)
    print("Private .env created. Keep it on the VPS; do not paste its contents into chat.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path(__file__).parent)
    parser.add_argument("--network", required=True)
    parser.add_argument("--image", required=True)
    args = parser.parse_args()
    configure(args.directory, args.network, args.image)
