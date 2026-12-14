"""Pure playlist naming and liked-track classification rules."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from .config import Settings

PLAYLIST_PREFIX = "Liked Songs - "
GENRE_KEYWORDS = ("Metal", "Rock", "Pop", "Punk", "Quebecois")


def _release_year(track: dict[str, Any]) -> int | None:
    raw = (track.get("album") or {}).get("release_date")
    if not isinstance(raw, str) or len(raw) < 4 or not raw[:4].isdigit():
        return None
    year = int(raw[:4])
    if year < 1 or year > 9999:
        return None
    return year


def _added_at(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def base_playlist_names(
    saved_track: dict[str, Any],
    display_name: str,
    settings: Settings,
    *,
    now: datetime | None = None,
) -> list[str]:
    """Return the built-in playlist names for one saved-track API item."""
    track = saved_track.get("track") or {}
    names: list[str] = []
    year = _release_year(track)
    if year is not None:
        names.append(f"{PLAYLIST_PREFIX}{year // 10 * 10}s")
    names.append(f"{PLAYLIST_PREFIX}{display_name}")
    if settings.playlist_by_year and year is not None:
        names.append(f"{PLAYLIST_PREFIX}{year}")

    added = _added_at(saved_track.get("added_at"))
    reference = (now or datetime.now(UTC)).astimezone(UTC)
    if added is not None:
        if added >= reference - timedelta(days=30):
            # Preserve the legacy playlist spelling, including the double space.
            names.append(f"{PLAYLIST_PREFIX} Liked in last 30 days")
        if added >= reference - timedelta(days=90):
            names.append(f"{PLAYLIST_PREFIX} Liked in last 90 days")
    return list(dict.fromkeys(names))


def genre_playlist_names(genres: list[str] | None, *, enabled: bool) -> list[str]:
    if not enabled or not genres:
        return []
    matching: list[str] = []
    for keyword in GENRE_KEYWORDS:
        if any(keyword.casefold() in genre.casefold() for genre in genres if isinstance(genre, str)):
            matching.append(f"{PLAYLIST_PREFIX} {keyword}")
    return matching
