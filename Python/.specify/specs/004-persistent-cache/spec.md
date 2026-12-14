# Feature: Persistent mounted cache and resume

**Status:** Proposed

## User story
As an operator running scheduled or retried Container Apps Jobs, I want progress and playlist caches stored in one mounted directory, so an interrupted run can resume and Azure storage can retain state across container instances.

## Requirements
- **FR-001:** All application cache and checkpoint files MUST be contained beneath `CACHE_DIR` (default `/data`): managed playlist cache, liked-track progress offset, and pending playlist additions. No credential or token file may be created.
- **FR-002:** The job MUST create `CACHE_DIR` if absent and verify write access before Spotify mutations.
- **FR-003:** The job MUST persist progress after processing each liked track and persist pending additions before acknowledging the corresponding progress, so interruption does not silently skip tracks.
- **FR-004:** Writes to JSON caches and progress markers MUST avoid leaving partially written state after process termination (for example, write a temporary file and atomically replace it).
- **FR-005:** On restart, valid progress and pending-addition state MUST be loaded and used to resume without clearing managed playlists. Malformed or incompatible cache state MUST fail safely or be quarantined with an actionable log; it MUST NOT be interpreted as a successful empty cache.
- **FR-006:** At successful completion, transient progress and pending-addition state MUST be removed; the managed playlist cache MUST remain available for subsequent runs.
- **FR-007:** When a cache file is missing, the application MUST be able to rebuild the managed-playlist cache by querying Spotify.
- **FR-008:** The first release MUST document that only one job execution may use a given cache directory/account at a time. Concurrent execution and distributed locking are out of scope.
- **FR-009:** Operators MUST mount persistent Azure Files storage at the same path as `CACHE_DIR` (default `/data`) and grant the container write access. Ephemeral container filesystem storage alone does not meet the persistence requirement.

## Unit-test expectations
- Cache tests MUST use temporary directories and deterministic mocked filesystem failures where needed; they MUST verify serialization, atomic replacement, checkpoint recovery, pending-write recovery, malformed-state handling, and cleanup.
- Resume and cache tests that exercise Spotify behavior MUST use mocked API responses and MUST NOT require external network access or real credentials.

## Acceptance scenarios
1. **Restart recovery:** Given processing stops after a checkpoint, when the next execution uses the same mounted storage, then it resumes at the saved offset and considers pending additions without restarting from the beginning.
2. **Fresh execution:** Given no cache/progress files exist, when the first run starts, then it discovers managed playlists and initializes fresh progress.
3. **Cache write failure:** Given the mounted storage is read-only or unavailable, when startup validation occurs, then the job exits before clearing or modifying Spotify playlists.
4. **Successful cleanup:** Given all work completes, when the job exits successfully, then temporary progress/pending-addition files are removed and the playlist cache remains.
5. **Concurrent invocation:** Given another run is already using the same cache location, operators are warned by documentation not to start a second run; no distributed-locking guarantee is claimed.
