# Feature: Required mocked unit tests and GitHub CI merge gate

**Status:** Proposed

## User story
As a reviewer, I want the Python unit-test suite to run automatically in GitHub Actions and be a required successful check, so changes cannot be merged unless the mocked behavioral tests pass.

## Requirements
- **FR-001:** Every implemented Python feature MUST have automated unit tests for its required behavior and failure/boundary conditions. Coverage expectations in the feature specs are mandatory.
- **FR-002:** Unit tests that exercise Spotify behavior MUST use deterministic mocked API/token-endpoint responses. Tests MUST NOT make live Spotify requests or require real Spotify client credentials or refresh tokens.
- **FR-003:** The test suite MUST be runnable non-interactively in GitHub Actions on every pull request targeting `main`; it SHOULD also run on pushes to the active integration branch and on manual workflow dispatch.
- **FR-004:** The CI workflow MUST install the Python project and test dependencies in a clean environment, run the complete unit-test suite, and return a failing workflow status if any required test fails, errors, or is unintentionally omitted.
- **FR-005:** The Python unit-test job MUST be exposed as a stable, clearly named required status check (proposed name: `Python unit tests`).
- **FR-006:** Repository merge policy/branch protection for `main` MUST require the Python unit-test status check to pass before merging. A pending, skipped, cancelled, or failed required check MUST block merge. Administrators should not bypass this requirement for normal changes.
- **FR-007:** The CI unit-test job MUST NOT access production credentials, Key Vault, Azure resources, or external Spotify/Azure services. All network interactions under test MUST be mocked or blocked.
- **FR-008:** CI output and test reports MUST not print secrets, tokens, authorization headers, or sensitive response payloads.
- **FR-009:** Test failures MUST be visible in GitHub Actions logs and linked to the PR check, with sufficient failure context to identify the failing test.
- **FR-010:** A separate Azure deployment/manual validation checklist MAY be used for cloud integration. It MUST NOT replace or weaken the required mocked unit-test gate.
- **FR-011:** After the required unit tests pass on a trusted push to `main`, GitHub Actions MUST build and publish the container image to a configured public Docker Hub repository with the mutable `latest` tag. Pull-request workflows MUST run tests but MUST NOT publish images.
- **FR-012:** The image-publishing job MUST depend on successful completion of the unit-test job and MUST use protected GitHub Actions secrets for Docker Hub authentication (for example, `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`). Those secrets MUST NOT be exposed to pull-request jobs or printed in logs.
- **FR-013:** The public Docker Hub namespace and repository MUST be configurable as non-secret workflow variables; the published image MUST be pullable by Azure Container Apps from the public repository without placing Docker Hub push credentials in the container or Python runtime.
- **FR-014:** The workflow MUST publish/overwrite the `latest` tag only after tests succeed. Documentation MUST state that `latest` is mutable and define how the Container Apps Job is updated/refreshed to use the new image after publication.

## Acceptance scenarios
1. **Pull request triggers tests:** Given a pull request targets `main`, when the CI workflow runs, then the Python unit-test suite executes using mocked Spotify/API responses and publishes a check on the PR.
2. **Failure blocks merge:** Given any required unit test fails, errors, or the required status is pending, when merge is attempted, then GitHub merge policy blocks the PR.
3. **Passing suite permits merge:** Given every required unit test passes and all other repository checks pass, when the PR is otherwise mergeable, then the unit-test check is successful and no longer prevents merge.
4. **No live credentials/services:** Given the suite runs in GitHub Actions, when tests execute, then they use fake values and mock responses without contacting Spotify, Key Vault, or Azure.
5. **No accidental skip:** Given the test command or test discovery fails or collects no required tests, when CI runs, then the job fails rather than reporting a misleading green result.
6. **Secret-safe reporting:** Given a mocked authentication test fails, when its logs and reports are inspected, then credentials and token values are absent.
7. **Publish only tested main:** Given a commit is pushed to `main`, when the tests pass, then a dependent publish job pushes the container image tagged `latest` to the configured public Docker Hub repository; if tests fail, the image is not published.
8. **No publishing on pull requests:** Given a pull request runs the unit-test workflow, when its checks execute, then Docker Hub publishing credentials are unavailable and no image is pushed.

## Out of scope
- Running a live Spotify/Azure integration test on every pull request.
- Defining the implementation's specific Python test framework or mocking library; those choices belong in the implementation plan, while the requirements above are binding.
- Changing repository branch-protection settings in this specification-only PR. The merge-gate requirement must be applied to repository settings as part of implementation/release readiness.
