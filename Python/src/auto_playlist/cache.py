"""Atomic, versioned filesystem state for resumable job executions."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any


class CacheError(RuntimeError):
    """Raised when cache storage is inaccessible or invalid."""


_CACHE_VERSION = 1


def _empty_state() -> dict[str, Any]:
    return {
        "version": _CACHE_VERSION,
        "playlists": [],
        "run_active": False,
        "progress_offset": 0,
        "cleared_playlist_ids": [],
        "pending_additions": {},
        "artist_tracks": {},
        "artist_names": {},
        "genre_cache": {},
        "completed_artist_ids": [],
        "artist_in_progress": None,
    }


class FileCache:
    """Persists all operational state in a single atomically replaced JSON file."""

    def __init__(self, directory: Path):
        self.directory = Path(directory)
        self.path = self.directory / "playlist_job_state.json"
        self._state: dict[str, Any] | None = None

    def prepare(self) -> None:
        try:
            self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)
            if not self.directory.is_dir():
                raise OSError("cache path is not a directory")
            with tempfile.NamedTemporaryFile(
                prefix=".write-check-", dir=self.directory, delete=True
            ):
                pass
        except OSError as exc:
            raise CacheError(f"Cache directory is not writable: {self.directory}") from exc

    def load(self) -> dict[str, Any]:
        if not self.path.exists():
            self._state = _empty_state()
            return self._state
        try:
            state = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise CacheError(f"Cache state is unreadable or malformed: {self.path}") from exc
        if not isinstance(state, dict) or state.get("version") != _CACHE_VERSION:
            raise CacheError(f"Cache state has an unsupported format: {self.path}")
        defaults = _empty_state()
        for key, default in defaults.items():
            if key not in state:
                state[key] = default
        self._validate(state)
        self._state = state
        return state

    @staticmethod
    def _validate(state: dict[str, Any]) -> None:
        playlists = state["playlists"]
        if not isinstance(playlists, list) or any(
            not isinstance(item, dict)
            or not isinstance(item.get("id"), str)
            or not isinstance(item.get("name"), str)
            for item in playlists
        ):
            raise CacheError("Cache state field 'playlists' must contain id/name objects")
        if not isinstance(state["run_active"], bool):
            raise CacheError("Cache state field 'run_active' must be a boolean")
        offset = state["progress_offset"]
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise CacheError("Cache state field 'progress_offset' must be a non-negative integer")
        for key in ("pending_additions", "artist_tracks", "artist_names", "genre_cache"):
            if not isinstance(state[key], dict):
                raise CacheError(f"Cache state field {key!r} must be an object")
        for key in ("pending_additions", "artist_tracks"):
            if any(
                not isinstance(item_key, str)
                or not isinstance(values, list)
                or any(not isinstance(value, str) for value in values)
                for item_key, values in state[key].items()
            ):
                raise CacheError(f"Cache state field {key!r} must map strings to string lists")
        if any(
            not isinstance(artist_id, str) or not isinstance(name, str)
            for artist_id, name in state["artist_names"].items()
        ):
            raise CacheError("Cache state field 'artist_names' must map strings to strings")
        if any(
            not isinstance(artist_id, str)
            or not isinstance(genres, list)
            or any(not isinstance(genre, str) for genre in genres)
            for artist_id, genres in state["genre_cache"].items()
        ):
            raise CacheError("Cache state field 'genre_cache' must map strings to string lists")
        for key in ("cleared_playlist_ids", "completed_artist_ids"):
            if not isinstance(state[key], list) or any(not isinstance(value, str) for value in state[key]):
                raise CacheError(f"Cache state field {key!r} must be a string list")
        in_progress = state["artist_in_progress"]
        if in_progress is not None and not isinstance(in_progress, str):
            raise CacheError("Cache state field 'artist_in_progress' must be a string or null")

    def save(self) -> None:
        if self._state is None:
            raise CacheError("Cache state must be loaded before saving")
        self._validate(self._state)
        self.prepare()
        temp_name: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                prefix=".playlist-state-",
                suffix=".tmp",
                dir=self.directory,
                delete=False,
            ) as handle:
                temp_name = handle.name
                json.dump(self._state, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp_name, self.path)
            temp_name = None
            try:
                directory_fd = os.open(self.directory, os.O_RDONLY)
                try:
                    os.fsync(directory_fd)
                finally:
                    os.close(directory_fd)
            except OSError:
                # Some mounted filesystems do not support fsync on directories.
                pass
        except (OSError, TypeError, ValueError) as exc:
            raise CacheError(f"Unable to save cache state in {self.directory}") from exc
        finally:
            if temp_name is not None:
                try:
                    os.unlink(temp_name)
                except OSError:
                    pass

    def finish_successfully(self) -> None:
        if self._state is None:
            raise CacheError("Cache state must be loaded before cleanup")
        self._state.update(
            run_active=False,
            progress_offset=0,
            cleared_playlist_ids=[],
            pending_additions={},
            artist_tracks={},
            artist_names={},
            genre_cache={},
            completed_artist_ids=[],
            artist_in_progress=None,
        )
        self.save()
