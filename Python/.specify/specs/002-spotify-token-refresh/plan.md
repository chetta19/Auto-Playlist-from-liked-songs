# Implementation Plan: Headless Spotify authentication and token refresh

**Spec:** `spec.md`  
**Status:** Proposed — planning only; no implementation is included in this change.

## Summary
Implement Spotify OAuth refresh and authenticated API transport without browser interaction. Load credentials from environment-backed configuration, exchange the refresh token directly with Spotify, and provide a reusable client that refreshes access tokens safely and can be exercised entirely through mocked HTTP responses.

## Technical context
- **Language/runtime:** Python 3.15; shared `httpx` client from the `src/auto_playlist` package.
- **OAuth:** HTTPS request to Spotify's token endpoint using the refresh-token grant and configured client credentials.
- **API:** direct HTTPS calls to Spotify Web API; bearer token managed in memory only.
- **Tests:** `pytest` plus `httpx.MockTransport`; fixed fake tokens, deterministic expiry clock, no real credentials/network.

## Design
- Add `spotify_auth.py` responsible for token acquisition, expiry tracking, refresh, and redacted authentication errors.
- Add `spotify_client.py` as a narrow API client that delegates token retrieval to an authenticator and provides pagination and request retry behavior needed by feature 001.
- Inject HTTP transport and clock into auth/client constructors. Production defaults use standard HTTPS transport and UTC clock; tests supply fixtures and a fake clock.
- Store client ID, client secret, and refresh token only in process memory after loading settings. Never serialize token responses, include secrets in exceptions, or write auth data to `CACHE_DIR`.
- Honor response expiry and any replacement refresh-token field. Use a replacement in memory for the current run and emit a redacted operator warning; do not update cache or Key Vault.
- Map OAuth/API failures into a small set of safe exceptions with actionable remediation (re-authorize and update Key Vault for revoked refresh tokens; retry bounded transient failures).

## Project structure additions
- `Python/src/auto_playlist/spotify_auth.py` — token exchange and expiry lifecycle.
- `Python/src/auto_playlist/spotify_client.py` — authenticated HTTP API methods, pagination, and retry policy.
- `Python/tests/unit/test_spotify_auth.py` — refresh grant, failure, expiry, redaction, rotation tests.
- `Python/tests/unit/test_spotify_client.py` — request construction, pagination, API error and retry tests.
- `Python/tests/fixtures/spotify/` — token/API response fixtures containing fake values only.

## Implementation sequence
1. Define typed auth/API exceptions and a transport-injection boundary.
2. Implement token refresh request parsing, expiry calculation, and refresh-on-demand.
3. Implement the API request wrapper with bearer-header injection, pagination, 429 `Retry-After` handling, bounded transient retries, and safe error parsing.
4. Write mock-transport tests for valid/invalid grants, expiry, replacement refresh token, HTTP errors, rate limits, pagination, and redaction.
5. Verify logs/exceptions cannot reveal fake secret values; add negative assertions for all credential fields.
6. Integrate the client with playlist orchestration only after standalone unit tests pass.

## Constitution check
- No interactive auth flow or callback server.
- Credentials remain external and are never logged or cached.
- Every outbound HTTP exchange is transport-injectable and unit-tested with canned responses.
- No live Spotify calls or secrets in CI; the mandatory test status check gates merge.

## Risks and open decisions
- Confirm the exact scopes required by the supported Spotify endpoints during implementation and document the one-time consent process.
- A replacement refresh token cannot be persisted automatically because Key Vault is the source of truth; the operator warning and rotation instructions must be actionable.
- Retry only idempotent or safely repeatable operations automatically. Playlist mutation retries after ambiguous network failures require the cache/reconciliation policy from feature 004/001.
