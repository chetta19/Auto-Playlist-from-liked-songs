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

The following examples use **PowerShell syntax with the Azure CLI (`az`)**. They are a guided template, not a single copy/paste deployment: replace the placeholders, run the steps in order, and confirm CLI options with `az <command> --help` if your Azure CLI/Container Apps extension differs. These commands create Azure resources and can incur costs. Spotify secrets and storage keys are entered through variables/prompts rather than literal values in the command history.

### 1. Prerequisites and names

You need an Azure subscription with permission to create a resource group, Container Apps environment/job, Key Vault, managed identity, role assignments, storage account, and Azure Files share. Install/update Azure CLI and the Container Apps extension, and sign in:

```powershell
az login
az extension add --name containerapp --upgrade
az provider register --namespace Microsoft.App
az provider register --namespace Microsoft.OperationalInsights
az provider register --namespace Microsoft.Storage
```

Set your resource names once in this PowerShell session. Storage account and Key Vault names must be globally unique; the storage account name must be lowercase letters/numbers and 3–24 characters. Choose a supported Azure region and review the SKU/replication cost before creating resources.

```powershell
$SubscriptionId = "<your-subscription-id>"
$Location = "canadacentral"
$ResourceGroup = "rg-auto-playlist"
$EnvironmentName = "cae-auto-playlist"
$JobName = "auto-playlist-job"
$IdentityName = "id-auto-playlist-job"
$KeyVaultName = "<globally-unique-key-vault-name>"
$StorageAccountName = "<globally-unique-lowercase-storage-name>"
$FileShareName = "playlist-cache"
$EnvironmentStorageName = "playlist-cache"
$DockerHubNamespace = "davcha"
$DockerHubRepository = "auto-playlist-from-liked-songs"
$Image = "${DockerHubNamespace}/${DockerHubRepository}:latest"

az account set --subscription $SubscriptionId
az group create --name $ResourceGroup --location $Location --output table
az containerapp env create `
  --name $EnvironmentName `
  --resource-group $ResourceGroup `
  --location $Location
```

The Docker Hub repository must already exist with **Public** visibility. Before the first push to `main`, configure GitHub Actions as described in [Publish the image](#4-prepare-github-and-docker-hub-publishing) below. The PR test workflow does not publish an image.

### 2. Create the managed identity and Key Vault

Create a user-assigned identity for the job. Container Apps uses this identity to resolve the Key Vault-backed secrets; the Python process itself reads the resulting environment variables and does not need a Key Vault SDK.

```powershell
$Identity = az identity create `
  --name $IdentityName `
  --resource-group $ResourceGroup `
  --location $Location `
  --output json | ConvertFrom-Json
$IdentityId = $Identity.id
$IdentityPrincipalId = $Identity.principalId

az keyvault create `
  --name $KeyVaultName `
  --resource-group $ResourceGroup `
  --location $Location `
  --enable-rbac-authorization true `
  --output table
$KeyVaultId = az keyvault show `
  --name $KeyVaultName `
  --resource-group $ResourceGroup `
  --query id --output tsv
$KeyVaultUri = az keyvault show `
  --name $KeyVaultName `
  --resource-group $ResourceGroup `
  --query properties.vaultUri --output tsv

az role assignment create `
  --assignee-object-id $IdentityPrincipalId `
  --assignee-principal-type ServicePrincipal `
  --role "Key Vault Secrets User" `
  --scope $KeyVaultId
```

Role assignments can take a few minutes to propagate. Keep the identity resource ID in `$IdentityId`; it will be attached to the job and referenced by the job's Key Vault secret configuration.

### 3. Put Spotify values in Key Vault

