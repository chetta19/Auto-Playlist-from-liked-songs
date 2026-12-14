from __future__ import annotations

from datetime import UTC, datetime

import pytest

from auto_playlist.cache import FileCache
from auto_playlist.generator import PlaylistGenerator


class FakeSpotify:
    def __init__(self, tracks=None, playlists=None, genres=None, fail_first_add=False):
        self.tracks = list(tracks or [])
        self.playlists = list(playlists or [])
        self.genres = genres or {}
        self.fail_first_add = fail_first_add
        self.clear_calls = []
        self.add_calls = []
        self.create_calls = []
        self.update_calls = []
        self.artist_calls = []

    def current_user(self):
        return {"id": "user-1", "display_name": "Tester"}

    def current_playlists(self):
        return iter(list(self.playlists))

    def saved_tracks(self, *, offset, limit):
        page = self.tracks[offset:offset + limit]
        return {"items": page, "total": len(self.tracks), "next": None}

    def replace_playlist_items(self, playlist_id, uris):
        assert uris == []
        self.clear_calls.append(playlist_id)

    def artist(self, artist_id):
        self.artist_calls.append(artist_id)
        return {"id": artist_id, "genres": self.genres.get(artist_id, [])}

    def create_playlist(self, user_id, name):
        assert user_id == "user-1"
        self.create_calls.append(name)
        playlist = {"id": f"p{len(self.playlists) + 1}", "name": name}
        self.playlists.append(playlist)
        return playlist

    def add_playlist_items(self, playlist_id, uris):
        if self.fail_first_add:
            self.fail_first_add = False
            raise RuntimeError("injected API write failure")
        self.add_calls.append((playlist_id, list(uris)))

    def update_playlist(self, playlist_id, *, public, description):
        self.update_calls.append((playlist_id, public, description))


def track(number, *, year="2020", artists=None, added_at="2020-01-01T00:00:00Z"):
    return {
        "added_at": added_at,
        "track": {
            "uri": f"spotify:track:{number}",
            "name": f"Song {number}",
            "album": {"release_date": year},
            "artists": list(artists or []),
        },
    }


def run_generator(settings, spotify, tmp_path, *, now=None):
    cache = FileCache(tmp_path)
    generator = PlaylistGenerator(
        settings,
        spotify,
        cache,
        now=now or (lambda: datetime(2025, 1, 1, tzinfo=UTC)),
    )
    generator.run()
    return cache


def test_only_managed_playlists_are_cleared_and_updated(settings, tmp_path):
    spotify = FakeSpotify(
        tracks=[track("1")],
        playlists=[
            {"id": "managed", "name": "Liked Songs - 2020s", "tracks": {"total": 1}},
            {"id": "other", "name": "Weekend Mix", "tracks": {"total": 12}},
        ],
    )
    settings = settings.__class__(**{**settings.__dict__, "playlist_by_year": False, "playlist_by_genre": False, "playlist_by_artist": False})
    run_generator(settings, spotify, tmp_path)
    assert spotify.clear_calls == ["managed"]
    assert all(call[0] != "other" for call in spotify.update_calls)
    assert all(not name.startswith("Weekend") for name in spotify.create_calls)


def test_batches_are_bounded_at_forty(settings, tmp_path):
    tracks = [track(str(i)) for i in range(41)]
    settings = settings.__class__(
        **{
            **settings.__dict__,
            "playlist_by_year": False,
            "playlist_by_genre": False,
            "playlist_by_artist": False,
        }
    )
    spotify = FakeSpotify(tracks=tracks)
    run_generator(settings, spotify, tmp_path)
    assert spotify.create_calls == ["Liked Songs - 2020s", "Liked Songs - Tester"]
    assert sorted(len(batch) for _, batch in spotify.add_calls) == [1, 1, 40, 40]
    assert sum(len(batch) for _, batch in spotify.add_calls) == 82


