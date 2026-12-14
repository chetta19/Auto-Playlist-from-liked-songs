from pathlib import Path

import pytest

from auto_playlist.config import ConfigurationError, load_settings

BASE = {
    "SPOTIFY_CLIENT_ID": "fake-client-id",
    "SPOTIFY_CLIENT_SECRET": "fake-client-secret",
    "SPOTIFY_REFRESH_TOKEN": "fake-refresh-token",
}


def test_defaults_match_spec():
    settings = load_settings(BASE)
    assert settings.cache_dir == Path("/data")
    assert settings.playlist_by_year is True
    assert settings.playlist_by_genre is True
    assert settings.playlist_by_artist is True
    assert settings.artist_min_likes == 25
    assert settings.request_delay_ms == 2500
    assert settings.retry_max_attempts == 10


def test_environment_overrides_are_parsed():
    settings = load_settings(
        {
            **BASE,
            "CACHE_DIR": "~/playlist-cache",
            "PLAYLIST_BY_ARTIST": "FALSE",
            "PLAYLIST_BY_GENRE": "true",
            "PLAYLIST_ARTIST_MIN_LIKES": "12",
            "SPOTIFY_REQUEST_DELAY_MS": "0",
            "SPOTIFY_RETRY_MAX_ATTEMPTS": "2",
        }
    )
    assert settings.cache_dir == Path("~/playlist-cache").expanduser()
    assert settings.playlist_by_artist is False
    assert settings.playlist_by_genre is True
    assert settings.artist_min_likes == 12
    assert settings.request_delay_ms == 0
    assert settings.retry_max_attempts == 2


@pytest.mark.parametrize("value", ["1", "yes", "on", "", "sometimes"])
def test_boolean_parser_rejects_ambiguous_values(value):
    with pytest.raises(ConfigurationError, match="PLAYLIST_BY_YEAR"):
        load_settings({**BASE, "PLAYLIST_BY_YEAR": value})


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("PLAYLIST_ARTIST_MIN_LIKES", "-1"),
        ("SPOTIFY_REQUEST_DELAY_MS", "-10"),
        ("SPOTIFY_RETRY_MAX_ATTEMPTS", "0"),
        ("SPOTIFY_RETRY_MAX_ATTEMPTS", "not-an-int"),
    ],
)
def test_integer_validation(name, value):
    with pytest.raises(ConfigurationError, match=name):
        load_settings({**BASE, name: value})


@pytest.mark.parametrize("name", ["SPOTIFY_CLIENT_ID", "SPOTIFY_CLIENT_SECRET", "SPOTIFY_REFRESH_TOKEN"])
def test_required_secret_values_are_never_echoed(name):
    env = {**BASE, name: "super-sensitive-fake-value"}
    env.pop(name)
    with pytest.raises(ConfigurationError) as error:
        load_settings(env)
    assert name in str(error.value)
    assert "super-sensitive-fake-value" not in str(error.value)


def test_settings_repr_does_not_contain_credentials():
    settings = load_settings(BASE)
    rendered = repr(settings)
    assert "fake-client-id" not in rendered
    assert "fake-client-secret" not in rendered
    assert "fake-refresh-token" not in rendered


def test_blank_cache_directory_is_invalid():
    with pytest.raises(ConfigurationError, match="CACHE_DIR"):
        load_settings({**BASE, "CACHE_DIR": "  "})
