# Feature: Environment-based job configuration

**Status:** Proposed

## User story
As an operator, I want to configure Spotify credentials, playlist behavior, cache storage, and API pacing through environment variables, so I can use the same image across environments and configure an Azure Container Apps Job without rebuilding it.

## Requirements
- **FR-001:** All runtime settings MUST be read from environment variables; secrets MUST have no insecure source-code or image defaults.
- **FR-002:** The job MUST validate configuration before any Spotify mutations and fail fast with the variable name and expected format, never echoing secret values.
- **FR-003:** Boolean settings MUST accept documented case-insensitive true/false forms and reject ambiguous values.
- **FR-004:** Defaults MUST preserve the effective behavior of the current appsettings: playlist by year enabled, by genre enabled, by artist enabled, album discovery enabled, minimum discovery year `2021`, minimum liked tracks per artist `25`. Other safe defaults (cache directory, batch pacing and retry limits) MUST be documented in `Python/README.md`.
- **FR-005:** The settings below MUST be supported. Exact identifiers are proposed for the Python implementation and should remain stable after review.

| Environment variable | Type | Required | Proposed default / meaning |
|---|---|---:|---|
| `SPOTIFY_CLIENT_ID` | string | Yes | Spotify application client ID |
| `SPOTIFY_CLIENT_SECRET` | secret string | Yes | Spotify application client secret |
| `SPOTIFY_REFRESH_TOKEN` | secret string | Yes | Pre-authorized user's refresh token |
| `CACHE_DIR` | path | No | `/data`; all cache/checkpoint files use this directory |
| `PLAYLIST_BY_YEAR` | boolean | No | `true` |
| `PLAYLIST_BY_GENRE` | boolean | No | `true` |
| `PLAYLIST_BY_ARTIST` | boolean | No | `true` |
| `PLAYLIST_DISCOVER_ALBUMS` | boolean | No | `true` |
| `PLAYLIST_DISCOVER_MIN_YEAR` | integer | No | `2021`; positive year required when discovery is enabled |
| `PLAYLIST_ARTIST_MIN_LIKES` | integer | No | `25`; non-negative |
| `SPOTIFY_REQUEST_DELAY_MS` | integer | No | `2500`; non-negative pacing delay between operations |
| `SPOTIFY_RETRY_MAX_ATTEMPTS` | integer | No | `10`; positive bounded retry count |

- **FR-006:** Each setting MUST be documented with its Azure Container Apps secret or ordinary environment-variable mapping. Sensitive values MUST only be set through secret references.
- **FR-007:** A configured cache directory that does not exist MAY be created at startup. If it is not writable, the job MUST fail before Spotify mutations begin.

## Acceptance scenarios
1. **Default configuration:** Given required Spotify secrets and no optional settings, when startup validation runs, then the documented defaults above are applied.
2. **Environment override:** Given `PLAYLIST_BY_ARTIST=false` and `PLAYLIST_ARTIST_MIN_LIKES=12`, when the job starts, then artist playlists are disabled and the parsed threshold is 12.
3. **Invalid configuration:** Given an invalid boolean, negative threshold, or non-integer retry setting, when startup validation runs, then the job exits before making Spotify mutations and identifies the invalid variable.
4. **Secret absent:** Given any required secret is missing or blank, when startup validation runs, then the job exits with a credential-specific message that does not disclose other values.
5. **Persistent cache path:** Given `CACHE_DIR` points to a mounted writable directory, when the job starts, then every persistent cache/checkpoint file is stored beneath that directory.
