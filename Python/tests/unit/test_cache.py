import json

import pytest

from auto_playlist.cache import CacheError, FileCache


def test_missing_cache_starts_with_empty_state_and_persists(tmp_path):
    cache = FileCache(tmp_path)
    cache.prepare()
    state = cache.load()
    assert state["progress_offset"] == 0
    assert state["run_active"] is False
    state["run_active"] = True
    state["progress_offset"] = 4
    state["pending_additions"]["playlist-1"] = ["spotify:track:fake"]
    cache.save()

    restored = FileCache(tmp_path).load()
    assert restored["run_active"] is True
    assert restored["progress_offset"] == 4
    assert restored["pending_additions"]["playlist-1"] == ["spotify:track:fake"]


def test_success_cleanup_keeps_playlist_index_but_removes_transient_state(tmp_path):
    cache = FileCache(tmp_path)
    state = cache.load()
    state["playlists"] = [{"id": "p1", "name": "Liked Songs - 2020s"}]
    state["progress_offset"] = 9
    state["run_active"] = True
    state["artist_tracks"] = {"a1": ["spotify:track:x"]}
    cache.finish_successfully()
    restored = FileCache(tmp_path).load()
    assert restored["playlists"] == [{"id": "p1", "name": "Liked Songs - 2020s"}]
    assert restored["progress_offset"] == 0
    assert restored["run_active"] is False
    assert restored["artist_tracks"] == {}


def test_corrupt_cache_fails_instead_of_becoming_empty(tmp_path):
    path = tmp_path / "playlist_job_state.json"
    path.write_text("{broken", encoding="utf-8")
    with pytest.raises(CacheError, match="malformed"):
        FileCache(tmp_path).load()


def test_unsupported_schema_fails(tmp_path):
    (tmp_path / "playlist_job_state.json").write_text(json.dumps({"version": 100}))
    with pytest.raises(CacheError, match="unsupported format"):
        FileCache(tmp_path).load()


def test_invalid_cache_fields_fail_validation(tmp_path):
    (tmp_path / "playlist_job_state.json").write_text(
        json.dumps({"version": 1, "progress_offset": -1})
    )
    with pytest.raises(CacheError, match="progress_offset"):
        FileCache(tmp_path).load()


def test_atomic_replace_failure_keeps_previous_state_and_cleans_temporary_file(tmp_path, monkeypatch):
    cache = FileCache(tmp_path)
    state = cache.load()
    state["progress_offset"] = 1
    cache.save()
    original = cache.path.read_text(encoding="utf-8")
    state["progress_offset"] = 2

    def fail_replace(_source, _destination):
        raise OSError("injected replace failure")

    monkeypatch.setattr("auto_playlist.cache.os.replace", fail_replace)
    with pytest.raises(CacheError, match="Unable to save"):
        cache.save()
    assert cache.path.read_text(encoding="utf-8") == original
    assert not list(tmp_path.glob(".playlist-state-*.tmp"))


def test_prepare_creates_directory_and_writable_probe(tmp_path):
    path = tmp_path / "nested" / "cache"
    FileCache(path).prepare()
    assert path.is_dir()
    assert list(path.iterdir()) == []


def test_saved_cache_does_not_contain_token_values(tmp_path):
    cache = FileCache(tmp_path)
    state = cache.load()
    state["playlists"] = [{"id": "p1", "name": "Liked Songs - test"}]
    cache.save()
    contents = cache.path.read_text(encoding="utf-8")
    assert "fake-refresh-token" not in contents
    assert "access_token" not in contents
