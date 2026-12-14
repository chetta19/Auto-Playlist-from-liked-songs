# Feature: Azure Container Apps Job deployment

**Status:** Proposed

## User story
As an operator, I want to build and configure the Python application as an Azure Container Apps Job, so it can run on demand or on a schedule, use durable cache storage, and retrieve Spotify secrets from Key Vault.

## Requirements
- **FR-001:** The eventual Python application MUST be a finite, non-interactive process suitable for an Azure Container Apps Job: one execution processes the configured work, reports progress to stdout/stderr, and exits with status 0 on success and non-zero on failure.
- **FR-002:** Operator documentation MUST give an end-to-end, step-by-step deployment path covering GitHub Actions publication of the container image to a public Docker Hub repository with the `latest` tag, Container Apps environment/job creation, and manual and scheduled execution.
- **FR-003:** Deployment documentation MUST describe creating a user-assigned or system-assigned managed identity and granting it permission to read the required Key Vault secrets. The identity MUST be configured as the Key Vault identity for Container Apps secret resolution.
- **FR-004:** `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, and `SPOTIFY_REFRESH_TOKEN` MUST be defined as Container Apps secrets that reference Key Vault secret URIs using managed identity. Job environment variables MUST use `secretRef`; no credential values may appear in deployment commands, source files, or image layers.
- **FR-005:** Documentation MUST explain how to create an Azure Files storage account/share, register the storage in the Container Apps environment, mount it into the job at `/data`, and set `CACHE_DIR=/data`. It MUST explain that persistent storage is required for recovery between executions.
- **FR-006:** The job MUST be configurable with environment variables specified in the environment-configuration feature. Updating playlist flags, thresholds, delays, or retry limits MUST NOT require rebuilding the image.
- **FR-007:** Documentation MUST describe Spotify developer-app setup, required redirect URI and scopes for initial user consent, secure extraction/provisioning of the refresh token to Key Vault, and how to rotate it if revoked or replaced. Initial user consent must not be attempted inside the scheduled job.
- **FR-008:** Documentation MUST include an operational checklist for verifying a manual run, inspecting redacted logs, handling failed executions, updating Key Vault secrets, and avoiding overlapping executions against the same cache directory/account.
- **FR-009:** All deployment steps and identifiers MUST be marked as examples/placeholders where tenant, subscription, resource group, region, Docker Hub namespace/repository, and secret names vary. A production deployment must not assume a specific tenant or embed credentials.
- **FR-010:** GitHub Actions MUST build and publish the image to the configured public Docker Hub repository as `<namespace>/<repository>:latest` only from the trusted `main` branch after the required Python unit-test check succeeds. Pull-request runs MUST NOT publish images.
- **FR-011:** Docker Hub publishing credentials MUST be supplied to the publishing job through protected GitHub Actions secrets and MUST never be exposed to fork/untrusted pull-request workflows, logged, or baked into the image.
- **FR-012:** The Azure Container Apps Job MUST reference the public Docker Hub image using the `latest` tag. Deployment documentation MUST explain how to trigger/verify an update so new executions use the newly published image, and MUST warn that `latest` is mutable and is not an immutable release identifier.

## Unit-test expectations
- The job entry point and exit-code behavior MUST have unit tests using mocked configuration, Spotify API responses, token endpoint responses, and storage/cache failures.
- These tests MUST not provision Azure resources, read real Key Vault secrets, contact Azure/Spotify, or require credentials. Azure deployment itself is covered by a separate operator validation checklist, not by unit tests.

## Acceptance scenarios
1. **Manual test:** Given the image, managed identity, Key Vault references, and mounted share are configured, when the operator starts a manual job execution, then the job can read secrets, write cache files to the share, call Spotify, and return a meaningful exit status.
2. **Scheduled operation:** Given a valid cron expression and job configuration, when a scheduled execution starts, then it runs without an interactive login and uses the same persistent cache share.
3. **Secret rotation:** Given a Spotify secret is rotated in Key Vault, when Container Apps resolves the updated reference/revision and the job runs again, then the new secret is used without rebuilding the image.
4. **Persistence verification:** Given the first run writes cache state, when a subsequent execution starts, then it can read that state from the mounted Azure Files share.
5. **Misconfigured identity or mount:** Given Key Vault access or storage mounting is invalid, when the job starts, then the failure is visible in Azure/job logs and the documentation provides troubleshooting guidance.
6. **Image publication:** Given a commit reaches `main` and all required tests pass, when the publish workflow runs, then it pushes the image to the configured public Docker Hub repository tagged `latest`; a test failure or pull-request event does not publish an image.
7. **Azure image source:** Given the Container Apps Job is configured, when the operator inspects its template, then it references `<namespace>/<repository>:latest` from Docker Hub and has a documented refresh/update procedure for subsequent executions.