First create/select a Spotify developer app and register this exact redirect URI: `http://127.0.0.1:5000/callback`. On your local machine, run the local authorization helper described in [One-time Spotify authorization](#one-time-spotify-authorization-on-your-local-machine). It saves the refresh token to `~/.config/auto-playlist/spotify-refresh-token` with owner-only permissions.

The following PowerShell example reads the Client Secret without echoing it and reads the refresh token from that local file. `az keyvault secret set` receives each value through a variable; do not replace these variables with literal secrets in a command. If your organization prohibits secrets in process arguments, set the three Key Vault values through the Azure Portal's secret-entry UI instead. Never commit the token file or paste secret values into chat.

```powershell
$SpotifyClientId = Read-Host "Spotify Client ID"
$SpotifyClientSecretSecure = Read-Host "Spotify Client Secret" -AsSecureString
$SecretBstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($SpotifyClientSecretSecure)
try {
  $SpotifyClientSecret = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($SecretBstr)
  $RefreshTokenPath = Join-Path $HOME ".config/auto-playlist/spotify-refresh-token"
  $SpotifyRefreshToken = (Get-Content -Path $RefreshTokenPath -Raw).Trim()

  az keyvault secret set --vault-name $KeyVaultName --name "spotify-client-id" `
    --value $SpotifyClientId --output none
  az keyvault secret set --vault-name $KeyVaultName --name "spotify-client-secret" `
    --value $SpotifyClientSecret --output none
  az keyvault secret set --vault-name $KeyVaultName --name "spotify-refresh-token" `
    --value $SpotifyRefreshToken --output none
}
finally {
  if ($SecretBstr -ne [IntPtr]::Zero) {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($SecretBstr)
  }
  Remove-Variable SpotifyClientSecret, SpotifyRefreshToken -ErrorAction SilentlyContinue
}
```

After confirming the secrets were saved, remove the local refresh-token file. If Spotify revokes/replaces the token, repeat the local consent process and update the `spotify-refresh-token` Key Vault secret. The scheduled job never performs browser consent.

### 4. Prepare GitHub and Docker Hub publishing

Create a Docker Hub repository named `auto-playlist-from-liked-songs` under the `davcha` namespace and set it to **Public**. Create a Docker Hub access token with permission to push to that repository. In GitHub, open **Settings → Secrets and variables → Actions** and add these **repository secrets**:

- `DOCKERHUB_USERNAME`: the Docker Hub account username used to authenticate.
- `DOCKERHUB_TOKEN`: the Docker Hub access token. Do not share or commit it.

Add these **repository variables**:

- `DOCKERHUB_NAMESPACE`: `davcha`
- `DOCKERHUB_REPOSITORY`: `auto-playlist-from-liked-songs`

If you have GitHub CLI installed and authenticated for this repository, the non-secret variables can also be set from PowerShell:

```powershell
gh variable set DOCKERHUB_NAMESPACE --body "davcha"
gh variable set DOCKERHUB_REPOSITORY --body "auto-playlist-from-liked-songs"
```

Add the two secrets through GitHub's UI (or `gh secret set` interactively); never put the token in a command literal. The workflow runs the unit tests on pull requests, but publishes only on a trusted push to `main` after the tests pass. It pushes `davcha/auto-playlist-from-liked-songs:latest`. The Azure Job does not need the Docker Hub push token because this image is public.

### 5. Create the Azure Files share and register it with the environment

Create a StorageV2 account and a file share. The storage account key is used to register the Azure Files share with the Container Apps environment; keep it in a PowerShell variable and do not print it or paste it into the README/deployment files.

```powershell
az storage account create `
  --name $StorageAccountName `
  --resource-group $ResourceGroup `
  --location $Location `
  --sku Standard_LRS `
  --kind StorageV2 `
  --min-tls-version TLS1_2 `
  --output table

$StorageKey = az storage account keys list `
  --resource-group $ResourceGroup `
  --account-name $StorageAccountName `
  --query "[0].value" --output tsv

az storage share create `
  --name $FileShareName `
  --account-name $StorageAccountName `
  --account-key $StorageKey `
  --output table

az containerapp env storage set `
  --name $EnvironmentName `
  --resource-group $ResourceGroup `
  --storage-name $EnvironmentStorageName `
  --azure-file-account-name $StorageAccountName `
  --azure-file-account-key $StorageKey `
  --azure-file-share-name $FileShareName `
  --access-mode ReadWrite

Remove-Variable StorageKey
```

The job must mount this environment storage at `/data` and use `CACHE_DIR=/data`. Verify the container can write to the mount before it is allowed to change Spotify playlists. Persistent storage is required; the container's ephemeral filesystem is not sufficient for resume state.

### 6. Create the Container Apps Job and configure its template

Wait until GitHub Actions has published the public `latest` image before starting the job. Create a manual job first so it does not run on a schedule before its secrets and volume are configured, then attach the user-assigned identity:

```powershell
az containerapp job create `
  --name $JobName `
  --resource-group $ResourceGroup `
  --environment $EnvironmentName `
  --trigger-type Manual `
  --replica-timeout 7200 `
  --replica-retry-limit 1 `
  --replica-completion-count 1 `
  --parallelism 1 `
  --image $Image `
  --cpu 0.5 `
  --memory 1Gi

