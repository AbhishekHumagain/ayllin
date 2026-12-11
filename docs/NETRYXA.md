# Named Netryxa downloads

The web flow is explicit: **Ask Ayllin → Download Netryxa → project-name question → name → Download project ZIP**. A question never fetches the template or accesses private dashboard data. The project-name input receives focus; submitting it downloads the generated archive.

`VoiceService` returns an optional `action: "netryxa_project"`. The web client then renders the name form. `POST /api/projects/netryxa/download` accepts only `{ "project_name": "Inventory" }` with the existing authenticated session and same-origin policy, returning `application/zip` with `Content-Disposition: attachment; filename="Inventory.zip"`.

The domain validates names before template IO. `NetryxaService` depends on the `ProjectTemplate` port and renames source files entirely in memory. The infrastructure adapter downloads only the fixed `AbhishekHumagain/Netryxa` revision defined by `NETRYXA_REVISION`, caches the parsed template, and bounds compressed size, expanded size and entry count. It validates archive paths and rejects symlinks and duplicates. An allowlist excludes local secrets, build output and unrecognized source. It never extracts or executes the downloaded repository and accepts no user-selected URLs or revisions.

Renaming covers the ZIP root, solution/project filenames, project references, owned type names and namespaces, resource identifiers, Docker entrypoints, and lower-case service/realm/client identifiers. C# `static` and framework `UseStaticFiles` remain intact. Generator Python files are preserved so generated projects can still run their own generator checks. The upstream MIT license is retained.

An unavailable source returns a generic 503 without provider details. Invalid names return 400 before the provider is called. API schema validation rejects extra fields. No account connections, credentials, database records or private notes enter the archive.

Run `make check` and `make test`. Backend tests cover the question without IO, name validation, archive contents, credential/build-output exclusion, malformed paths, authentication, origin rejection, fixed-source caching and sanitized provider errors. Frontend tests verify name-first behavior, the submitted name and filename, invalid-name rejection and retries.

For an end-to-end source check, generate an archive using `NetryxaService(NetryxaTemplate()).download("Inventory")`, extract it in an isolated directory, then run `dotnet build Inventory.sln -c Release` with .NET 10. This downloads the public pinned source; never run it against personal workspace data. The existing deployment pipeline serves the API and web changes after the PR is reviewed and merged; opening a feature PR does not update the live bot.
