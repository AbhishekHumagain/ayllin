# Cloud voice and existing connections

The hosted API has its own PostgreSQL database and private data volume. Connections and voice files on the Mac are not automatically available there. Use the existing Hostinger web console; SSH is not required. Existing Vital30 and other applications remain running.

## Upgrade the backend

Use the full commit SHA whose GitHub **Validate Ayllin** and **Publish and deploy Ayllin / publish** jobs have succeeded. The CI runner remains disabled until configured separately. Replace `FULL_COMMIT_SHA` below.

```sh
(
set -eu
release=FULL_COMMIT_SHA
image="ghcr.io/abhishekhumagain/ayllin:$release"
docker pull "$image"
bundle=$(docker create "$image")
trap 'docker rm "$bundle" >/dev/null' EXIT
docker cp "$bundle:/app/ops/hostinger/compose.yaml" /opt/ayllin/compose.next.yaml
docker compose --project-name ayllin --env-file /opt/ayllin/.env \
  -f /opt/ayllin/compose.next.yaml config --quiet
cp -p /opt/ayllin/compose.yaml "/opt/ayllin/compose.before-$(date -u +%Y%m%dT%H%M%SZ).yaml"
mv /opt/ayllin/compose.next.yaml /opt/ayllin/compose.yaml
bash /opt/ayllin/deploy.sh "$release"
docker compose --project-name ayllin --env-file /opt/ayllin/.env \
  -f /opt/ayllin/compose.yaml exec -T ayllin-api \
  /app/.venv/bin/python -m ayllin.voice_setup --test
)
```

Only the Ayllin Compose file is refreshed; `.env`, credentials, PostgreSQL volume and other deployment files are retained. The API limit becomes 1.5 GiB for neural speech. The deployment script backs up Ayllin's database and checks the app pair's health. Model installation verifies pinned SHA-256 digests and synthesizes a fixed public sample. No audio or model is committed to Git. Refresh **Ask Ayllin → Refresh voice status** afterward.

If a model download fails, rerun only the `voice_setup --test` command after correcting outbound access; completed verified files are reused. See [voice attribution and runtime details](LOCAL_VOICE.md).

## Transfer existing accounts from the Mac

After the updated API is deployed, stop the local Ayllin process using **Ctrl+C in the terminal running it**. Leave the cloud worker running. Then, from the updated repository on your Mac:

```sh
uv run --frozen python -m ayllin.transfer --include-profile --source-worker-stopped
```

Enter the **cloud workspace password** at the hidden terminal prompt. It is not the old Mac password. Do not paste it, OAuth tokens, `.env` contents or credential JSON into chat or the web console. The tool sends only existing Gmail and LinkedIn credentials plus the optional matching profile directly to the fixed deployed HTTPS API, verifies TLS, and refuses redirects. No SSH or file upload is needed.

After success, the local copies remain private and local imports are paused. Refresh **Connections** on the deployed site; the cloud worker will verify access. Expired or revoked provider credentials still require fresh local authorization before transfer. The retry accepts identical credentials without resetting an already connected account.

This transfers the matching profile's summary and skills, with resume paths removed. It does not transfer resume PDFs, old imported email snapshots or Discord settings. The cloud worker performs a fresh bounded read-only import (latest 50 inbox message headers, then vacancy filtering) and continues Gmail checks every three hours. Configure the Discord webhook in the hosted Connections page if cloud alerts are wanted. The first import establishes a quiet baseline.

## Android

Version 0.5 defaults to `https://api.ayllin.abhishekhumagain.com.np` with demo mode off. Open **Server**, enter the cloud workspace password, then connect. USB port reversal is not needed for the deployed API. The password remains memory-only. Voice playback requires the backend model setup above. Custom wake-word activation remains unimplemented.
