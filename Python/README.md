# Python Auto Playlist from Liked Songs

A headless Python 3.15 port of the repository's .NET Spotify playlist generator. It runs as a finite process, suitable for local use or an Azure Container Apps Job. Its source, tests, container definition, and GitHub Actions workflow are in this folder/repository.

> **Caution:** A fresh run clears the contents of playlists whose names start with `Liked Songs - ` before rebuilding them. It does not clear unrelated playlists. Review this behavior before connecting a production Spotify account. At successful completion, managed playlists are made public and their descriptions are updated.

## What the job does

Each execution validates settings, refreshes a Spotify access token directly from the configured refresh token, loads recovery state from `CACHE_DIR`, and processes liked songs into configured decade, user, year, recent-like, genre, and artist playlists. It paginates Spotify responses, batches additions in groups of no more than 40, observes rate limits, and records progress for restart recovery. It does **not** implement discover-rest-of-album playlists.

Spotify credentials are not stored in the cache. Cache/checkpoint state is written beneath `CACHE_DIR` (default `/data`); mount persistent writable storage there in Azure. The first version expects a single job execution per account/cache location at a time.

## Local development and tests

Use Python 3.15.

```bash
cd Python
python3.15 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
python -m pytest -q
```

The unit suite uses fake values and mocked Spotify/token-endpoint answers; it blocks outbound sockets and never calls Spotify, Azure, or Key Vault. The same suite runs in GitHub Actions under Python 3.15.

## One-time Spotify authorization on your local machine

The scheduled Azure job never opens a browser. Authorize the Spotify account once on a trusted local computer and put the resulting refresh token in Azure Key Vault.

1. In the Spotify Developer Dashboard, create/select your app and note its Client ID and Client Secret.
2. Add this exact redirect URI to the app's Redirect URIs: `http://127.0.0.1:5000/callback`. The local helper must use the same URI. Keep port `5000` available during authorization.
3. From the `Python/` directory with the environment activated, set the app credentials locally. Do not type the Client Secret as a command-line argument or commit a local env file.

   Bash/zsh:
   ```bash
   read -r -p 'Spotify Client ID: ' SPOTIFY_CLIENT_ID
   export SPOTIFY_CLIENT_ID
   read -r -s -p 'Spotify Client Secret: ' SPOTIFY_CLIENT_SECRET; echo
   export SPOTIFY_CLIENT_SECRET
   python -m auto_playlist auth-setup
   unset SPOTIFY_CLIENT_ID SPOTIFY_CLIENT_SECRET
   ```

   PowerShell:
   ```powershell
   $env:SPOTIFY_CLIENT_ID = Read-Host 'Spotify Client ID'
   $secret = Read-Host 'Spotify Client Secret' -AsSecureString
   $env:SPOTIFY_CLIENT_SECRET = [Net.NetworkCredential]::new('', $secret).Password
   python -m auto_playlist auth-setup
   Remove-Item Env:SPOTIFY_CLIENT_ID, Env:SPOTIFY_CLIENT_SECRET
   ```

