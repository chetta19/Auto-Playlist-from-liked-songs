# Tasks: Required mocked unit tests and GitHub CI merge gate

**Spec:** `spec.md`  
**Plan:** `plan.md`  
**Dependencies:** Cross-cutting; foundation should be established before or alongside feature implementation. The image publisher also supports feature 005.

## Phase 1: Test foundation

- [ ] T001 Add Python package/test metadata and pin the supported Python 3.15 runtime and test dependencies.
- [ ] T002 Create the unit-test directory structure and a minimal test that proves test discovery succeeds.
- [ ] T003 [P] Add sanitized fake Spotify API/token fixtures and test helpers using an injectable `httpx` mock transport.
- [ ] T004 Add a guard/helper that fails tests attempting external network access.

## Phase 2: Feature behavior coverage

- [ ] T005 Add required configuration tests for defaults, overrides, invalid input, and secret-safe messages.
- [ ] T006 Add required auth/client tests for token exchange, refresh, expiry, API paging, retries, and redaction.
- [ ] T007 Add required playlist orchestration tests for grouping, managed-playlist isolation, batching, rate limits, and resume behavior.
- [ ] T008 Add required cache tests for atomic writes, corruption, recovery, and filesystem failures.
- [ ] T009 Add job-entrypoint/exit-code tests with mocked settings, Spotify responses, and cache failures.
- [ ] T010 Verify the complete unit suite uses no real credentials and calls no Spotify, Azure, or external network services.

## Phase 3: Required GitHub Actions test gate

- [ ] T011 Add a GitHub Actions workflow triggered for every pull request targeting `main` and, as planned, trusted pushes/manual dispatch.
- [ ] T012 Install the package/test dependencies in a clean Python 3.15 environment and run the complete unit suite; fail on test errors or zero collected tests.
- [ ] T013 Ensure the `Python unit tests` check is stable, visible, not `continue-on-error`, and not skipped by path filters on relevant PRs.
- [ ] T014 Configure `Python unit tests` as a required status check in the `main` branch ruleset/protection; verify failed, pending, cancelled, or skipped checks block merging.
- [ ] T015 Verify test output and reports do not expose secrets or tokens.

## Phase 4: Test-gated Docker Hub publication

- [ ] T016 Configure public Docker Hub namespace/repository using non-secret GitHub Actions variables and a scoped Docker Hub push token using protected Actions secrets.
- [ ] T017 Add a trusted `main`-branch image-publish job that depends on a successful unit-test job and pushes `<namespace>/<repository>:latest` to the public Docker Hub repository.
- [ ] T018 Ensure pull-request workflows never receive publishing credentials and cannot publish an image; do not mark publisher steps `continue-on-error`.
- [ ] T019 Verify a failed test prevents publishing, a successful main-branch run publishes `latest`, and publishing credentials do not appear in logs.
- [ ] T020 Open a verification PR and confirm a failing unit test blocks merge while a passing required check satisfies the test gate.

## Completion criteria
All feature specs have deterministic mocked unit-test coverage, the stable test check is required for merging to `main`, and only a passing trusted main-branch run can publish the public Docker Hub `latest` image.
