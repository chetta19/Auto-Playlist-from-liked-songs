# Feature: Playlist generation parity

**Status:** Proposed

## User story
As the owner of a Spotify account, I want a headless Python job to process my liked songs and maintain the same managed playlists as the .NET application, so I can run the generator on a schedule without a desktop session.

## Scope and behavior
- Use the current Spotify user's profile and liked tracks as the source of truth.
- Manage only playlists whose names begin with `Liked Songs - `; do not alter unrelated playlists.
- On a fresh run (no resumable progress), clear the contents of managed playlists before rebuilding them, matching the current .NET behavior. On a resumed run, continue from the saved liked-track offset without clearing managed playlists.
- For each liked track, maintain the configured combinations of:
  - release decade playlist (e.g. `Liked Songs - 1990s`),
  - user-named playlist (`Liked Songs - {display name}`),
  - release-year playlist (`Liked Songs - YYYY`) when enabled,
  - recently liked playlists (last 30 and 90 days),
  - genre playlists for the existing keyword set `Metal`, `Rock`, `Pop`, `Punk`, `Quebecois`, when enabled,
  - per-artist playlists when enabled and the artist meets its minimum liked-track threshold.
- Preserve the existing playlist naming and feature semantics. The configured appsettings currently enables year, genre, and artist playlists, with a minimum artist liked-track count of 25; the Python defaults should match those effective settings unless overridden by environment variables.
- Add tracks in batches no larger than 40, and use bounded retry/backoff for rate limits and transient Spotify errors. Make delay/retry values configurable under the environment-configuration spec.
- At successful completion, update descriptions and public visibility for managed playlists as the .NET version currently does; document this externally visible behavior clearly.

## Functional requirements
- **FR-001:** The job MUST only create, clear, and update playlists with the managed prefix.
- **FR-002:** The job MUST retrieve all liked tracks and any required playlist/artist pages using pagination.
- **FR-003:** The job MUST create the configured playlist categories using the established names and criteria above.
- **FR-004:** Playlist additions MUST be bounded to batches of at most 40 items and honor Spotify retry/rate-limit responses.
- **FR-005:** The job MUST report progress and a non-zero exit status for unrecoverable errors; logs MUST identify the operation without exposing secrets or tokens.
- **FR-006:** A successful run MUST remove transient resume/pending-write state while retaining the managed-playlist cache needed by subsequent runs.

## Unit-test expectations
- Playlist logic MUST be tested with a mocked Spotify client/API that returns deterministic fixture responses for user profile, liked-track pages, managed/unmanaged playlists, and playlist mutation requests.
- Tests MUST cover pagination, managed-playlist isolation, feature toggles, artist thresholds, bounded 40-item batches, rate-limit retry behavior, and fresh-run versus resumed-run handling.
- Tests MUST assert requests and resulting playlist operations; they MUST NOT call Spotify, Azure, or any external network service.

## Acceptance scenarios
1. **Existing managed playlists:** Given managed and unrelated playlists exist, when a fresh job runs, then only managed playlists are cleared and rebuilt; unrelated playlists are unchanged.
2. **Feature switches:** Given a playlist feature is disabled through configuration, when tracks are processed, then the corresponding playlist category is not created or updated.
3. **Artist threshold:** Given an artist has fewer liked tracks than the configured threshold, when artist playlists are generated, then no artist playlist is created for that artist.
4. **Rate limit:** Given Spotify responds with a retry delay, when an operation is retried, then the job waits and retries within the configured limit, and reports a clear failure if exhausted.
5. **Successful completion:** Given all Spotify operations succeed, when the job exits, then it exits successfully, finalizes managed playlist metadata, and removes transient progress and pending-addition files.

## Out of scope
- Changing the existing playlist naming, genre keyword matching, or public/private policy.
- Real-time synchronization or webhook processing.
- Parallel jobs against the same Spotify account/cache directory.
