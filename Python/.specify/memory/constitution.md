# Python port constitution

## Purpose
The Python application is a headless, scheduled-job port of the existing .NET Spotify liked-songs playlist generator. It is designed to run as an Azure Container Apps Job and must preserve the existing playlist-generation behavior unless a feature spec explicitly refines it.

## Principles
1. **No interactive runtime:** scheduled executions must not open a browser or require a local callback server. Spotify user authorization is represented by a refresh token provisioned out-of-band.
2. **Secrets stay external:** Spotify client credentials and the refresh token are injected at runtime from Azure Container Apps secrets backed by Azure Key Vault. Never commit, print, or place secrets in ordinary configuration or cache files.
3. **Recoverable execution:** cache and checkpoint files live under one configurable directory that can be mounted on persistent Azure storage. A failed or restarted execution must avoid silently skipping liked tracks or duplicating additions where practical.
4. **Configuration is explicit:** behavior-affecting settings are environment variables, validated at startup, with documented names, defaults, and allowed values.
5. **Spotify API safety:** paginate, batch writes, observe rate limits/retry guidance, and emit actionable operational logs without logging credentials or tokens.
6. **Mocked unit-test coverage is mandatory:** every feature with logic MUST have automated unit tests that exercise success, failure, and boundary cases using deterministic mocked Spotify/API responses. Unit tests MUST NOT require Spotify credentials, call Spotify or Azure, or depend on external network access.
7. **CI is a merge gate:** the Python unit-test suite MUST run in GitHub Actions for every pull request targeting the integration branch. Its successful status check MUST be required by repository merge policy; a pull request cannot be merged while the check is failing, pending, or skipped.
8. **Spec-first boundary:** this change contains specifications and operator documentation only. Python implementation, tests, container files, workflow files, deployment templates, and dependency manifests are out of scope until the specs are reviewed. Once implementation begins, the test and CI requirements above are mandatory, not optional follow-up work.
