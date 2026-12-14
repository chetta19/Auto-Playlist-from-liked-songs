# Tasks: Environment-based job configuration

**Spec:** `spec.md`  
**Plan:** `plan.md`  
**Dependencies:** Feature 006 (test/CI foundation); prerequisite for features 001, 002, 004, and 005.

## Phase 1: Settings contract

- [ ] T001 Define the immutable settings model and the single environment-loading entry point.
- [ ] T002 Document exact accepted boolean spellings, integer bounds, required/optional values, and defaults from `spec.md`.
- [ ] T003 [P] Add environment-isolated unit tests for defaults and valid overrides using fake credential strings.

## Phase 2: Parsing and startup validation

- [ ] T004 Implement required non-blank checks for client ID, client secret, and refresh token without echoing values.
- [ ] T005 Implement strict boolean parsing and integer/path validation for all optional settings.
- [ ] T006 Implement the documented default values in one location, including `CACHE_DIR=/data`, playlist toggles, pacing, retry count, and artist threshold.
- [ ] T007 Add a startup preflight so invalid settings fail before cache files are created or Spotify mutations are attempted.

## Phase 3: Required unit tests and docs

- [ ] T008 Add tests for missing credentials, malformed booleans/integers, numeric boundaries, cache path handling, and secret-safe errors.
- [ ] T009 Add an integration-level unit test with mocked dependencies proving invalid config causes no filesystem mutation or Spotify request.
- [ ] T010 Update the environment-variable table in `Python/README.md` to match the model and settings tests.
- [ ] T011 Run the complete unit suite and verify the required `Python unit tests` GitHub check passes before merge.

## Completion criteria
All documented settings are read and validated before side effects; defaults and errors match `spec.md`; configuration tests pass without Spotify/Azure access or real credentials.
