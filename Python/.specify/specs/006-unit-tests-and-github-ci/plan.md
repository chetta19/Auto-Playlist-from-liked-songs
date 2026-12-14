# Implementation Plan: Required mocked unit tests and GitHub CI merge gate

**Spec:** `spec.md`  
**Status:** Proposed — planning only; no implementation is included in this change.

## Summary
Establish a deterministic test suite for the Python package and a GitHub Actions workflow that runs it on every pull request to `main`. Make the resulting stable check mandatory in repository branch protection so a failed, skipped, or pending test run cannot be merged. After tests pass on a trusted push to `main`, publish the image to the configured public Docker Hub repository with the `latest` tag.

## Technical context
- **Language/runtime:** Python 3.12 in a clean GitHub-hosted runner.
- **Test runner:** `pytest`; test dependencies declared in `pyproject.toml` and installed without production secrets.
- **Mocking:** inject HTTP transports (e.g. `httpx.MockTransport`) returning canned Spotify API/token responses; use `tmp_path` for cache tests and fake clocks for token expiry.
- **Workflow:** GitHub Actions YAML under repository-root `.github/workflows/`; test job runs for pull requests targeting `main`, and an image publish job runs on trusted pushes to `main` after tests pass.
- **Image registry:** public Docker Hub repository named through non-secret workflow variables; push credentials supplied through protected GitHub Actions secrets.
- **Image tag:** `latest` is the required mutable deployment tag; Azure Container Apps pulls `<namespace>/<repository>:latest`.
- **Merge policy:** required status check is a repository setting and must be applied independently of workflow code.

## Design
- Create focused unit test modules per feature: config, auth/client, playlist orchestration, cache/restart behavior, and CLI exit/logging.
- Store sanitized response fixtures under `Python/tests/fixtures/spotify/`; all credentials/tokens in tests are fake constants and must never match real values.
- Ensure API/client code accepts an injected transport and no test helper silently falls back to real network. Consider an explicit test fixture that blocks unexpected socket access.
- CI installs the package and dev dependencies from a clean checkout, runs the complete suite, and returns non-zero on test failure or zero collected tests. Do not mark the required test job as `continue-on-error` or conditionally skip it for pull requests.
- Use a stable job/check name, proposed `Python unit tests`. Do not rename after branch protection is configured without updating the required check.
- Separate pull-request test execution from image publication. Pull-request workflows receive no Docker Hub secrets and never publish; the trusted `main` publish job depends on the same passing unit-test job.
- Authenticate the publish job with a dedicated Docker Hub access token stored in GitHub Actions secrets. Keep the public Docker Hub namespace/repository in non-secret workflow variables. Push only the public image's `latest` tag as required by the feature spec.
- Configure Azure to pull `<namespace>/<repository>:latest`. Since this tag is mutable, document how Container Apps is prompted to pull the new image and how operators verify the updated job template/revision; do not imply an already running execution changes in place.
- Configure repository rules for `main` to require this check and block merge for failed, pending, cancelled, or skipped results. Confirm behavior with a test PR before declaring the gate active.
- Keep credentials, Key Vault, Azure login, and production resources out of the unit-test job. Separate any future cloud smoke tests from the mandatory unit check.

## Project structure additions
- `Python/pyproject.toml` — runtime and development/test dependencies plus pytest configuration.
- `Python/tests/unit/` — unit tests for each implemented feature.
- `Python/tests/fixtures/spotify/` — sanitized mocked HTTP responses.
- `.github/workflows/python-tests.yml` — pull-request test workflow at repository root.
- `.github/workflows/python-image.yml` (or a publish job in the same workflow) — dependent `main`-branch Docker Hub publisher.
- GitHub Actions secrets — `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` (or equivalent names) with publisher-only access; never exposed to PR test jobs.
- GitHub Actions variables — public Docker Hub namespace and repository name.
- Repository settings — required check/branch protection for `main`, configured by an authorized maintainer; Docker Hub target must be a public repository.

## Implementation sequence
1. Add package/test scaffolding and the smallest useful test proving test discovery works.
2. Add feature test suites alongside each implementation, with mocked response coverage and no external credentials.
3. Add CI workflow triggers for `pull_request` targeting `main`, plus optional push/manual triggers; install from the declared project metadata and run the complete unit suite.
4. Verify clean runner reproducibility, failure propagation, no-tests-collected failure, and secret-safe output.
5. Configure `Python unit tests` as a required status check in `main` branch protection/ruleset; do not claim the merge gate is active until this setting is verified.
6. Add a publisher job triggered only for trusted pushes to `main`, dependent on successful tests; authenticate to Docker Hub using protected GitHub Actions secrets and publish `<namespace>/<repository>:latest` to a public repository.
7. Verify PR runs neither receive Docker Hub publishing credentials nor push images, and a failed test prevents the publish job from running.
8. Open a test PR and verify a failing test blocks merge and a passing suite satisfies the required check. Verify a successful main-branch run publishes the public `latest` image.

## Constitution check
- Unit tests are mandatory for all implemented features and use deterministic mocks.
- CI's unit-test job has no Spotify/Azure dependency and no production credentials.
- The check is required by repository merge policy, not merely advisory.
- Publishing happens only on trusted `main` after tests pass; Docker Hub credentials are protected and unavailable to PR jobs.
- The published image is public and tagged `latest`; Azure consumes that tag and documents its mutability/refresh procedure.
- No implementation is part of the current plan-documentation change; CI, publisher, and settings are planned for the Python implementation work.

## Risks and open decisions
- Choose and pin the exact Python patch version, test dependency versions, and coverage policy when adding `pyproject.toml`; do not invent a coverage threshold that is not justified by the feature specs.
- GitHub branch rules can only be enforced after the status check exists and may require repository administrator access.
- Workflow path filters must not cause the required check to be skipped on relevant Python/spec changes; simplest v1 is to run on every PR to `main`.
- A public image can be pulled by anyone; ensure it contains no secrets or private configuration. The mutable `latest` tag can complicate rollback/auditing; document this tradeoff and consider adding immutable digest metadata later without changing the required `latest` deployment reference.
