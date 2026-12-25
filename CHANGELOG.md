# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.2.0] - 2026-12-25

### Security

- The HTTP transport, when bound to `127.0.0.1` or `localhost`, refuses a foreign `Host` or `Origin` on every supported Python and fastmcp version, so a web page can no longer reach the tools by DNS rebinding. Before, fastmcp older than 4.2.9 (Python 3.10 gets 4.1.8) had no such check. A server bound to `0.0.0.0` now also checks requests that arrive through loopback, for example from a proxy on the same machine; that is new on every fastmcp version. Behind a proxy or tunnel, set `FASTMCP_HTTP_ALLOWED_HOSTS` (see the README). `FASTMCP_HTTP_HOST_ORIGIN_PROTECTION=false` is now ignored.

### Changed

- The source distribution now holds only the code, tests, scripts, `docs/ENDPOINTS.md`, README, license and changelog (plus the packaging files the build adds). Internal planning documents and repository settings are no longer in it.
- Tests now fail if the `Retry-After` cap is removed or `adaptive_request` stops accepting a stringified `params`.
- A release tag now runs the CI checks before publishing, and publishes only a commit that is on `master`.
- The wheel now includes the `LICENSE` file and the `py.typed` marker, so type checkers read the package's type hints.

### Fixed

- An object value inside `params` is now sent as JSON text. Before, it was sent as Python text with single quotes, also when it arrived as a correct JSON string.
- An unknown `LOG_LEVEL` is now a configuration error instead of a traceback, and an empty value means `INFO`.
- `adaptive_request` rejects a path that contains `?` and says to use `params`. Before, the query was dropped and the call returned unfiltered data.
- `adaptive_request` rejects `params` that is not a JSON object, such as a query string, a list or malformed JSON. Before, it was dropped and the call returned unfiltered data.
- The tool generator no longer crashes on OpenAPI 3.1 type lists such as `["string", "null"]`. The server instructions and the `adaptive_request` description now say that this server is read-only, not the Adaptive API.
- An empty or blank ID argument is now an error. Before, it requested the list path instead.
- An ID argument of `enrollments` is now an error. Before, `get_phishing_campaign` and `get_training_campaign` requested the enrollments list instead.
- A network failure now names its type, so a timeout reads `Network error: ReadTimeout`. Before, the reason was often blank, in the error and in the retry warning.
- The README and the missing-key error no longer suggest that an installed package reads a `.env` from the working directory. Set environment variables, or use `.env` from a source checkout.

## [0.1.3] - 2026-12-24

### Security

- `adaptive_request` rejects a path that does not start with `/` or that contains `.` or `..` segments, also when they are encoded more than once or followed by `;`. Such a path could send the API token to another host.
- ID arguments are percent-encoded, so an ID stays one path segment.
- A control character in `ADAPTIVE_API_KEY` is now a startup error. Before, the request error quoted the key.

## [0.1.2] - 2026-11-05

### Changed
- Moved to **fastmcp 4** (mcp SDK 2.3). Tool input schemas now carry `additionalProperties: false`, so calls with unexpected arguments are rejected.

### CI
- Workflows run with a read-only token by default; jobs that publish get only the grants they need.
- ruff pinned at 0.17.3 with a `ruff format --check` step; the codebase is formatted.
- The release workflow refuses to publish unless the tag matches the `pyproject.toml` version.
- Dependabot runs weekly with grouped minor/patch updates.

## [0.1.1] - 2026-06-09
### Fixed
- Coerce JSON-string list/object arguments back into real Python values before
  sending. Some MCP clients serialize complex tool arguments — the
  `adaptive_request` `params` object and the `list_audit_logs` `actions` list — as
  a JSON *string*, which the transport rejected ("Input should be a valid
  list/dictionary"). Complex params now also accept a `str` and are coerced via a
  new `coerce_json` helper. Scalar params (ids, cursors, dates) are unaffected.

## [0.1.0] - 2026-06-09
### Added
- Initial release of the Adaptive Security Awareness Training MCP server.
- 15 read-only tools across 5 domains — Audit Logs, Groups, Phishing, Training, and Users —
  generated from the Adaptive OpenAPI specification (v2).
- Generic `adaptive_request` GET escape-hatch tool for endpoints without a dedicated tool.
- Async REST client with Bearer authentication, retry/backoff with full jitter, and a
  capped `Retry-After` honoring policy.
- OpenAPI-driven, deterministic tool generator (`scripts/generate_from_openapi.py`) that
  emits one module per tag plus the `docs/ENDPOINTS.md` catalog; generation is GET-only and
  byte-stable.
- Cursor pagination passthrough (`page_after` / `page_size`) and filter parameters on the
  enrollment and audit-log tools.
- stdio and HTTP transports.
- CI (ruff + pytest on Python 3.10 / 3.11 / 3.12) and PyPI trusted-publishing release
  workflow.
