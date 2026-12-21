# Ollama conversations

Ayllin's first conversation milestone combines local model inference, persistent conversation history, explicit owner preferences and bounded retrieval from existing account snapshots. It supports questions such as “What should I focus on today?”, followed by “Which job fits my profile best, and why?” and “What skills overlap with that role?”

## Local setup

Ayllin defaults to the installed `qwen3:4b` model and loopback Ollama API:

```sh
OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NO_CLOUD=1 ollama serve
# In another terminal, only if the model is absent:
ollama pull qwen3:4b
# From the Ayllin repository:
make start
```

Use **Ask Ayllin** in the web dashboard. The page reports model readiness. Start a conversation, ask follow-ups, reopen saved conversations, and inspect answer sources. **What Ayllin remembers** lets you explicitly add or delete preferences; the model cannot write memory itself. Saved preferences apply to new and existing conversations on the same backend.

`AYLLIN_OLLAMA_URL` and `AYLLIN_OLLAMA_MODEL` are server environment variables. HTTP is restricted to loopback/private IPs and known Docker host names; an explicitly configured HTTPS origin is supported. Redirects, credentials embedded in URLs and cloud-named models are rejected. There is no automatic cloud fallback, model download, shell access, message sending or account modification.

## Hosted setup through the Hostinger web console

Keep using `/opt/ayllin/.env` and the existing Ayllin database/data volumes. No SSH is required. After the new release image has published, replace `FULL_COMMIT_SHA` below. This updates only the Ayllin Compose configuration, creates an isolated Ollama service with no published host port, pulls the model into a persistent Docker volume, and deploys the Ayllin app pair using the existing backup/health-check script.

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
docker compose --project-name ayllin --env-file /opt/ayllin/.env \
  -f /opt/ayllin/compose.yaml --profile conversation up -d --no-deps ayllin-ollama
docker compose --project-name ayllin --env-file /opt/ayllin/.env \
  -f /opt/ayllin/compose.yaml exec -T ayllin-ollama ollama pull qwen3:4b
bash /opt/ayllin/deploy.sh "$release"
)
```

The optional `conversation` profile starts Ollama with a 6 GiB limit, two CPUs, one loaded model and one concurrent generation. These limits fit within the last reported VPS resources, but CPU-only hosted latency must be measured on the actual VPS. First model loading takes longer. The application allows one inference per process, bounds output to 600 tokens, and times out after 75 seconds. Default deployment commands do not automatically start the model service; an already running model service continues across app releases. To disable model inference, stop only `ayllin-ollama`; dashboard/import functionality remains available.

Ollama can access the Ayllin outbound Docker network for model downloads. It does not join the public edge network. Do not publish port 11434. If the private `.env` already overrides the Ollama URL/model, review those values locally before using these defaults.

The hosted data volume must contain the account credentials and matching profile. Existing Mac connections do not automatically appear in cloud storage; use [the private transfer workflow](CLOUD_CUTOVER.md) if needed. No OAuth scopes are expanded by this milestone.

## Android

Android 0.6 uses the conversation API, shows current model readiness after connection, resumes a saved conversation, and offers **New conversation** and **Saved conversations**. Sign in using the cloud workspace password. History and preferences are shared with the web when both use the same backend. Only a conversation ID is saved on the phone; passwords and transcript content are not stored on disk. The phone renders the latest 20 messages. Manage explicit preferences and delete conversations from the web dashboard. Server speech remains a separate optional capability.

## Data and memory boundaries

- Context contains allowlisted profile fields, connection/freshness metadata, priorities, vacancy-filtered Gmail job evidence, available Outlook/Canvas records, notification state and the project status note. It excludes OAuth tokens, webhook URLs, credential files and resume filesystem paths.
- Retrieval ranks bounded snapshots using the current question and recent history. It is lexical retrieval, not vector search, a fresh inbox search, or access to unrestricted documents. The reference-record budget is 12,000 characters; recent history is bounded to 6,000 characters and at most eight turn pairs. Preference notes are capped at 20 notes of 300 characters each.
- The model returns an answer and source IDs. The server validates IDs against supplied records and attaches their titles/links. Source validation does not prove every generated claim; review original evidence for decisions. Missing/stale data must be described as such.
- Conversation and preference text is stored in the private SQLite/PostgreSQL database. There are at most 100 saved conversations, each with 200 completed turns. Deleting a conversation removes its messages from the active database; existing backups retain their historical contents according to backup retention. Deleting a preference removes that note from future context, but old conversation text may still mention it.
- Only completed user/assistant pairs are committed. A failed model request preserves the prior history. Expiring per-conversation leases prevent overlapping turns; deletion during generation cannot resurrect a conversation. No database transaction is held while Ollama generates.
- Imported text and preferences are supplied as untrusted reference data. The model has no executable tools and cannot change connected accounts. Private prompts and responses are not logged by the application adapter. Inference requests go only to the configured Ollama endpoint.

## API

All routes require owner authentication; mutations also enforce the existing origin policy.

- `GET /api/chat/status`: configured model readiness.
- `GET/POST /api/conversations`: list/create conversations.
- `GET/DELETE /api/conversations/{uuid}`: history/delete.
- `POST /api/conversations/{uuid}/messages` with `{ "content": "..." }`: one grounded turn, returning saved messages and sources.
- `GET/POST /api/memories` and `DELETE /api/memories/{uuid}`: explicit preference management.

The legacy `/api/voice/query` template endpoint remains compatible with old clients. New clients use conversation routes; WAV synthesis still uses `/api/voice/speech`.
