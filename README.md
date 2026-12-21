# Ayllin

A personal assistant workspace with a React dashboard, FastAPI backend and native Android companion in one repository. Account integrations import read-only snapshots; job emails are filtered, grouped and ranked against a private resume profile. The worker uses read-only mode by default; synthetic demo scheduling is opt-in. Gmail polls every three hours and new results can trigger count-only Discord alerts.

## Repository

```text
apps/
  api/src/ayllin/
    domain/          # Pure matching policies and application errors
    application/     # Use-case services and narrow dependency ports
    infrastructure/  # SQLite, OAuth, provider readers, notifications, local voice
    presentation/    # FastAPI routes, schemas and app factory
    bootstrap.py     # Dependency composition
  web/src/           # React + TypeScript pages, shared components, API client
  android/           # Native Kotlin companion, Gradle wrapper
scripts/             # Launch, SQLite backup, tracked-file safeguards
tests/              # Backend behavior, integration, privacy, architecture tests
```

## Run locally

Requires Python 3.12+, uv, and Node 22.12+ (Node 22 LTS recommended). Android additionally requires JDK 17, an Android SDK with platform 37.0 and build tools 36.0.0, and a connected device or emulator.

```sh
make setup
make start
```

Open **http://127.0.0.1:8000/**. Username: **ayllin**. Read the password locally from `.data/dashboard-password`; it is generated with owner-only permissions. Existing local passwords are retained during migration. Stop the supervisor with Ctrl+C to stop both API and worker.

For frontend development, run the backend and `npm run dev --prefix apps/web` in separate terminals. The Vite proxy keeps API calls on the same browser origin. Do not expose either development server publicly.

```sh
make check                 # Python lint/format and TypeScript
make test                  # Build React, backend tests, frontend tests
uv build                   # Python wheel and source distribution
make android               # Android debug APK and lint
```

Android SDK configuration belongs in ignored `apps/android/local.properties`, for example `sdk.dir=/absolute/path/to/Android/sdk`. See [Android setup](apps/android/README.md).

## Create a named Netryxa project

Open **Ask Ayllin** and select **Download Netryxa**, or ask “Create a Netryxa project”. Ayllin first asks for the project name. Enter a name such as `Inventory`, then select **Download project ZIP**. The browser receives `Inventory.zip` containing `Inventory.sln`, renamed projects, namespaces, Docker references, and Keycloak realm/client settings. Entering the name alone never starts a download.

Names use 2–50 letters/digits and start with an uppercase letter; reserved names and paths are rejected. Source generation stays inside the authenticated workspace and uses the existing same-origin API proxy. The server fetches a pinned Netryxa source revision on the first download and caches its reviewed template in memory; it needs outbound HTTPS access to `codeload.github.com`. No GitHub token or .NET SDK is required on the Ayllin server, and no template scripts are executed. If GitHub is unavailable before the cache is filled, the form retains the name and offers a retry.

The source revision lives in `infrastructure/netryxa.py`. Upgrade it through a reviewed PR after Netryxa CI passes. See [Netryxa integration](docs/NETRYXA.md) for the endpoint and verification procedure. This feature is in the web workspace; Android does not yet render its download form.

## Account connections

Use the dashboard’s Connections page for instructions and current import status. Authorize Gmail/Outlook from the server’s local terminal while the worker is running:

```sh
uv run --frozen python -m ayllin.connect gmail --client-file /absolute/path/to/google-client.json
uv run --frozen python -m ayllin.connect outlook --client-id YOUR_PUBLIC_CLIENT_ID
```

Google requires your own Desktop OAuth client with Gmail API enabled; testing apps must include your account as a test user. Outlook requires a public client and delegated `Mail.ReadBasic` and `Calendars.ReadBasic`. Canvas tokens are subject to school policy. LinkedIn access is limited to basic OpenID profile information; job alerts come from email, not a LinkedIn jobs API.

Gmail imports metadata from the latest 50 inbox messages. With a saved local job profile, only vacancy-related messages enter the job view. This bounded scan can miss messages in high-volume inboxes. Previously reviewed body snippets remain a separate local snapshot; the worker does not obtain new email bodies. Ranking is a heuristic, not proof of eligibility or an open vacancy.

## Ollama conversations and memory

Start Ollama locally with `ollama serve`, and install `qwen3:4b` with `ollama pull qwen3:4b` if it is not already present. Ayllin defaults to `http://127.0.0.1:11434`; use server environment variables `AYLLIN_OLLAMA_URL` and `AYLLIN_OLLAMA_MODEL` to override. Models are not downloaded automatically and there is no cloud inference fallback.

Open **Ask Ayllin** for natural conversation, saved history, source references, and explicit preferences shared across conversations and Android. The existing `/api/voice/query` remains a legacy deterministic endpoint; current web and Android clients use the conversation API. See [conversation setup and Hostinger deployment](docs/CONVERSATIONS.md).

## Architecture and deployment

Read [architecture](docs/ARCHITECTURE.md), [operations and migration](docs/OPERATIONS.md), [security](SECURITY.md), and [local voice](docs/LOCAL_VOICE.md).

The Docker image builds React and serves it from FastAPI. Local Compose runs separate API and worker processes with shared SQLite storage. The [Hostinger stack](ops/hostinger/README.md) adds a private PostgreSQL container, existing Nginx integration, Vercel frontend proxying and CI/CD. `docker compose up --build` starts an **empty** container data volume: local credentials are not copied into the image. The image includes the speech engine; optional voice weights remain in the private data volume.

This is a hardened **single-owner, single-host** foundation. Public deployment still requires TLS, tested backups and restore, deployment-specific access controls, monitoring, and device validation. Android’s custom “Hey Ayllin” wake word is not implemented. Local voice model licensing restricts commercial use; review the voice documentation before redistribution.

Credentials, imported mail, resume profiles, database files, models and generated builds are excluded from Git. Commit history records actual work with accurate timestamps.
