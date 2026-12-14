# Feature: Headless Spotify authentication and token refresh

**Status:** Proposed

## User story
As an operator of an Azure Container Apps Job, I want it to authenticate directly with Spotify using configured credentials and refresh token, so each scheduled run can call Spotify without opening a browser.

## Requirements
- **FR-001:** The job MUST obtain `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, and `SPOTIFY_REFRESH_TOKEN` from runtime environment variables. In Azure, these variables MUST reference Container Apps secrets backed by Azure Key Vault.
- **FR-002:** At startup, the job MUST exchange the configured refresh token directly with Spotify's token endpoint for an access token, then use that token for Spotify API requests.
- **FR-003:** The token exchange MUST use the client credentials and refresh-token grant expected by Spotify. No local HTTP callback server or interactive authorization flow may be required during a job execution.
- **FR-004:** The job MUST request/use the authorization scopes required for current behavior: reading the current profile and private playlists, reading the user's library, and modifying public and private playlists.
- **FR-005:** The job MUST NOT log access tokens, refresh tokens, client secrets, authorization headers, or full token responses. Error output must redact credential material.
- **FR-006:** Missing or invalid credentials, a rejected/expired/revoked refresh token, or insufficient authorization MUST stop the run with an actionable error explaining that an operator must update/re-authorize the refresh token in Key Vault and rerun the job.
- **FR-007:** The runtime MUST honor access-token expiry and refresh as needed during a long execution. It MUST not require a new browser grant just because an access token expires.
- **FR-008:** Refresh-token state is provisioned and rotated by the operator in Key Vault; the job MUST NOT write credentials or replacement refresh tokens into the mounted cache. If Spotify returns a replacement refresh token, the job must safely use it for the current process and clearly alert the operator that the Key Vault value may need rotation before the next run.
- **FR-009:** A separate local-only `auth-setup` command MUST support first-time user consent outside Azure using an Authorization Code flow and a state-validated loopback callback. Its default redirect URI MUST be `http://127.0.0.1:5000/callback` and must match the URI registered in Spotify. The helper MUST save only the refresh token to a local owner-only file, MUST NOT print/log the token or one-time authorization code, and MUST NOT be invoked by the scheduled job.

## Unit-test expectations
- Authentication tests MUST use a mocked token endpoint/API with fixture responses for valid refresh, rejected credentials, expired/revoked refresh token, access-token expiry, and an optional replacement refresh token.
- Local bootstrap tests MUST cover redirect validation, OAuth state checking, mocked authorization-code exchange, owner-only token-file permissions, and safe output.
- Tests MUST verify authorization headers/refresh behavior and secret redaction without using live Spotify credentials or network access.

## Acceptance scenarios
1. **Successful headless startup:** Given valid client credentials and a valid refresh token injected as environment variables, when the job starts, then it obtains an access token and begins API requests without opening a browser or listening for a callback.
2. **Access-token expiry:** Given the access token expires while processing, when another API request is needed, then authentication refreshes it without user interaction.
3. **Invalid refresh token:** Given Spotify rejects the refresh token, when the job starts, then it exits unsuccessfully with a redacted, actionable message and makes no playlist changes.
4. **Secret hygiene:** Given any authentication success or failure, when logs are inspected, then no secret, refresh token, access token, or authorization header is present.
5. **Rotated refresh token response:** Given Spotify returns a new refresh token, when the job uses it in the current run, then the new value is not written to disk/logs and the operator is told to update the Key Vault-backed secret.
6. **First-time local consent:** Given the operator runs `auth-setup` locally with client credentials and the registered loopback URI, when they approve Spotify consent, then the helper validates OAuth state, saves the refresh token to an owner-only local file, and never prints the token or authorization code.

## Assumptions
- The operator completes Spotify's initial user-consent flow outside the scheduled job and provisions the resulting refresh token as a Key Vault secret.
- Key Vault integration is provided by Azure Container Apps secret references and managed identity; the Python program itself does not need Azure credentials or a Key Vault SDK.
