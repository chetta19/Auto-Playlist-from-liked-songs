# Implementation Plan: Azure Container Apps Job deployment

**Spec:** `spec.md`  
**Status:** Proposed — planning only; no implementation is included in this change.

## Summary
Package the finite Python CLI into a minimal container and provide an operator runbook for Azure Container Apps Jobs. GitHub Actions will publish the tested image to a public Docker Hub repository tagged `latest`; Azure Container Apps will pull that public image. Configure Spotify credentials through Key Vault-backed Container Apps secrets and durable cache through a writable Azure Files mount. Keep cloud deployment optional to local unit tests.

## Technical context
- **Runtime/image:** Python 3.15 slim base image; non-root runtime user; process exits with a meaningful status.
- **Image distribution:** public Docker Hub repository; GitHub Actions pushes `<namespace>/<repository>:latest` after the required tests pass on `main`.
- **Azure:** Container Apps Job in an existing environment, managed identity for Key Vault secret resolution, Azure Files for cache; job pulls the public Docker Hub `latest` image.
- **Configuration:** environment variables from feature 003; secrets via `secretRef`, cache at `/data`.
- **Validation:** local container smoke test and manual Azure execution checklist; unit tests remain cloud-free and are covered by feature 006.

## Design
- Add a root-level `Python/Dockerfile` using deterministic dependency installation from `pyproject.toml`/lock file, a non-root user, and `python -m auto_playlist` as the entry point.
- Add `.dockerignore` to exclude VCS data, local environments, test caches, credentials, and development artifacts.
- Add a GitHub Actions publish job that runs only on trusted `main` pushes, depends on the successful unit-test job, and pushes the built image to the configured public Docker Hub repository with tag `latest`. Keep the Docker Hub namespace/repository in non-secret workflow variables and push credentials in protected Actions secrets. Never provide push credentials to pull-request jobs or image builds.
- Document one-time Spotify consent/token provisioning, Key Vault secret references, least-privilege managed identity, Docker Hub image publication, job configuration, Azure Files volume registration/mount, environment overrides, manual run, cron schedule, logs, and troubleshooting.
- Configure Container Apps to pull `<namespace>/<repository>:latest` from the public repository. Explain that the tag is mutable and describe the job-template/revision update or refresh step required after a new publication; do not present `latest` as an immutable release identifier.
- Treat deployment examples as placeholders. Do not embed Spotify or Docker Hub secret values in shell examples, workflow logs, build args, or image layers.
- Set job parallelism/concurrency to prevent two executions using the same account/cache directory. Explain that v1 has no distributed lock.
- Validate image startup and exit status locally using fake environment values and mocked API tests; Azure smoke test is a separate manual release step.

## Project structure additions
- `Python/Dockerfile` and `Python/.dockerignore` — container image definition and exclusions.
- `Python/pyproject.toml` (and a reproducible lock strategy) — package and runtime dependencies.
- `.github/workflows/python-tests.yml` — required test check; `.github/workflows/python-image.yml` (or a dependent publish job in the same workflow) — build/push `latest` to public Docker Hub after tests pass on `main`.
- `Python/README.md` — maintained step-by-step operator runbook and environment variable reference, including the Docker Hub image reference and refresh procedure.
- Optional deployment templates should be added only after selecting Bicep/ARM/Terraform and must not duplicate secrets.

## Implementation sequence
1. Finalize the runtime entry point and dependency metadata from features 001–004.
2. Build and run the image locally using non-secret placeholders; confirm the process exits rather than remaining as a service.
3. Add the test-gated GitHub Actions publication path: PRs run tests only; a trusted `main` push publishes `latest` to public Docker Hub only after tests pass. Configure GitHub Actions Docker Hub credentials as protected secrets.
4. Complete the README deployment steps and verify Azure Container Apps can pull the public `<namespace>/<repository>:latest` image. Document how to refresh/update the job after each new publication.
5. Configure Key Vault references using managed identity and map environment variables; verify authorization without printing values.
6. Register and mount Azure Files at `/data`; verify persistence across separate job executions.
7. Perform one controlled manual run and review playlists/logs before scheduling; document operational recovery and secret rotation.
8. Keep unit tests in the required PR CI job; do not require live Azure/Spotify access to pass CI. Require the Python unit-test status check in `main` branch protection before merge.

## Constitution check
- Headless finite process and no interactive OAuth.
- Key Vault-backed secret delivery, with no secret in image/config files.
- Mounted durable cache at the configured path.
- Unit tests run using mocks in GitHub Actions; deployment validation is separate.
- Required Python test check must pass before merge; branch protection must enforce it.

## Risks and open decisions
- Azure Files protocol, storage account settings, environment storage registration, and exact secret-reference syntax depend on the selected Container Apps environment and CLI/API version; verify before publishing executable commands.
- The repo's branch-protection configuration is outside source control in this plan and must be applied by a repository administrator.
- The current credentials-looking values in the .NET appsettings are not suitable deployment inputs; rotate if real and use new Key Vault secrets.
