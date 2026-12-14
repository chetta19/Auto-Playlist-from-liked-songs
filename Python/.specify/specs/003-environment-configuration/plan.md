# Implementation Plan: Environment-based job configuration

**Spec:** `spec.md`  
**Status:** Proposed — planning only; no implementation is included in this change.

## Summary
Build a single startup configuration boundary that reads and validates all runtime settings from environment variables before authentication, filesystem mutation, or Spotify playlist changes. Keep secret values out of diagnostics and align defaults with the approved feature specs.

## Technical context
- **Language/runtime:** Python 3.12; standard-library `os.environ` and `dataclasses` are sufficient; avoid a configuration framework unless implementation needs justify it.
- **Inputs:** environment variables only; Key Vault values arrive through Container Apps secret references.
- **Validation:** pure parser/validator returning an immutable settings object; no Spotify/Azure dependency.
- **Tests:** `pytest` with isolated environment fixtures and non-secret placeholder credential strings.

## Design
- Add an immutable `Settings` model and one `load_settings(environ)` entry point; accepting an environment mapping enables deterministic tests.
- Parse booleans using a documented case-insensitive allowlist (e.g. `true`/`false`) and reject all other values with the variable name but not its value.
- Validate required client ID, client secret, and refresh token as present and non-blank; never echo secret values in validation errors.
- Validate integer thresholds, delay, retry count, and minimum year constraints as specified; distinguish settings that can be zero from those that must be positive.
- Set `CACHE_DIR=/data`, playlist defaults (year/genre/artist enabled; artist threshold 25), pacing (2500 ms), and retries (10) in exactly one place.
- Invoke validation at the CLI entry point before creating cache files or constructing an API client.

## Project structure additions
- `Python/src/auto_playlist/config.py` — settings model, parsers, defaults, validation.
- `Python/tests/unit/test_config.py` — defaults, overrides, parsing, required secrets, invalid values, bounds, and error redaction.
- `Python/README.md` — canonical variable table and secret/non-secret mapping.

## Implementation sequence
1. Translate the environment-variable table in `spec.md` into a frozen settings model.
2. Implement parser functions with explicit accepted values and actionable non-secret errors.
3. Add tests for defaults, each override, case-insensitive booleans, malformed values, missing credentials, numeric boundaries, and environment isolation.
4. Add a preflight call in `__main__` and verify invalid configuration exits before any cache or API operation (mocked assertions).
5. Keep README variable names/defaults synchronized with tests and feature specs.

## Constitution check
- Explicit, validated environment-driven settings.
- No secret defaults or secret values in errors/logs.
- Unit tests require no external services and use fake values.
- Required GitHub Actions test check blocks merge on failure.

## Risks and open decisions
- Keep variable names stable once implementation begins; renaming them later would require Container Apps job updates.
- Decide precise accepted boolean spellings and minimum-year ceiling in implementation tests/docs before shipping; invalid values must always fail fast.
