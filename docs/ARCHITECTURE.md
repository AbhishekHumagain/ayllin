# Ayllin architecture

## System boundaries

```mermaid
flowchart LR
  React[React dashboard] --> HTTP[FastAPI HTTP adapter]
  Android[Android companion] --> HTTP
  HTTP --> Services[Application services]
  Services --> Ports[Application-owned ports]
  Adapters[SQLite and local file adapters] -. implement .-> Ports
  Services --> Domain[Pure matching policies]
  Worker[Background worker] --> Providers[GET-only provider readers]
  Worker --> SQLite[(Private database)]
  Adapters --> SQLite
  Worker --> Discord[Discord count-only outbox]
```

The React frontend and Android companion share the authenticated `/api` contract. FastAPI serves the compiled React distribution from the same origin. Local API and worker processes share SQLite. Hosted deployments use a separate PostgreSQL service selected by `AYLLIN_DATABASE_URL`. Profile and credential files remain on a private shared app-data volume. Network-mounted SQLite storage is unsupported.

## Python dependency direction

`domain` contains deterministic vacancy filters, matching rules and expected errors. It imports no persistence, HTTP, filesystem or application code. Pure policy functions stay functions; classes express stateful collaborators rather than wrapping every function for appearance.

`application` contains `JobEmailService`, `DashboardService`, `VoiceService`, `AccountService` and `SpeechService`. Services receive narrow structural `Protocol` ports through constructors and run with in-memory fakes in tests. They contain no filesystem, SQL, FastAPI or network imports.

`infrastructure` implements those ports with database/local-file adapters, private OAuth credential storage, source snapshots and Piper. Source readers have bounded pagination, fixed origins, GET-only calls and timeouts. The worker owns source leases and atomic snapshot replacement; failed imports preserve the previous snapshot. The durable Discord outbox suppresses repeats and does not retry ambiguous sends automatically.

`presentation/http` defines request schemas, authentication dependencies, routing, response translation and the application factory. It contains no SQL or credential file access. `bootstrap.py` is the composition root that chooses concrete adapters. Authentication is an outer HTTP concern and uses the local credential adapter directly.

This follows single responsibility, constructor dependency inversion, small interfaces, composition, and replaceable adapters. Matching policies can be changed independently from controllers. Tests enforce inward imports and exercise services without IO. Framework and provider specifics remain outside core use cases.

The transactional worker and provider SDK adapters retain procedural entry points where they simplify process orchestration. They are not a distributed queue or a complete plugin framework. Typed dictionary projections preserve the existing Android API while the new service boundaries allow future typed domain models without changing storage or transport together.

## Frontend

React and TypeScript separate page components, reusable UI components, navigation, and the API client. API errors have explicit states; sign-in uses an HttpOnly cookie. Imported URLs accept only HTTP(S). Email text is rendered as text, never injected as HTML. There are no runtime CDN scripts or fonts. Vite produces the static distribution; TypeScript and Vitest run in CI.

## Android

The Kotlin app lives under `apps/android`, with package `com.ayllin.companion`. It retains push-to-talk, typed requests and optional locally generated male speech. Release networking requires HTTPS. Explicit debug loopback exceptions support USB reverse forwarding. Credentials remain memory-only and clear when leaving the app.

The Android UI still uses a single Activity and platform services; a full Android MVVM/Compose migration is a separate task. The current change establishes the monorepo and consistent product identity, and applies clean architecture to the Python application.

## Explicit limits

Single-owner sessions use a password-bound HMAC cookie; they are not OIDC, multi-user identity, device enrollment or per-session revocation. Login throttling is bounded and process-local. SQLite leases provide local coordination, not guaranteed exactly-once delivery. The legacy voice status endpoint uses deterministic templates. The current conversation API uses an Ollama adapter, a bounded connected-data projection, and persistent history/preferences through application-owned ports. Wake-word activation, continuous listening, background Android notification mirroring and autonomous account writes are unimplemented.

## Hosted deployment and CI/CD

The Hostinger Compose project isolates PostgreSQL on an internal network, limits app containers, and joins only the API to the existing reverse proxy network. Vercel proxies same-origin API requests to the HTTPS backend. A dedicated outbound self-hosted GitHub runner can invoke only the root-owned Ayllin deployment command through sudo; it does not join the Docker group. Image publication follows successful CI, and production deployment stays disabled until server bootstrap is verified. See `ops/hostinger/README.md`.


## Conversational assistant

`ConversationService` coordinates `ConversationStore`, `ConversationModel` and `ConversationContext` protocols. The HTTP adapter only validates/authenticates and calls use cases. SQLite/PostgreSQL migrations add conversations, message pairs and explicit owner preferences. Short database leases serialize turns without holding a transaction during inference. Completion commits a user/assistant pair atomically; errors release the lease and preserve prior history. Conversation deletion prevents late generation from restoring deleted data.

`ConnectedConversationContext` reads the existing dashboard, job and import projections through allowlisted fields. It does not read credentials or grant new account scopes. Query/history lexical ranking chooses bounded records; external text remains reference data. `OllamaModel` performs bounded, non-streaming local chat with a JSON-schema response and per-request source-ID enum. The use case validates those IDs again before saving source metadata. There are no model-executable tools in this milestone.

The web conversation page and Android `ConversationClient` share `/api/conversations`. Explicit preferences are owner-managed through `/api/memories`; no model output can persist a preference. Existing template and speech endpoints remain available to old clients. See [conversation operations](CONVERSATIONS.md) for limits and deployment.
