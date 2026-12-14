# Tasks: Playlist generation parity

**Spec:** `spec.md`  
**Plan:** `plan.md`  
**Dependencies:** Features 002 (authenticated Spotify client), 003 (settings), 004 (persistent cache), and 006 (test/CI foundation).

## Phase 1: Contracts and fixtures

- [x] T001 Define narrow protocols/interfaces for the Spotify operations and cache operations consumed by playlist orchestration.
- [x] T002 [P] Create sanitized fixture responses for user profiles, liked-track pages, playlist pages, artist genres, and playlist mutation results.
- [x] T003 [P] Add fixture-backed mocked-client tests for managed/unmanaged playlists and playlist-name classification; ensure tests make no network calls.

## Phase 2: Playlist rules and orchestration

- [x] T004 Implement pure playlist-name/grouping rules for decade, user, optional year, recent-like windows, genre keywords, and artist playlists.
- [x] T005 Implement managed-playlist discovery and ensure only names with the `Liked Songs - ` prefix are managed.
- [x] T006 Implement fresh-run clearing and resumed-run behavior using the persisted progress/cache interfaces.
- [x] T007 Implement liked-track pagination and configured category assignment, including artist threshold handling.
- [x] T008 Implement bounded playlist writes in batches of at most 40 and persist pending additions before advancing progress.
- [x] T009 Implement bounded retry handling for rate limits/transient failures through the shared Spotify client; do not duplicate retry logic in the generator.
- [x] T010 Implement successful-run finalization of managed playlist descriptions/visibility and cleanup of transient progress/pending state.

## Phase 3: Required unit tests and validation

- [x] T011 Add mocked unit tests for all grouping rules, feature toggles, genre matching, recent-like boundaries, and artist thresholds.
- [x] T012 Add mocked API tests for pagination, managed-playlist isolation, 40-item batching, and rate-limit retry behavior.
- [x] T013 Add mocked restart/failure tests for fresh-run clearing, resume behavior, pending-addition recovery, and success-only cleanup.
- [x] T014 Add tests proving unrelated playlists are never cleared or mutated and no album-discovery behavior is invoked.
- [ ] T015 Run the complete unit suite and verify the required `Python unit tests` GitHub check passes before merge.

## Completion criteria
All functional requirements and acceptance scenarios in `spec.md` are covered by deterministic mocked unit tests, and the required CI check is green. No live Spotify credentials or network access are used by the unit suite.