4. The helper opens Spotify in a browser. Sign in, review and approve the requested profile, library, and playlist permissions. Spotify redirects to the loopback callback on your computer; the helper validates the OAuth state and exchanges the one-time code.
5. The helper saves only the refresh token (not the access token or Client Secret) to `~/.config/auto-playlist/spotify-refresh-token` with owner-only file permissions. It does not print the token. If the browser cannot open automatically, the helper displays the authorization URL; use it only on your own machine.
6. In Azure Key Vault, create/update three secrets: `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, and `SPOTIFY_REFRESH_TOKEN`. Copy the refresh token from the protected local file into the last secret using the Azure Portal or your approved secure secret-management workflow. Do not put it in Git, an image, command history, or the mounted cache. Remove the local token file after confirming the Key Vault secret was saved.

The local helper supports `--redirect-uri` and `--output` if you need a different registered loopback URI or local token-file path. The redirect must remain an HTTP loopback address and the exact registered URI must match. If Spotify later revokes/replaces the refresh token, repeat this authorization process and update the Key Vault secret.

## Environment variables

| Variable | Required | Default | Description |
|---|---:|---|---|
| `SPOTIFY_CLIENT_ID` | Yes | — | Spotify application Client ID; provide to the job through an Azure secret reference. |
| `SPOTIFY_CLIENT_SECRET` | Yes | — | Spotify application Client Secret; provide through an Azure secret reference. |
| `SPOTIFY_REFRESH_TOKEN` | Yes | — | Pre-authorized user's refresh token; provide through an Azure secret reference. |
| `CACHE_DIR` | No | `/data` | Directory for the managed-playlist index, progress, and pending additions. Mount persistent writable storage here in Azure. |
| `PLAYLIST_BY_YEAR` | No | `true` | Create per-year playlists. |
| `PLAYLIST_BY_GENRE` | No | `true` | Create selected genre playlists (`Metal`, `Rock`, `Pop`, `Punk`, `Quebecois`). |
| `PLAYLIST_BY_ARTIST` | No | `true` | Create playlists per artist. |
| `PLAYLIST_ARTIST_MIN_LIKES` | No | `25` | Minimum liked tracks required for an artist playlist. |
| `SPOTIFY_REQUEST_DELAY_MS` | No | `2500` | Minimum spacing between Spotify API requests; use `0` only for tests or controlled development. |
| `SPOTIFY_RETRY_MAX_ATTEMPTS` | No | `10` | Maximum attempts for rate-limited/transient Spotify API requests. |

Booleans accept only case-insensitive `true` or `false`. Integer and required-value errors fail at startup before playlist mutations and do not echo secret values. The Spotify token is refreshed in memory when missing/near expiry; it is never written to `CACHE_DIR`. If Spotify returns a replacement refresh token, the job uses it only in memory for that process and warns the operator to update Key Vault before the next run.

## Required tests and merge gate

The GitHub Actions workflow `.github/workflows/python-tests-and-publish.yml` runs the complete mocked unit suite on every pull request to `main` and on pushes to `main`. The `Python unit tests` status check must be configured as required in the repository's `main` branch rules before merge. A failed, pending, cancelled, skipped, or missing check must block merge. CI tests do not receive Spotify, Azure, or Docker Hub credentials.

## Publish the image to public Docker Hub

Before the first publish:

1. Create a Docker Hub repository and set its visibility to **Public**. Choose the namespace and repository name that Azure will pull.
2. In GitHub repository **Settings → Secrets and variables → Actions**, add secrets `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` (a dedicated Docker Hub access token with push permission).
3. Add variables `DOCKERHUB_NAMESPACE` and `DOCKERHUB_REPOSITORY` with the public namespace/repository values.
4. Configure the `Python unit tests` check as required for `main`.

Pull requests only run tests. A push to `main` runs tests first; only if they pass does the separate publish job log in and publish `DOCKERHUB_NAMESPACE/DOCKERHUB_REPOSITORY:latest`. Docker Hub credentials are only available to that trusted publish job, never to pull-request code. The image must contain no Spotify credentials or private configuration.

The `latest` tag is mutable. Treat it as a deployment pointer, not an immutable release identifier. After a new image is published, use the Azure Portal/CLI procedure supported by your Container Apps Job API version to update/save the job template or otherwise trigger an image refresh, then start a new execution and verify it uses the new image. An already-running execution is not replaced in place.

## Azure Container Apps Job setup

The Azure resource names, subscription, region, Docker Hub namespace, and repository are placeholders. Use your organization's approved Azure networking, identity, and logging policies.

### 1. Create the Azure prerequisites

- Create a resource group, Azure Container Apps environment, and Azure Key Vault.
- Create a user-assigned or system-assigned managed identity for the Container Apps Job. Grant it least-privilege permission to read the three Spotify secrets in Key Vault, and configure Container Apps to use the identity for Key Vault secret resolution.
- Create an Azure Storage account and Azure Files share for the job state. Register the share with the Container Apps environment using the supported storage configuration for that environment.
- Confirm the public Docker Hub image repository exists and GitHub Actions has the publishing secrets/variables described above.

### 2. Configure Key Vault-backed Container Apps secrets

1. In the Container Apps Job's secret configuration, add references to the three Key Vault secret URIs using the configured managed identity.
2. Map each Container Apps secret to an environment variable using `secretRef`: `SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`, and `SPOTIFY_REFRESH_TOKEN`.
3. Keep the values out of plain environment configuration, deployment files, image build arguments, and logs. Rotate a revoked Spotify refresh token by repeating the local authorization flow and updating the Key Vault secret.

### 3. Mount persistent cache storage

1. Add the registered Azure Files share as a volume in the Job template and mount it read/write at `/data`.
2. Set `CACHE_DIR=/data` and verify the container user can write to the mount before allowing Spotify mutations.
3. Use the same share for subsequent executions. Do not run overlapping job executions against the same Spotify account/cache path; the first version has no distributed lock.

### 4. Create the Container Apps Job

1. Create a finite Container Apps Job using the public Docker Hub image `DOCKERHUB_NAMESPACE/DOCKERHUB_REPOSITORY:latest`. Do not add Docker Hub push credentials to Azure; public image pulls do not use the GitHub publisher secret.
2. Attach the Key Vault secret references and the Azure Files volume mount.
3. Add ordinary environment variables as needed. Playlist flags/thresholds, request pacing, retry count, and `CACHE_DIR` can be changed without rebuilding the image.
4. Configure a reasonable execution timeout/retry policy and prevent overlapping executions that share the same cache.
5. Choose manual/on-demand execution or set a cron schedule. Send stdout/stderr to the approved Azure logging destination and restrict log access.

### 5. Validate and operate

1. Start one manual execution before enabling a schedule. Verify Key Vault resolution, cache writes to the Azure Files mount, Spotify authentication, playlist updates, and a successful exit code.
2. Review redacted logs for pagination, rate limits, progress, and completion. Verify that unrelated playlists were not changed and that managed playlists have the expected names/visibility.
3. Verify persistence by starting another execution with the same storage mount and confirming it can read the existing cache.
4. When a new `latest` image is published, trigger the supported job-template/image refresh procedure and verify the next execution uses it.
5. Enable scheduling only after reviewing the fresh-run clearing behavior. Monitor failed executions, Spotify authentication/rate-limit errors, Key Vault access, and storage write failures.

## Specification, plan, and task index

- [Playlist generation parity](.specify/specs/001-playlist-generation/spec.md) · [plan](.specify/specs/001-playlist-generation/plan.md) · [tasks](.specify/specs/001-playlist-generation/tasks.md)
- [Headless Spotify authentication](.specify/specs/002-spotify-token-refresh/spec.md) · [plan](.specify/specs/002-spotify-token-refresh/plan.md) · [tasks](.specify/specs/002-spotify-token-refresh/tasks.md)
- [Environment configuration](.specify/specs/003-environment-configuration/spec.md) · [plan](.specify/specs/003-environment-configuration/plan.md) · [tasks](.specify/specs/003-environment-configuration/tasks.md)
- [Persistent cache](.specify/specs/004-persistent-cache/spec.md) · [plan](.specify/specs/004-persistent-cache/plan.md) · [tasks](.specify/specs/004-persistent-cache/tasks.md)
- [Azure Container Apps Job](.specify/specs/005-azure-container-app-job/spec.md) · [plan](.specify/specs/005-azure-container-app-job/plan.md) · [tasks](.specify/specs/005-azure-container-app-job/tasks.md)
- [Required unit tests and CI](.specify/specs/006-unit-tests-and-github-ci/spec.md) · [plan](.specify/specs/006-unit-tests-and-github-ci/plan.md) · [tasks](.specify/specs/006-unit-tests-and-github-ci/tasks.md)
- [Python port constitution](.specify/memory/constitution.md)

## Security note

The existing .NET `appsettings.json` contains credential-looking values committed to the repository. Treat any real values there as exposed: rotate them before using this Python version. Never copy them into this Python project, local dotenv files, Docker images, or Azure deployment history.
