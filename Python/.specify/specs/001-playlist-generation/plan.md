# Implementation Plan: Playlist generation parity

**Spec:** `spec.md`  
**Status:** Proposed — planning only; no implementation is included in this change.

## Summary
Implement the playlist orchestration layer as a finite Python job using an injected Spotify API client, validated settings, and persistent-cache interface. Preserve the specified playlist names, managed-prefix boundary, grouping rules, batch size, rate-limit handling, resume behavior, and final metadata behavior. Do not implement album discovery.

## Technical context
- **Language/runtime:** Python 3.15, `src`-layout package, invoked as `python -m auto_playlist`.
- **API:** direct Spotify Web API HTTP calls through `httpx`; the client and transport are injectable so tests use canned HTTP responses.
- **State:** cache and progress abstractions from feature 004; all state under `CACHE_DIR`.
- **Tests:** `pytest` unit tests with deterministic mocked API responses via `httpx.MockTransport`; no network access or live credentials.
- **Dependencies:** shared package dependencies are defined in `pyproject.toml`; do not add a second HTTP stack.

## Design
- Keep orchestration in `playlist_generator.py`; use focused helpers for track classification, playlist lookup/creation, pagination, batch submission, and final metadata.
- Represent Spotify JSON responses as small typed data models or validated dictionaries at the API boundary. Keep grouping logic independent of HTTP and filesystem concerns.
- Use `spotify_client.py` for pagination, retry/backoff, and endpoint details; use `cache.py` for playlist index, offset, and pending additions.
- Resolve the current user once per run. Only match/manage playlists with the exact configured prefix `Liked Songs - `; never clear or mutate other playlists.
- Keep additions bounded at 40 items per request. Persist work before advancing the progress checkpoint. Recover pending writes before processing new tracks.
- On a fresh run, clear managed playlists as specified. On resume, do not clear them. Finalize descriptions/visibility only after all track and artist work succeeds; remove transient state only after successful completion.
- Avoid parallel requests or multiple concurrent job processes for the same cache/account in the first release.

## Project structure additions
- `Python/src/auto_playlist/playlist_generator.py` — top-level orchestration and run lifecycle.
- `Python/src/auto_playlist/grouping.py` — decade/year/recent/genre/artist playlist-name rules.
- `Python/src/auto_playlist/spotify_client.py` — API interface consumed by orchestration (implemented by feature 002's authenticated client).
- `Python/src/auto_playlist/cache.py` — cache interface consumed by orchestration (implemented by feature 004).
- `Python/tests/unit/test_playlist_generator.py` — orchestration, failure, and resume tests.
- `Python/tests/fixtures/spotify/` — sanitized fixture payloads for profiles, tracks, playlists, artists, and API errors.

## Implementation sequence
1. Freeze playlist naming/classification rules against the .NET behavior and the accepted spec.
2. Implement grouping functions as pure functions and test their edge cases.
3. Implement the generator against small API/cache protocols, not concrete HTTP or filesystem classes.
4. Add deterministic tests for managed/unmanaged playlist isolation, paging, flags, artist thresholds, 40-item batching, retries, fresh-run clearing, and resumed execution.
5. Exercise interrupted-write and API failure paths; confirm failed runs leave resumable state and do not report success.
6. Run the complete Python test suite and required CI check from feature 006 before merging implementation.

## Constitution check
- Headless finite run: satisfied by process-oriented orchestration with no browser/server.
- Secret handling: orchestration receives an authenticated client and never reads or logs credentials.
- Recoverability: all progress/pending additions go through the persistent cache abstraction.
- Mocked unit tests: required and must use deterministic client/API responses.
- CI merge gate: implementation cannot merge until required Python unit-test check passes.

## Risks and open decisions
- Spotify response schemas, endpoint availability, and any account-specific API restrictions must be verified while implementing the client; fixtures should model only documented response shapes.
- Clearing managed playlists on a fresh run is destructive. The README must retain a prominent warning and the first production run should be manually reviewed.
- A crash after Spotify accepts a write but before the local acknowledgement can make exact-once insertion impossible without reconciling the remote playlist. Tests and implementation must define the safest recovery behavior and avoid claiming strict exactly-once semantics.