def test_genre_matching_and_artist_threshold(settings, tmp_path):
    artists = [{"id": "artist-1", "name": "The Testers"}]
    tracks = [track("a", artists=artists), track("b", artists=artists)]
    settings = settings.__class__(
        **{
            **settings.__dict__,
            "playlist_by_year": False,
            "playlist_by_genre": True,
            "playlist_by_artist": True,
            "artist_min_likes": 2,
        }
    )
    spotify = FakeSpotify(tracks=tracks, genres={"artist-1": ["alternative metal", "rock"]})
    run_generator(settings, spotify, tmp_path)
    assert "Liked Songs -  Metal" in spotify.create_calls
    assert "Liked Songs -  Rock" in spotify.create_calls
    assert "Liked Songs -for artist - The Testers" not in spotify.create_calls
    assert "Liked Songs - for artist - The Testers" in spotify.create_calls
    artist_playlist_id = next(
        playlist_id for playlist_id, items in spotify.add_calls
        if len(items) == 2
    )
    assert artist_playlist_id


def test_album_metadata_does_not_create_discovery_playlists(settings, tmp_path):
    one = track("album-track")
    one["track"]["album"].update({"id": "fake-album", "name": "Fixture Album"})
    settings = settings.__class__(
        **{
            **settings.__dict__,
            "playlist_by_year": False,
            "playlist_by_genre": False,
            "playlist_by_artist": False,
        }
    )
    spotify = FakeSpotify(tracks=[one])
    run_generator(settings, spotify, tmp_path)
    assert not any("Discover" in name or "Album" in name for name in spotify.create_calls)
    assert not hasattr(spotify, "album")


def test_artist_threshold_skips_under_threshold(settings, tmp_path):
    artists = [{"id": "artist-1", "name": "The Testers"}]
    settings = settings.__class__(
        **{
            **settings.__dict__,
            "playlist_by_year": False,
            "playlist_by_genre": False,
            "playlist_by_artist": True,
            "artist_min_likes": 2,
        }
    )
    spotify = FakeSpotify(tracks=[track("only-one", artists=artists)])
    run_generator(settings, spotify, tmp_path)
    assert not any("for artist" in name for name in spotify.create_calls)


def test_failed_addition_resumes_without_clearing_again(settings, tmp_path):
    tracks = [track("resume")]
    settings = settings.__class__(
        **{
            **settings.__dict__,
            "playlist_by_year": False,
            "playlist_by_genre": False,
            "playlist_by_artist": False,
        }
    )
    spotify = FakeSpotify(
        tracks=tracks,
        playlists=[{"id": "managed", "name": "Liked Songs - 2020s"}],
        fail_first_add=True,
    )
    first_cache = FileCache(tmp_path)
    first_generator = PlaylistGenerator(settings, spotify, first_cache)
    with pytest.raises(RuntimeError, match="injected"):
        first_generator.run()
    state = FileCache(tmp_path).load()
    assert state["run_active"] is True
    assert state["progress_offset"] == 1
    assert state["pending_additions"]
    clear_count = len(spotify.clear_calls)

    second_generator = PlaylistGenerator(settings, spotify, FileCache(tmp_path))
    second_generator.run()
    assert len(spotify.clear_calls) == clear_count
    assert sum(len(batch) for _, batch in spotify.add_calls) == 2
    assert all(sum(len(batch) for pid, batch in spotify.add_calls if pid == playlist_id) == 1
               for playlist_id in {pid for pid, _ in spotify.add_calls})
    final_state = FileCache(tmp_path).load()
    assert final_state["run_active"] is False
    assert final_state["progress_offset"] == 0
    assert final_state["pending_additions"] == {}


def test_success_updates_public_description_and_keeps_playlist_cache(settings, tmp_path):
    spotify = FakeSpotify(tracks=[track("1")])
    run_generator(settings, spotify, tmp_path)
    assert spotify.update_calls
    assert all(public for _, public, _ in spotify.update_calls)
    assert all("Updated on" in description for _, _, description in spotify.update_calls)
    state = FileCache(tmp_path).load()
    assert state["playlists"]
    assert state["run_active"] is False
