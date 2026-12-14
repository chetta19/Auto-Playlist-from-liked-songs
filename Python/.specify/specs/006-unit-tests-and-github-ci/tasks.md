# Tasks: Required mocked unit tests and GitHub CI merge gate

**Spec:** `spec.md`  
**Plan:** `plan.md`  
**Dependencies:** Cross-cutting; foundation should be established before or alongside feature implementation. The image publisher also supports feature 005.

## Phase 1: Test foundation

- [x] T001 Add Python package/test metadata and pin the supported Python 3.15 runtime and test dependencies.
- [x] T002 Create the unit-test directory structure and a minimal test that proves test discovery succeeds.
- [x] T003 [P] Add sanitized fake Spotify API/token fixtures and test helpers using an injectable `httpx` mock transport.
- [x] T004 Add a guard/helper that fails tests attempting external network access.

## Phase 2: Feature behavior coverage

- [x] T005 Add required configuration tests for defaults, overrides, invalid input, and secret-safe messages.
- [x] T006 Add required auth/client tests for token exchange, refresh, expiry, API paging, retries, and redaction.
- [x] T007 Add required playlist orchestration tests for grouping, managed-playlist isolation, batching, rate limits, and resume behavior.
- [x] T008 Add required cache tests for atomic writes, corruption, recovery, and filesystem failures.
- [x] T009 Add job-entrypoint/exit-code tests with mocked settings, Spotify responses, and cache failures.
- [x] T010 Verify the complete unit suite uses no real credentials and calls no Spotify, Azure, or external network services.

## Phase 3: Required GitHub Actions test gate

- [x] T011 Add a GitHub Actions workflow triggered for every pull request targeting `main` and, as planned, trusted pushes/manual dispatch.
- [ ] T012 Verify the package/test dependencies install and the complete unit suite passes in a clean Python 3.15 GitHub Actions runner; fail on test errors or zero collected tests.
- [x] T013 Ensure the `Python unit tests` check is stable, visible, not `continue-on-error`, and not skipped by path filters on relevant PRs.
- [ ] T014 Configure `Python unit tests` as a required status check in the `main` branch ruleset/protection; verify failed, pending, cancelled, or skipped checks block merging.
- [x] T015 Verify test output and reports do not expose secrets or tokens.

## Phase 4: Test-gated Docker Hub publication

- [ ] T016 Configure public Docker Hub namespace/repository using non-secret GitHub Actions variables and a scoped Docker Hub push token using protected Actions secrets.
- [x] T017 Add a trusted `main`-branch image-publish job that depends on a successful unit-test job and pushes `<namespace>/<repository>:latest` to the public Docker Hub repository.
- [x] T018 Ensure pull-request workflows never receive publishing credentials and cannot publish an image; do not mark publisher steps `continue-on-error`.
- [ ] T019 Verify a failed test prevents publishing, a successful main-branch run publishes `latest`, and publishing credentials do not appear in logs.
- [ ] T020 Open a verification PR and confirm a failing unit test blocks merge while a passing required check satisfies the test gate.

## Completion criteria
All feature specs have deterministic mocked unit-test coverage, the stable test check is required for merging to `main`, and only a passing trusted main-branch run can publish the public Docker Hub `latest` image.
