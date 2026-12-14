# Python version: specification and Azure Container Apps runbook (draft)

> **Status: specification only.** This folder currently contains feature specifications and this planned operator guide. It does not yet contain a Python script, dependencies, a Dockerfile, a GitHub Actions workflow, or deployable Azure resources. This PR intentionally does not implement application code. The runbook below describes the intended first-release workflow; commands and exact Azure resource properties will be validated when implementation begins.

## What the planned Python job does

The Python program will be a headless, finite-running port of the existing .NET Auto Playlist from Liked Songs application. On each run it will:

1. Read required Spotify credentials and optional behavior settings from environment variables.
2. Exchange a pre-provisioned Spotify refresh token directly with Spotify for an access token. It will not open a browser or host a callback listener.
3. Load its managed-playlist cache and progress state from `CACHE_DIR` (default `/data`), which should be an Azure Files mount in Azure.
4. Page through liked tracks and maintain playlists named with the `Liked Songs - ` prefix. Existing options include decade, user, year, recent likes, genre, and artist playlists.
5. Batch playlist writes, apply bounded API retries/pacing, persist progress for restart recovery, and log operational progress without logging secrets.
6. Finalize managed playlist descriptions/visibility as the .NET version does, remove transient checkpoint state on success, and exit with a status suitable for Container Apps Job success/failure reporting.

The job only manages playlists with the `Liked Songs - ` prefix. Current effective defaults for the in-scope features are year, genre, and artist playlists enabled, with a minimum of `25` liked tracks per artist. These settings will be overridable using environment variables below. A fresh run without a saved checkpoint clears managed playlists before rebuilding them; operators should review this behavior before the first production run.

## Planned environment variables

| Variable | Required | Default | Description |
|---|---:|---|---|
| `SPOTIFY_CLIENT_ID` | Yes | — | Spotify developer application client ID. |
| `SPOTIFY_CLIENT_SECRET` | Yes | — | Spotify developer application client secret; inject as a secret. |
| `SPOTIFY_REFRESH_TOKEN` | Yes | — | User-authorized refresh token; inject as a secret. |
| `CACHE_DIR` | No | `/data` | Directory for cache, progress, and pending additions. Mount persistent writable storage here in Azure. |
| `PLAYLIST_BY_YEAR` | No | `true` | Create per-year playlists. |
| `PLAYLIST_BY_GENRE` | No | `true` | Create selected genre playlists. |
| `PLAYLIST_BY_ARTIST` | No | `true` | Create artist playlists. |
| `PLAYLIST_ARTIST_MIN_LIKES` | No | `25` | Minimum liked tracks required for an artist playlist. |
| `SPOTIFY_REQUEST_DELAY_MS` | No | `2500` | Pacing delay between Spotify operations. |
| `SPOTIFY_RETRY_MAX_ATTEMPTS` | No | `10` | Maximum bounded retry attempts. |

The eventual implementation will validate values on startup. Store only the three Spotify credentials as secrets; playlist options and pacing values are ordinary environment variables. Exact boolean formats and supported limits will be documented with the implementation.

## Unit tests and required GitHub CI gate (planned)

The Python implementation MUST include unit tests for each feature, including success, error, and boundary cases. Spotify API and token-endpoint behavior MUST be exercised with deterministic mocked responses; unit tests must not call Spotify or Azure, require real credentials, or depend on external network access. Cache tests should use temporary directories and simulate storage errors where relevant.

A GitHub Actions workflow MUST run the complete Python unit-test suite for every pull request targeting `main`. Its stable status check (proposed name: `Python unit tests`) MUST be configured as required by the repository's merge policy. A failed, pending, cancelled, skipped, or missing required check must block merging. The unit-test job must not access production secrets or cloud resources. Azure deployment checks are separate and do not replace this test gate.

After tests pass on a trusted push to `main`, GitHub Actions MUST build and publish the container image to the configured **public Docker Hub repository** with the `latest` tag. Pull requests run tests but do not publish images. Docker Hub push credentials must be stored as protected GitHub Actions secrets and must not be exposed to pull-request jobs. The Azure Container Apps Job will pull the public `<dockerhub-namespace>/<image-repository>:latest` image; `latest` is mutable, so the deployment runbook must explain how to refresh the job after a new image is published.

These are specification requirements only: this documentation-only change does not add the test suite, workflow, Docker image, or repository branch-protection settings. Those must be delivered and enabled with the Python implementation before it is eligible to merge.

## Azure Container Apps Job setup (planned)

This is a step-by-step deployment outline, not an executable deployment script. Replace every placeholder (for example `<resource-group>`) with your values. Azure CLI syntax and storage/Key Vault settings will be checked against the target Container Apps API when this guide is implemented.

### 1. Prerequisites

- An Azure subscription with permission to create Azure Container Apps environments/jobs, Azure Files storage, managed identities, and Key Vault access assignments.
- Azure CLI with the Container Apps extension/features required by the current Azure CLI release.
- A Spotify developer application, a public Docker Hub repository, and the Python image source (to be added in a later implementation PR).
- GitHub repository access to configure protected Docker Hub publishing secrets and the required test status check.
- A dedicated resource group, Azure region, and Container Apps environment. Choose a supported region and networking setup for your organization.

### 2. Prepare Spotify user authorization and Key Vault

