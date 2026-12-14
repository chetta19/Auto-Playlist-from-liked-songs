"""Environment-based application settings and validation."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path


class ConfigurationError(ValueError):
    """Raised when runtime configuration is missing or invalid."""


@dataclass(frozen=True)
class Settings:
    client_id: str = field(repr=False)
    client_secret: str = field(repr=False)
    refresh_token: str = field(repr=False)
    cache_dir: Path = Path("/data")
    playlist_by_year: bool = True
    playlist_by_genre: bool = True
    playlist_by_artist: bool = True
    artist_min_likes: int = 25
    request_delay_ms: int = 2500
    retry_max_attempts: int = 10


def _required(environ: Mapping[str, str], name: str) -> str:
    value = environ.get(name, "").strip()
    if not value:
        raise ConfigurationError(f"Required environment variable {name} is missing or blank")
    return value


def _boolean(environ: Mapping[str, str], name: str, default: bool) -> bool:
    raw = environ.get(name)
    if raw is None:
        return default
    value = raw.strip().casefold()
    if value == "true":
        return True
    if value == "false":
        return False
    raise ConfigurationError(f"{name} must be 'true' or 'false'")


def _integer(
    environ: Mapping[str, str], name: str, default: int, *, minimum: int
) -> int:
    raw = environ.get(name)
    if raw is None:
        return default
    try:
        value = int(raw.strip())
    except (TypeError, ValueError) as exc:
        raise ConfigurationError(f"{name} must be an integer") from exc
    if value < minimum:
        raise ConfigurationError(f"{name} must be at least {minimum}")
    return value


def load_settings(environ: Mapping[str, str] | None = None) -> Settings:
    """Load and validate settings without causing filesystem or network side effects."""
    env = os.environ if environ is None else environ
    cache_value = env.get("CACHE_DIR", "/data").strip()
    if not cache_value:
        raise ConfigurationError("CACHE_DIR must not be blank")

    return Settings(
        client_id=_required(env, "SPOTIFY_CLIENT_ID"),
        client_secret=_required(env, "SPOTIFY_CLIENT_SECRET"),
        refresh_token=_required(env, "SPOTIFY_REFRESH_TOKEN"),
        cache_dir=Path(cache_value).expanduser(),
        playlist_by_year=_boolean(env, "PLAYLIST_BY_YEAR", True),
        playlist_by_genre=_boolean(env, "PLAYLIST_BY_GENRE", True),
        playlist_by_artist=_boolean(env, "PLAYLIST_BY_ARTIST", True),
        artist_min_likes=_integer(env, "PLAYLIST_ARTIST_MIN_LIKES", 25, minimum=0),
        request_delay_ms=_integer(env, "SPOTIFY_REQUEST_DELAY_MS", 2500, minimum=0),
        retry_max_attempts=_integer(env, "SPOTIFY_RETRY_MAX_ATTEMPTS", 10, minimum=1),
    )
