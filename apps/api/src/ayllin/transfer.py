"""Transfer existing connections directly to the deployed server over verified HTTPS."""

import argparse
import getpass
import json
from urllib.parse import urlsplit

import httpx

from ayllin.infrastructure.config import data_dir
from ayllin.infrastructure.integrations.credentials import load
from ayllin.infrastructure.store import connect

SERVER = "https://api.ayllin.abhishekhumagain.com.np"


def validate_server(value):
    parsed = urlsplit(value.rstrip("/"))
    if (
        parsed.scheme != "https"
        or parsed.hostname != "api.ayllin.abhishekhumagain.com.np"
        or parsed.port not in (None, 443)
        or parsed.username
        or parsed.password
        or parsed.path
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Use the deployed Ayllin HTTPS API origin.")
    return value.rstrip("/")


def payload(providers, include_profile):
    credentials = {provider: load(provider) for provider in providers}
    if any(value is None for value in credentials.values()):
        raise ValueError("An existing local connection was not found. Connect it locally first.")
    result = {"credentials": credentials}
    if include_profile:
        path = data_dir() / "job-profile.json"
        if path.exists():
            profile = json.loads(path.read_text())
            profile.pop("sources", None)
            result["profile"] = profile
    if len(json.dumps(result).encode()) > 24000:
        raise ValueError("The connection transfer is too large.")
    return result


def send(client: httpx.Client, data: dict):
    response = client.post("/api/connections/import", json=data)
    if response.is_redirect:
        raise RuntimeError("The server redirected this request. Credentials were not forwarded.")
    if response.status_code == 401:
        raise RuntimeError("The cloud workspace password was rejected.")
    if response.status_code == 404:
        raise RuntimeError("Deploy the updated backend before transferring connections.")
    if response.status_code == 409:
        raise RuntimeError(
            "A target connection already exists; existing cloud credentials were retained."
        )
    if not response.is_success:
        raise RuntimeError(f"Cloud connection import failed (HTTP {response.status_code}).")
    return response.json()


def pause_local(providers):
    with connect() as db:
        db.begin_write()
        for provider in providers:
            db.execute(
                "UPDATE integrations SET state='paused',lease_owner=NULL,lease_until=NULL WHERE provider=%s",
                (provider,),
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", default=SERVER)
    parser.add_argument(
        "--providers", nargs="+", choices=["gmail", "linkedin"], default=["gmail", "linkedin"]
    )
    parser.add_argument("--include-profile", action="store_true")
    parser.add_argument(
        "--source-worker-stopped",
        action="store_true",
        required=True,
        help="Confirm the local worker is stopped for this cutover.",
    )
    args = parser.parse_args()
    origin = validate_server(args.server)
    data = payload(args.providers, args.include_profile)
    print("Destination: " + origin)
    print(
        "Providers: "
        + ", ".join(args.providers)
        + ". Local credentials remain private; the cloud password is not saved."
    )
    password = getpass.getpass("Cloud workspace password: ")
    try:
        with httpx.Client(
            base_url=origin,
            auth=("ayllin", password),
            timeout=45,
            follow_redirects=False,
            trust_env=False,
        ) as client:
            result = send(client, data)
    except httpx.HTTPError:
        raise SystemExit(
            "Connection failed. No credential values were logged. Check HTTPS and server availability."
        ) from None
    pause_local(args.providers)
    print("Cloud connections queued: " + ", ".join(result["providers"]))
    print("Matching profile imported: " + str(result.get("profile_imported", False)))
    print(
        "Local imports for these providers are paused. The cloud worker will verify access shortly."
    )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from None
