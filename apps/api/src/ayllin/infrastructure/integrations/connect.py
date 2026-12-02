"""Local account authorization. No passwords or tokens are accepted on the CLI."""

import argparse
import getpass
import json
import os
from pathlib import Path

from ayllin.infrastructure.integrations.credentials import (
    CANVAS_ORIGIN,
    GOOGLE_SCOPES,
    MS_SCOPES,
    save,
)
from ayllin.infrastructure.store import connect, initialize


def mark_connected(provider):
    with connect() as db:
        db.execute("DELETE FROM imported_items WHERE provider=%s", (provider,))
        db.execute(
            """INSERT INTO integrations(provider,state,next_sync) VALUES (%s, 'ready',0)
                      ON CONFLICT(provider) DO UPDATE SET state='ready',next_sync=0,error=NULL,last_success=NULL,item_count=0,lease_owner=NULL,lease_until=NULL""",
            (provider,),
        )


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("provider", choices=["canvas", "gmail", "outlook", "linkedin"])
    parser.add_argument(
        "--client-file",
        type=Path,
        help="Downloaded Google Desktop OAuth client JSON; never put its contents in chat",
    )
    parser.add_argument("--client-id", help="Microsoft public application client ID (not a secret)")
    args = parser.parse_args()
    initialize()
    print(
        "Connect accounts only while the local Ayllin worker is running. Secrets remain in .data/credentials."
    )
    if args.provider == "canvas":
        print(
            "Canvas: "
            + CANVAS_ORIGIN
            + "\nEnter a Canvas access token locally. Ayllin only makes GET requests."
        )
        token = getpass.getpass("Canvas token (hidden): ").strip()
        if not token:
            parser.error("Token cannot be empty")
        save("canvas", {"origin": CANVAS_ORIGIN, "token": token})
    elif args.provider == "linkedin":
        print(
            "Use a member access token authorized for openid and profile in the official LinkedIn Developer Portal. Not your password or session cookie."
        )
        token = getpass.getpass("LinkedIn access token (hidden): ").strip()
        if not token or any(c.isspace() for c in token):
            parser.error("A nonempty access token without whitespace is required")
        save("linkedin", {"token": token})
    elif args.provider == "gmail":
        if not args.client_file:
            parser.error(
                "--client-file is required; download a Desktop OAuth client from Google Cloud"
            )
        from google_auth_oauthlib.flow import InstalledAppFlow

        flow = InstalledAppFlow.from_client_secrets_file(
            str(args.client_file), GOOGLE_SCOPES, autogenerate_code_verifier=True
        )
        # Google requires an ordinary system browser; embedded user-agents are unsupported.
        credentials = flow.run_local_server(
            host="127.0.0.1",
            port=0,
            open_browser=True,
            timeout_seconds=300,
            authorization_prompt_message="Authorize Ayllin in the system browser: {url}",
        )
        save("gmail", json.loads(credentials.to_json()))
    else:
        if not args.client_id:
            parser.error("--client-id is required; register a Microsoft public client application")
        import msal

        cache = msal.SerializableTokenCache()
        app = msal.PublicClientApplication(
            args.client_id,
            authority="https://login.microsoftonline.com/common",
            token_cache=cache,
            timeout=15,
        )
        flow = app.initiate_device_flow(scopes=MS_SCOPES)
        if "user_code" not in flow:
            raise SystemExit(
                "Microsoft authorization could not start. Check public-client registration and tenant policy."
            )
        print(flow["message"])
        result = app.acquire_token_by_device_flow(flow)
        if "access_token" not in result:
            raise SystemExit(
                "Authorization did not complete. No connection saved. Check tenant policy or try again."
            )
        save("outlook", {"client_id": args.client_id, "cache": cache.serialize()})
    mark_connected(args.provider)
    print(
        "Authorization saved locally. The running Ayllin worker will attempt a read-only import shortly."
    )


if __name__ == "__main__":
    main()
