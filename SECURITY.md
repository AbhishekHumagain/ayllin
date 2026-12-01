# Security

Ayllin is a single-owner local assistant. Keep its HTTP port on loopback or behind an authenticated, trusted HTTPS deployment. Never publish `.data`, credential JSON, `.env`, SQLite files, resume snapshots, webhook URLs or model weights. Git ignore rules and a tracked-file CI check reduce accidental inclusion; they do not replace secret scanning and review.

The API requires a password-bound signed HttpOnly SameSite cookie or HTTP Basic credentials. Browser mutations enforce same-origin checks. Validation responses omit submitted values so secrets are not echoed. Login attempts are bounded per client in one API process; shared deployments need an external rate limiter and stronger identity controls. Protect local backups and the machine account.

Provider snapshots are bounded GET-only imports. Email/profile text is untrusted data and cannot trigger tools or commands. Rendering avoids HTML injection and executable URL schemes. Discord endpoints are restricted to HTTPS on discord.com. Voice text uses a local optional engine and is not sent to a speech cloud.

For suspected exposure, stop the affected service, revoke provider credentials/webhooks at their source, rotate the dashboard password locally, inspect retained backups and Git history, and only then reconnect. Password rotation invalidates all existing dashboard sessions. Report issues privately to the repository owner; do not include live tokens or personal mail in issues.

The optional Ryan voice model has noncommercial/share-alike restrictions; see `docs/LOCAL_VOICE.md`. It is not bundled in the repository or base container.
