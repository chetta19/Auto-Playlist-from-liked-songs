# Tasks: Azure Container Apps Job deployment

**Spec:** `spec.md`  
**Plan:** `plan.md`  
**Dependencies:** Features 001–004 (finite job, auth, settings, cache) and feature 006 (required tests and image publishing).

## Phase 1: Container packaging

- [ ] T001 Add reproducible Python package/dependency metadata for the Python 3.15 application.
- [ ] T002 Add a minimal `Python/Dockerfile` with a non-root runtime user and `python -m auto_playlist` finite-process entry point.
- [ ] T003 Add `.dockerignore` rules excluding credentials, local environments, VCS data, tests/caches as appropriate, and development artifacts.
- [ ] T004 Build and smoke-test the image locally with fake configuration; verify it exits with the expected status and contains no secrets.

## Phase 2: Docker Hub publishing and Azure pull

- [ ] T005 Configure the public Docker Hub namespace/repository as non-secret GitHub Actions variables and push credentials as protected GitHub Actions secrets.
- [ ] T006 Add/verify the main-branch GitHub Actions publisher from feature 006; require successful Python unit tests before publishing `<namespace>/<repository>:latest`.
- [ ] T007 Verify pull-request workflows do not receive Docker Hub secrets and never publish images.
- [ ] T008 Configure the Container Apps Job to pull the public Docker Hub `latest` image without Docker Hub push credentials in Azure or the container.
- [ ] T009 Document image update/refresh steps after a new `latest` publication and verify a subsequent execution uses the updated image.

## Phase 3: Azure job configuration and runbook

- [ ] T010 Document Key Vault secret creation, managed identity permissions, Key Vault-backed Container Apps secret references, and environment variable mappings.
- [ ] T011 Document Azure Files creation/registration/mount at `/data`, `CACHE_DIR=/data`, and persistence verification across runs.
- [ ] T012 Document manual and scheduled job configuration, execution limits, concurrency guidance, logs, failure handling, and Spotify token rotation.
- [ ] T013 Document that only one execution may use the same account/cache path and that `latest` is mutable.
- [ ] T014 Verify runbook placeholders are clear and no credential values are included.

## Phase 4: Operational verification

- [ ] T015 Perform a controlled Azure manual run using Key Vault secrets and mounted Azure Files; confirm expected exit status and cache persistence.
- [ ] T016 Review sanitized logs and verify public Docker Hub image pulls and updates as documented.
- [ ] T017 Confirm the required `Python unit tests` GitHub check is green and configured as a merge blocker before merging implementation.

## Completion criteria
The finite job image is published to public Docker Hub as `latest` only after tests pass, Azure Container Apps pulls that image, and the step-by-step runbook covers secure secrets, persistent storage, scheduling, and updates.
