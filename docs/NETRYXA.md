# Named Netryxa downloads

The web flow is explicit: **Ask Ayllin → Download Netryxa → project-name question → name → Download project ZIP**. A question never fetches the template or accesses private dashboard data. The project-name input receives focus; submitting it downloads the generated archive.

`VoiceService` returns an optional `action: "netryxa_project"`. The web client then renders the name form. `POST /api/projects/netryxa/download` accepts only `{ "project_name": "Inventory" }` with the existing authenticated session and same-origin policy, returning `application/zip` with `Content-Disposition: attachment; filename="Inventory.zip"`.

The domain validates names before template IO. `NetryxaService` depends on the `ProjectTemplate` port and renames source files entirely in memory. The infrastructure adapter downloads only the fixed `AbhishekHumagain/Netryxa` revision defined by `NETRYXA_REVISION`, caches the parsed template, and bounds compressed size, expanded size and entry count. It validates archive paths and rejects symlinks and duplicates. An allowlist excludes local secrets, build output and unrecognized source. It never extracts or executes the downloaded repository and accepts no user-selected URLs or revisions.

Renaming covers the ZIP root, solution/project filenames, project references, owned type names and namespaces, resource identifiers, Docker entrypoints, and lower-case service/realm/client identifiers. C# `static` and framework `UseStaticFiles` remain intact. Generator Python files are preserved so generated projects can still run their own generator checks. The upstream MIT license is retained.

An unavailable source returns a generic 503 without provider details. Invalid names return 400 before the provider is called. API schema validation rejects extra fields. No account connections, credentials, database records or private notes enter the archive.

Run `make check` and `make test`. Backend tests cover the question without IO, name validation, archive contents, credential/build-output exclusion, malformed paths, authentication, origin rejection, fixed-source caching and sanitized provider errors. Frontend tests verify name-first behavior, the submitted name and filename, invalid-name rejection and retries.

Run `uv run --frozen python scripts/check_netryxa_download.py` with .NET 10 for an end-to-end check. The `netryxa-download` CI job runs this on every PR and push. It fetches the real pinned source through the same service used by downloads, generates `Inventory.zip`, builds the renamed solution in a temporary directory, and verifies Swagger and OpenAPI return 200 in Development, 404 in Production, and 200 with explicit Production opt-in. It does not need PostgreSQL, Redis or Keycloak. Template code runs only in this isolated validation, never inside the live download endpoint.

The pin includes Netryxa's Swagger startup fix: parent `.env` discovery happens before host creation, explicit environment variables take precedence, and Rider launch profiles set Development. After extraction, copy `.env.example` to `.env` in the solution directory and run the API's `http` launch profile. Swagger is at `http://localhost:5200/swagger/index.html`.

When updating `NETRYXA_REVISION`, use a full SHA from a successful Netryxa CI run and require the download check to pass. Deploy the updated Ayllin backend after merging: the pinned source and in-memory cache live in that backend, so updating Netryxa alone does not change Ayllin downloads. Existing ZIP files are unaffected and must be downloaded again or patched locally. Opening a feature PR does not update the live bot.

Generated downloads apply a .NET 10 Microsoft/System package patch floor of `10.0.16` to the pinned central package configuration, addressing [CVE-2026-133289](https://github.com/dotnet/announcements/issues/550). Newer patch pins are retained, and unrelated packages are unchanged. The generated-project CI restore still treats high/critical NuGet audit findings as errors.
