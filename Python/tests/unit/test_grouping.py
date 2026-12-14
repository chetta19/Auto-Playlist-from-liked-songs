from datetime import UTC, datetime

from auto_playlist.config import Settings
from auto_playlist.grouping import base_playlist_names, genre_playlist_names


def make_settings(**changes):
    values = {
        "client_id": "fake-id",
        "client_secret": "fake-secret",
        "refresh_token": "fake-token",
        "playlist_by_year": True,
        "playlist_by_genre": True,
        "playlist_by_artist": True,
        "artist_min_likes": 25,
        "request_delay_ms": 0,
        "retry_max_attempts": 3,
    }
    values.update(changes)
    return Settings(**values)


def test_base_names_preserve_legacy_playlist_spelling():
    now = datetime(2025, 1, 20, tzinfo=UTC)
    liked = {
        "added_at": "2025-01-01T00:00:00Z",
        "track": {"uri": "spotify:track:fake", "album": {"release_date": "1994-05-01"}},
    }
    assert base_playlist_names(liked, "Tester", make_settings(), now=now) == [
        "Liked Songs - 1990s",
        "Liked Songs - Tester",
        "Liked Songs - 1994",
        "Liked Songs -  Liked in last 30 days",
        "Liked Songs -  Liked in last 90 days",
    ]


def test_year_toggle_and_bad_dates():
    liked = {"track": {"album": {"release_date": "unknown"}}}
    names = base_playlist_names(liked, "Tester", make_settings(playlist_by_year=False))
    assert names == ["Liked Songs - Tester"]


def test_recent_cutoffs_use_utc():
    now = datetime(2025, 5, 1, tzinfo=UTC)
    liked = {"added_at": "2025-03-15T00:00:00Z", "track": {"album": {"release_date": "2020"}}}
    names = base_playlist_names(liked, "Tester", make_settings(playlist_by_year=False), now=now)
    assert "Liked Songs -  Liked in last 90 days" in names
    assert "Liked Songs -  Liked in last 30 days" not in names


def test_genre_keywords_are_case_insensitive_and_unique():
    names = genre_playlist_names(["alternative metal", "Metal core", "pop rock"], enabled=True)
    assert names == ["Liked Songs -  Metal", "Liked Songs -  Rock", "Liked Songs -  Pop"]
    assert genre_playlist_names(["metal"], enabled=False) == []
