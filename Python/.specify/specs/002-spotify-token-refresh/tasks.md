# Tasks: Headless Spotify authentication and token refresh

**Spec:** `spec.md`  
**Plan:** `plan.md`  
**Dependencies:** Feature 003 (validated credential settings), feature 006 (test/CI foundation); consumed by feature 001.

## Phase 1: Auth/client boundaries

- [ ] T001 Define injectable HTTP transport and clock interfaces for Spotify token and API requests.
- [ ] T002 Add fake-only fixture payloads for token success, token rejection, expired/revoked refresh token, rate limiting, and transient API failure.
- [ ] T003 [P] Add unit tests for OAuth request parameters, token parsing, expiry calculations, and redacted errors using a mocked transport.

## Phase 2: Token refresh and API client

- [ ] T004 Implement refresh-token exchange using `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, and `SPOTIFY_REFRESH_TOKEN` from validated settings.
- [ ] T005 Implement in-memory access-token expiry tracking and refresh-on-demand for long-running executions.
- [ ] T006 Implement the authenticated Spotify API client with bearer header injection, pagination support, and bounded rate-limit/transient retries.
- [ ] T007 Implement safe error mapping for invalid credentials, rejected refresh tokens, insufficient scopes, and exhausted retries.
- [ ] T008 Handle a returned replacement refresh token in memory only, without writing it to cache/logs, and emit a safe operator warning.
- [ ] T009 Confirm the implementation uses no browser, callback server, or interactive flow during a job run.

## Phase 3: Security and behavior tests

- [ ] T010 Add mocked tests for valid/invalid token refresh, access-token expiry, optional replacement refresh token, and authorization headers.
- [ ] T011 Add mocked API tests for pagination, `Retry-After`, bounded retry exhaustion, and transient failures.
- [ ] T012 Add log/exception redaction tests covering client ID, client secret, access token, refresh token, authorization header, and token payload.
- [ ] T013 Verify the unit-test suite runs without external network, real credentials, Spotify, or Azure access.
- [ ] T014 Run the complete unit suite and verify the required `Python unit tests` GitHub check passes before merge.

## Completion criteria
The job can obtain and renew access tokens headlessly, all sensitive values remain in memory only and are redacted, and mocked auth/API tests pass in the required CI check.
