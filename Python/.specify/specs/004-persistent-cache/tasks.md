# Tasks: Persistent mounted cache and resume

**Spec:** `spec.md`  
**Plan:** `plan.md`  
**Dependencies:** Feature 003 (validated cache path); integrated with feature 001; tests run through feature 006.

## Phase 1: Cache contract and test setup

- [x] T001 Define cache filenames, schema/version metadata, and ownership of playlist cache, progress offset, and pending additions with feature 001.
- [x] T002 Define a cache interface so playlist orchestration can be tested without depending on concrete filesystem details.
- [x] T003 [P] Add temporary-directory unit tests for missing state, serialization, valid reload, path confinement, and writeability checks.

## Phase 2: Durable cache implementation

- [x] T004 Implement creation and writeability validation for `CACHE_DIR` before any Spotify mutation.
- [x] T005 Implement loading/saving playlist cache, progress, and pending additions beneath `CACHE_DIR` only.
- [x] T006 Implement atomic replacement for cache/checkpoint files using a same-directory temporary file and replace operation.
- [x] T007 Implement safe handling for malformed, incompatible, or partial cache state; do not silently treat corrupted state as a fresh run.
- [x] T008 Implement the checkpoint ordering that persists pending additions before advancing processed-track progress.
- [x] T009 Implement success-only cleanup of transient progress/pending state while retaining the playlist cache.
- [x] T010 Ensure no credentials, access tokens, refresh tokens, or token responses are ever serialized.

## Phase 3: Recovery and failure tests

- [x] T011 Add fault-injection tests for read-only/unavailable storage, failed write/replace, malformed JSON, and interrupted writes.
- [x] T012 Add mocked-Spotify restart tests for resume offsets, pending additions, and failed/successful cleanup paths.
- [x] T013 Add tests asserting cache files remain within the configured directory and token-like values are not persisted.
- [x] T014 Run the complete unit suite and verify the required `Python unit tests` GitHub check passes before merge.

## Completion criteria
The cache is persistent under one configurable directory, recovers safely after interruption, fails before Spotify mutations when unavailable, and passes isolated filesystem plus mocked API tests.
