# Implementation Plan: Headless Spotify authentication and token refresh

**Spec:** `spec.md`  
**Status:** Implementation work is tracked in this PR.

## Summary
Implement a headless job OAuth refresh/API client plus a separate local-only Authorization Code helper for first-time user consent. The scheduled job loads credentials from environment-backed configuration and refreshes its access token directly; the local helper exchanges a browser-approved code and writes the refresh token to a protected local file. Both HTTP paths are exercised through mocked responses.

## Technical context
- **Language/runtime:** Python 3.15; shared `httpx` client from the `src/auto_playlist` package.
- **OAuth:** HTTPS request to Spotify's token endpoint using the refresh-token grant and configured client credentials.
- **API:** direct HTTPS calls to Spotify Web API; bearer token managed in memory only.
- **Tests:** `pytest` plus `httpx.MockTransport`; fixed fake tokens, deterministic expiry clock, no real credentials/network.

## Design
- Keep the refresh grant, access-token expiry, authenticated API transport, pagination, retries, and safe errors in `spotify.py`; keep the first-time consent flow in `auth_setup.py` so the scheduled job never starts a local listener.
- Inject HTTP transport and clock into the job client; use a state-validated loopback callback for the separate local helper. Tests use mocked transports and fake clocks.
- Store client ID, client secret, and refresh token only in process memory after loading job settings. The local helper writes the refresh token only to the selected owner-only local file. Never serialize token responses into `CACHE_DIR`.
- Honor response expiry and any replacement refresh-token field. Use a replacement in memory for the current job and emit a redacted operator warning; do not update cache or Key Vault.
- Map OAuth/API failures into safe exceptions with actionable remediation (reauthorize and update Key Vault for revoked refresh tokens; retry bounded transient failures). Never include one-time codes or credentials in errors/logs.

## Project structure additions
- `Python/src/auto_playlist/spotify.py` — token exchange/expiry, authenticated API methods, pagination, and retry policy.
- `Python/src/auto_playlist/auth_setup.py` — local one-time Authorization Code flow and protected refresh-token file output.
- `Python/tests/unit/test_spotify.py` and `test_auth_setup.py` — refresh, expiry, API, callback-state, code-exchange, permissions, and redaction tests.
- `Python/tests/fixtures/spotify/` — sanitized token, profile, track-page, playlist, artist, and rate-limit fixtures containing fake values only.

## Implementation sequence
1. Define typed auth/API exceptions and a transport-injection boundary.
2. Implement the job's refresh-token grant, expiry calculation, and refresh-on-demand.
3. Implement the API request wrapper with bearer-header injection, pagination, 429 `Retry-After` handling, bounded transient retries, and safe error parsing.
4. Implement the separate local authorization-code helper with exact loopback redirect, random state validation, mocked code exchange, and owner-only refresh-token output.
5. Write mock-transport tests for valid/invalid grants, expiry, replacement refresh token, local callback-state handling, code exchange, HTTP errors, rate limits, pagination, and redaction.
6. Verify logs/exceptions cannot reveal fake secret values; add negative assertions for all credential fields and one-time codes.
7. Integrate the job client with playlist orchestration only after standalone unit tests pass.

## Constitution check
- The scheduled runtime is headless and never opens a browser or callback server; the separate local setup helper is the only interactive flow.
- Credentials remain external and are never logged or cached by the job; the local helper writes only the refresh token to an owner-only file.
- Every outbound HTTP exchange is transport-injectable and unit-tested with canned responses.
- No live Spotify calls or secrets in CI; the mandatory test status check gates merge.

## Risks and open decisions
- Confirm the exact scopes required by the supported Spotify endpoints during implementation and document the one-time consent process.
- A replacement refresh token cannot be persisted automatically because Key Vault is the source of truth; the operator warning and rotation instructions must be actionable.
- Retry only idempotent or safely repeatable operations automatically. Playlist mutation retries after ambiguous network failures require the cache/reconciliation policy from feature 004/001.
