# Operations and migration

## Local migration from Lumi

1. Stop the old API and worker before migrating. Keep the entire private `.data` directory on your machine.
2. Use Python from the project environment, which includes a current SQLite runtime:

   ```sh
   uv sync --frozen
   uv run --frozen python scripts/database.py .data/lumi.db .data/ayllin.db
   ```

   The backup API verifies both databases and refuses an existing destination. The original database remains intact. Do not copy a live SQLite database file directly, as uncheckpointed WAL data may be omitted.
3. Credentials keep their existing provider filenames in `.data/credentials`. Resume profile and email snapshot files keep their existing names. The password file is retained.
4. Run `make setup` and `make start`. Sign in again with username `ayllin` and your existing password; the new cookie intentionally invalidates old Lumi sessions.
5. Rebuild Android from `apps/android`. Its new application ID installs alongside the old Lumi app; settings do not migrate automatically. Configure your Ayllin server and enter the existing password locally. The old app’s fixed username is incompatible with the renamed server.

`AYLLIN_DATA_DIR` and `AYLLIN_PASSWORD` replace the old environment names. Transitional fallbacks for `LUMI_DATA_DIR` and `LUMI_PASSWORD` are retained, but new configurations should use Ayllin names. Startup refuses silently creating a blank database if an old Lumi database is detected without its migrated replacement.

The workspace directory may still be named `Lumi` on existing machines; it does not determine the package name, app identity or GitHub repository. To rename the checkout itself, stop processes and open the renamed folder in your editor. Recreate `.venv` and rebuild generated artifacts after moving it.

## Backup and restore

Stop the API and worker. Use `uv run --frozen python scripts/database.py .data/ayllin.db /secure/backup/ayllin.db`. Also back up private profile/snapshot JSON and credential files separately to encrypted, access-controlled storage. A database-only backup does not restore OAuth credentials or resume documents.

Restore to a **new** destination using the same command with source/destination reversed, verify integrity and record counts, then select that directory via `AYLLIN_DATA_DIR`. Preserve prior data until the restored service is verified. Never commit these backups.

## Container operations

`docker compose config --quiet` validates configuration. The image builds React and installs the locked backend; API and worker run as UID 10001 with read-only root filesystems. The shared data volume is private runtime state. Configure accounts within the container environment or securely provision the volume; host credentials are not automatically imported. Host resume paths need intentional read-only mounts or reconfiguration.

The default port is loopback-only. A remote deployment needs a trusted TLS proxy and explicit forwarded-header configuration before cookies can be treated as secure. Keep origin validation intact. Do not enable broad forwarded-IP trust or bind development servers publicly. Use one API process and one worker on local storage. The base container does not include optional voice dependencies or weights.

## Health and alerts

The default `AYLLIN_MODE=read_only` runs provider imports, outbox delivery and heartbeat only. `AYLLIN_MODE=demo` additionally enables the legacy synthetic scheduler for development/testing. Existing demo task history is preserved but never projected as current priorities in read-only mode.

`/healthz` checks storage; it does not assert provider access. The dashboard reports worker heartbeat and per-provider state/freshness separately. A failed Gmail import preserves previously ranked emails; reauthorize when required. A successful old snapshot is not proof that imports still work.

Gmail checks every 10,800 seconds; other connected providers every 300 seconds. Manual sync requests advance the next attempt without bypassing reauthorization. Discord alerts contain counts, not mail bodies or resume text. A first-import baseline stays quiet. Inspect Discord manually for an `unknown` delivery before considering a retry.

## Validation and release status

Local validation includes 52 Python behavior/privacy/architecture tests, Ruff, TypeScript, 3 Vitest tests, React build, Python distribution build, and Android debug build/lint. The Docker image builds and passes an isolated non-root smoke test with a read-only filesystem and no network. CI runs the same checks on push. Release signing, physical-phone regression testing, live Canvas/Outlook access, full container lifecycle/restore tests and a public deployment review remain required for their respective releases. Debug APKs are not production release builds.

## Hostinger production stack

For a separate PostgreSQL container, existing-proxy integration, Vercel routing and CI/CD through an outbound self-hosted runner, follow [Hostinger deployment](../ops/hostinger/README.md). Set `AYLLIN_DATABASE_URL` for PostgreSQL; omitting it retains local SQLite. A configured PostgreSQL outage never falls back to an empty SQLite database.
