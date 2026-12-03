"""Install the fixed Ryan English male model with pinned SHA-256 verification."""

import argparse
import hashlib
import os
import tempfile
from pathlib import Path

import httpx

from ayllin.infrastructure.config import data_dir

BASE_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/ryan/high/"
ASSETS = {
    "en_US-ryan-high.onnx.json": (
        4166,
        "c6d3b98f08315cb4bebf0d49d50fc4ff491b503c64b940cd3d5ca28543b48011",
    ),
    "MODEL_CARD": (265, "7c3b337dd4e96c3f311f476118b15d93867aefa4bee54263e250c45f759fad0d"),
    "en_US-ryan-high.onnx": (
        120786792,
        "b3990d7606e183ec8dbfba70a4607074f162de1a0c412e0180d1ff60bb154eca",
    ),
}


def verified(path: Path, size: int, digest: str) -> bool:
    if not path.is_file() or path.stat().st_size != size:
        return False
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest() == digest


def install(directory: Path, client: httpx.Client):
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    for name, (size, digest) in ASSETS.items():
        destination = directory / name
        if verified(destination, size, digest):
            continue
        fd, temporary = tempfile.mkstemp(prefix=".download-", dir=directory)
        try:
            received = 0
            check = hashlib.sha256()
            with os.fdopen(fd, "wb") as output, client.stream("GET", BASE_URL + name) as response:
                response.raise_for_status()
                for chunk in response.iter_bytes(1024 * 1024):
                    received += len(chunk)
                    if received > size:
                        raise ValueError("Voice asset exceeded its expected size.")
                    check.update(chunk)
                    output.write(chunk)
            if received != size or check.hexdigest() != digest:
                raise ValueError("Voice asset checksum did not match. Previous files retained.")
            os.replace(temporary, destination)
        finally:
            Path(temporary).unlink(missing_ok=True)
    print("Ryan voice files verified and installed in the private data volume.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--test", action="store_true", help="Synthesize a short non-private sample."
    )
    args = parser.parse_args()
    with httpx.Client(
        timeout=httpx.Timeout(90, connect=15), follow_redirects=True, trust_env=False
    ) as client:
        install(data_dir() / "voices", client)
    if args.test:
        import io
        import wave

        from ayllin.infrastructure.speech import synthesize

        result = synthesize("Hello. I am Ayllin. Your server voice is ready.")
        with wave.open(io.BytesIO(result)) as audio:
            if audio.getnframes() <= 0:
                raise RuntimeError("Voice produced empty audio.")
            print(f"Voice synthesis passed: {audio.getnframes()} audio frames.")


if __name__ == "__main__":
    main()