az containerapp job identity assign `
  --name $JobName `
  --resource-group $ResourceGroup `
  --user-assigned $IdentityId
```

Save the following as `job-template.yaml` in your working directory. Replace `<KEY_VAULT_URI>` with the value in `$KeyVaultUri` (the URI should end in `/`) and `<USER_ASSIGNED_IDENTITY_RESOURCE_ID>` with `$IdentityId`. Keep this manifest free of secret values; it contains Key Vault secret URIs and references only.

```yaml
properties:
  configuration:
    triggerType: Schedule
    scheduleTriggerConfig:
      cronExpression: "0 3 * * *"
      parallelism: 1
      replicaCompletionCount: 1
    replicaTimeout: 7200
    replicaRetryLimit: 1
    secrets:
      - name: spotify-client-id
        keyVaultUrl: "<KEY_VAULT_URI>secrets/spotify-client-id"
        identity: "<USER_ASSIGNED_IDENTITY_RESOURCE_ID>"
      - name: spotify-client-secret
        keyVaultUrl: "<KEY_VAULT_URI>secrets/spotify-client-secret"
        identity: "<USER_ASSIGNED_IDENTITY_RESOURCE_ID>"
      - name: spotify-refresh-token
        keyVaultUrl: "<KEY_VAULT_URI>secrets/spotify-refresh-token"
        identity: "<USER_ASSIGNED_IDENTITY_RESOURCE_ID>"
  template:
    containers:
      - name: auto-playlist
        image: davcha/auto-playlist-from-liked-songs:latest
        resources:
          cpu: 0.5
          memory: 1Gi
        env:
          - name: SPOTIFY_CLIENT_ID
            secretRef: spotify-client-id
          - name: SPOTIFY_CLIENT_SECRET
            secretRef: spotify-client-secret
          - name: SPOTIFY_REFRESH_TOKEN
            secretRef: spotify-refresh-token
          - name: CACHE_DIR
            value: /data
          - name: PLAYLIST_BY_YEAR
            value: "true"
          - name: PLAYLIST_BY_GENRE
            value: "true"
          - name: PLAYLIST_BY_ARTIST
            value: "true"
          - name: PLAYLIST_ARTIST_MIN_LIKES
            value: "25"
          - name: SPOTIFY_REQUEST_DELAY_MS
            value: "2500"
          - name: SPOTIFY_RETRY_MAX_ATTEMPTS
            value: "10"
        volumeMounts:
          - volumeName: playlist-cache
            mountPath: /data
    volumes:
      - name: playlist-cache
        storageType: AzureFile
        storageName: playlist-cache
```

Use Azure CLI to apply the template to the existing job. Review the CLI output and stop if secret resolution or storage registration reports an error:

```powershell
az containerapp job update `
  --name $JobName `
  --resource-group $ResourceGroup `
  --yaml .\job-template.yaml
```

The example schedule runs once per day at 03:00 UTC; change the cron expression to suit your schedule. Keep `parallelism` at `1` because the first version does not provide a distributed lock for a shared cache. You can override the ordinary playlist and pacing variables in the template without rebuilding the image. Keep the three Spotify values as Key Vault references, never inline values.

### 7. Run once, verify, then schedule

Start a manual execution for the first validation. The job template is now scheduled, but a manual start lets you inspect it before leaving it to the cron schedule:

```powershell
az containerapp job start --name $JobName --resource-group $ResourceGroup
az containerapp job execution list --name $JobName --resource-group $ResourceGroup --output table
```

In the Azure Portal, inspect the execution status and redacted console logs. Confirm the job resolves Key Vault secrets, can write to `/data`, authenticates to Spotify, updates only `Liked Songs - ` playlists, and exits successfully. Verify a second execution sees cache state from the same Azure Files share. Do not enable/leave the schedule until you have reviewed the fresh-run behavior: a fresh run clears managed playlists before rebuilding them.

After a new image is published to the mutable `latest` tag, update the job template/image and start a new execution. For example, reapply the same public image reference through the job update workflow and verify the new execution uses the current image. A running execution is not replaced in place. Monitor failed executions, Key Vault access, storage writes, and Spotify rate limits/token errors.

### 8. Require the test check before merging

In GitHub repository settings, add `Python unit tests` as a required status check for the `main` branch. A green workflow run is not sufficient unless the branch ruleset actually requires the check. The current GitHub integration did not allow this repository's branch-protection settings to be inspected or changed, so have an administrator verify this setting.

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
