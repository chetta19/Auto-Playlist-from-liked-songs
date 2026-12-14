# Implementation Plan: Persistent mounted cache and resume

**Spec:** `spec.md`  
**Status:** Proposed — planning only; no implementation is included in this change.

## Summary
Implement a small filesystem-backed cache under one validated `CACHE_DIR` with atomic JSON/checkpoint writes, safe restart behavior, and no token storage. Keep the storage boundary independent of Spotify so tests can cover recovery and failures in temporary directories.

## Technical context
- **Language/runtime:** Python 3.15; `pathlib`, `json`, and same-filesystem temporary files plus `os.replace` for atomic replacement.
- **Storage:** Azure Files mounted at `/data` in deployment; local filesystem adapter for development and tests.
- **Concurrency:** one execution per account/cache path; no distributed lock in v1.
- **Tests:** `pytest` with `tmp_path`, fault-injection filesystem adapters where helpful, and mocked Spotify behavior for resume tests.

## Design
- Add `cache.py` with explicit methods for loading/saving playlist index, progress offset, and pending additions. Define data format/version metadata so incompatible or corrupt files are not silently treated as empty.
- Resolve all cache paths under `CACHE_DIR`; reject path traversal and ensure parent directory exists. Probe writeability before any playlist mutations.
- For durable writes, serialize to a uniquely named temporary file in the same directory, flush/close, then atomically replace the target. Clean up temporary files after failures where possible.
- Preserve mutation safety ordering: persist queued additions before progress advancement; acknowledge/remove pending state only after the API operation succeeds. Document the ambiguous-response/duplicate risk for remote mutation calls.
- On malformed state, fail with an actionable error (or quarantine the malformed file only if doing so cannot cause destructive fresh-run behavior). Never interpret corruption as a clean first run.
- Do not cache credentials, access tokens, refresh tokens, or raw token responses.

## Project structure additions
- `Python/src/auto_playlist/cache.py` — cache protocol, filesystem implementation, serialization/versioning.
- `Python/tests/unit/test_cache.py` — atomic writes, corrupt state, cache version, writeability, cleanup, and path confinement.
- `Python/tests/unit/test_resume.py` — restart orchestration using fake API responses and temporary cache directories.

## Implementation sequence
1. Define cache filenames, schema/version, and state-transition ownership with feature 001.
2. Implement startup directory creation/writeability probe and serialization.
3. Implement atomic save and load methods; make malformed-state behavior fail safe.
4. Add unit tests using temporary paths and simulated write/replace failures.
5. Add restart tests around the precise checkpoint/pending-write ordering using a deterministic mocked Spotify API.
6. Verify successful completion removes only transient state and preserves playlist cache; verify failure leaves recovery state.

## Constitution check
- All persistent state remains under one configurable mounted path.
- Authentication material is excluded from persistence.
- State updates are restart-safe and failures precede Spotify mutation when cache is unavailable.
- Unit tests are isolated, use temporary storage and mocked API answers; CI merge gate is required.

## Risks and open decisions
- Azure Files mount semantics and durability characteristics must be verified in a manual Container Apps run; atomic rename assumptions need validation on the chosen mount.
- A remote Spotify write may succeed while the acknowledgement is lost. The implementation must not claim exactly-once behavior and should make retries/reconciliation safe where practical.
- The current playlist cache may be stale; define whether it is trusted or refreshed before destructive clearing in the implementation plan.
