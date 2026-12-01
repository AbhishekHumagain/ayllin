"""Offline backup/restore with integrity checking; never overwrites a destination."""

import argparse
import os
import sqlite3
from pathlib import Path


def copy_database(source, destination):
    if destination.exists():
        raise ValueError("Destination exists; choose a new path")
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(destination), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    try:
        with sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True) as src:
            if src.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Source integrity check failed")
            with sqlite3.connect(str(destination)) as dst:
                src.backup(dst)
                if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise ValueError("Destination integrity check failed")
    except BaseException:
        destination.unlink()
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    copy_database(args.source, args.destination)
    print("Database copied and integrity verified.")