1. Configure the Spotify developer app and the exact redirect URI required by the implementation's one-time authorization helper/instructions. The scheduled job itself will not perform browser authorization.
2. Complete Spotify user consent outside Azure and obtain a refresh token with the scopes required to read the user's profile, private playlists and library, and modify public/private playlists.
3. Create Azure Key Vault secrets for the Spotify client ID, client secret, and refresh token. Do not put values in shell history, source control, image build arguments, or ordinary job environment variables.
4. Create/assign a managed identity for the Container Apps Job and grant the identity the least-privilege Key Vault permission needed to read those three secrets (typically the Key Vault Secrets User role when using Azure RBAC).
5. Configure Container Apps to use that identity when resolving Key Vault-backed secrets. Define three Container Apps secrets using Key Vault secret references, and map them into the job's `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, and `SPOTIFY_REFRESH_TOKEN` environment variables through secret references.
6. When Spotify invalidates or rotates the refresh token, obtain a replacement through the user-consent flow, update the Key Vault secret, and ensure the next job revision/execution resolves the current secret. The job will not write tokens back to Key Vault.

### 3. Create persistent Azure Files storage

1. Create a storage account and Azure Files share sized for the app's playlist cache and recovery files.
2. Register that share as persistent storage for the Container Apps environment using the supported storage configuration for your environment.
3. Add a volume to the job template and mount the share at `/data` with read/write access.
4. Set `CACHE_DIR=/data` in the job environment. Verify that the job identity/runtime can write to the mount before allowing a production run.
5. Use the same share and cache path for subsequent executions. Do not run overlapping executions against the same account/cache directory; the initial design does not include a distributed lock.

### 4. Publish the application image to Docker Hub

After implementation supplies the Dockerfile and GitHub Actions workflow, configure the Docker Hub namespace and public repository as non-secret workflow variables. Store a Docker Hub username and scoped push token as protected GitHub Actions secrets. The workflow must run unit tests first and publish only after tests pass on a trusted push to `main`; it must not publish from pull-request workflows. The published image reference will be `<dockerhub-namespace>/<image-repository>:latest`.

Do not pass Spotify credentials as build arguments or bake them into the image. Do not give Docker Hub push credentials to the test job or expose them to pull-request code. Because `latest` is mutable, follow the documented Container Apps update/refresh procedure after a new image is published and verify the job template/revision points at the expected image before execution.

### 5. Create and configure the Container Apps Job

1. Create a Container Apps Job in the chosen Container Apps environment and configure it to pull the public Docker Hub image `<dockerhub-namespace>/<image-repository>:latest`. The job needs no Docker Hub push credentials for a public image.
2. Configure the job as a finite execution with bounded timeout/retry settings appropriate to the size of the liked-songs library.
3. Attach the Key Vault-backed secret references and map them to the required Spotify environment variables.
4. Add the cache volume and mount it at `/data`; set `CACHE_DIR=/data`.
5. Set the ordinary playlist configuration variables as needed. The defaults are listed above; these do not require rebuilding the image.
6. Choose either manual/on-demand execution or a cron schedule. Set concurrency to avoid two runs using the same cache at once.
7. Send stdout/stderr to the configured Azure logging destination and restrict access to those logs. The app is designed to redact secrets, but logs should still be treated as operational data.

### 6. Validate and operate

1. Start one manual execution before enabling a schedule. Confirm that the job resolves Key Vault secrets, writes files to the Azure Files mount, and can reach Spotify's API.
2. After a new `latest` image is published, follow the configured Container Apps update/refresh procedure before the next run; verify the job template/revision is set to the public Docker Hub `latest` image. A running execution is not updated in place.
3. Review logs for authentication, pagination, rate-limit handling, playlist progress, and final completion. Confirm the job exit code and playlist changes in Spotify.
4. Verify persistence by confirming cache state remains on the share and is visible to a later execution.
5. Enable a schedule only after confirming the managed-playlist clearing/rebuild behavior is acceptable. Monitor failed executions and Spotify rate-limit/authentication errors.
6. For an invalid/revoked refresh token, update the Key Vault-backed secret using the one-time user-consent process and rerun. For storage failures, check mount configuration, share availability, and write permissions.

## Specification, plan, and task index

- [Playlist generation parity spec](.specify/specs/001-playlist-generation/spec.md) · [plan](.specify/specs/001-playlist-generation/plan.md) · [tasks](.specify/specs/001-playlist-generation/tasks.md)
- [Headless Spotify authentication and token refresh spec](.specify/specs/002-spotify-token-refresh/spec.md) · [plan](.specify/specs/002-spotify-token-refresh/plan.md) · [tasks](.specify/specs/002-spotify-token-refresh/tasks.md)
- [Environment-based job configuration spec](.specify/specs/003-environment-configuration/spec.md) · [plan](.specify/specs/003-environment-configuration/plan.md) · [tasks](.specify/specs/003-environment-configuration/tasks.md)
- [Persistent mounted cache and resume spec](.specify/specs/004-persistent-cache/spec.md) · [plan](.specify/specs/004-persistent-cache/plan.md) · [tasks](.specify/specs/004-persistent-cache/tasks.md)
- [Azure Container Apps Job deployment spec](.specify/specs/005-azure-container-app-job/spec.md) · [plan](.specify/specs/005-azure-container-app-job/plan.md) · [tasks](.specify/specs/005-azure-container-app-job/tasks.md)
- [Required mocked unit tests and GitHub CI merge gate spec](.specify/specs/006-unit-tests-and-github-ci/spec.md) · [plan](.specify/specs/006-unit-tests-and-github-ci/plan.md) · [tasks](.specify/specs/006-unit-tests-and-github-ci/tasks.md)
- [Python port constitution](.specify/memory/constitution.md)

## Security note

The existing .NET `appsettings.json` contains credential-looking values committed to the repository. Treat any real values there as exposed: rotate them before using the Python version, and do not copy them into these docs, environment files, or deployment history. The Python specs require all credentials to be supplied via Azure Key Vault-backed Container Apps secrets.
