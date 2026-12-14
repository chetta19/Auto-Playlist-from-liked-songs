"""Playlist generation workflow built on injectable Spotify and cache boundaries."""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from typing import Any, Protocol

from .config import Settings
from .grouping import PLAYLIST_PREFIX, base_playlist_names, genre_playlist_names

logger = logging.getLogger(__name__)

BATCH_SIZE = 40
PAGE_SIZE = 50


class SpotifyPort(Protocol):
    """Small API surface required by playlist generation."""

    def current_user(self) -> dict[str, Any]: ...
    def current_playlists(self) -> Iterator[dict[str, Any]]: ...
    def saved_tracks(self, *, offset: int, limit: int = 50) -> dict[str, Any]: ...
    def artist(self, artist_id: str) -> dict[str, Any]: ...
    def create_playlist(self, user_id: str, name: str) -> dict[str, Any]: ...
    def replace_playlist_items(self, playlist_id: str, uris: list[str]) -> None: ...
    def add_playlist_items(self, playlist_id: str, uris: list[str]) -> None: ...
    def update_playlist(self, playlist_id: str, *, public: bool, description: str) -> None: ...


class CachePort(Protocol):
    def prepare(self) -> None: ...
    def load(self) -> dict[str, Any]: ...
    def save(self) -> None: ...
    def finish_successfully(self) -> None: ...


class PlaylistGenerator:
    def __init__(
        self,
        settings: Settings,
        spotify: SpotifyPort,
        cache: CachePort,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.settings = settings
        self.spotify = spotify
        self.cache = cache
        self._now = now

    def run(self) -> None:
        self.cache.prepare()
        state = self.cache.load()
        user = self.spotify.current_user()
        user_id = str(user["id"])
        display_name = str(user.get("display_name") or user_id)

        playlists = [
            item for item in self.spotify.current_playlists()
            if isinstance(item.get("name"), str)
            and item["name"].startswith(PLAYLIST_PREFIX)
            and item.get("id")
        ]
        state["playlists"] = [
            {"id": str(item["id"]), "name": str(item["name"])} for item in playlists
        ]
        self.cache.save()
        playlist_by_name = {entry["name"]: entry["id"] for entry in state["playlists"]}
        playlist_by_id = {entry["id"]: entry["name"] for entry in state["playlists"]}

        if not state["run_active"]:
            state.update(
                run_active=True,
                progress_offset=0,
                cleared_playlist_ids=[],
                pending_additions={},
                artist_tracks={},
                artist_names={},
                genre_cache={},
                completed_artist_ids=[],
                artist_in_progress=None,
            )
            self.cache.save()

        self._clear_existing_playlists(playlists, state)
        self._flush_pending(state)

        offset = int(state["progress_offset"])
        total = 0
        while True:
            page = self.spotify.saved_tracks(offset=offset, limit=PAGE_SIZE)
            items = page.get("items", [])
            if not items:
                break
            total = int(page.get("total") or total or 0)
            for saved_track in items:
                track = saved_track.get("track") or {}
                uri = track.get("uri")
                if isinstance(uri, str) and uri:
                    names = base_playlist_names(
                        saved_track,
                        display_name,
                        self.settings,
                        now=self._now(),
                    )
                    artists = track.get("artists") or []
                    if self.settings.playlist_by_genre and artists:
                        primary = artists[0]
                        artist_id = primary.get("id")
                        if artist_id:
                            genres = self._genres(str(artist_id), state)
                            names.extend(genre_playlist_names(genres, enabled=True))
                    for artist in artists:
                        artist_id = artist.get("id")
                        if not artist_id:
                            continue
                        artist_id = str(artist_id)
                        state["artist_names"].setdefault(artist_id, str(artist.get("name") or artist_id))
                        if self.settings.playlist_by_artist:
                            state["artist_tracks"].setdefault(artist_id, []).append(uri)
                    for name in dict.fromkeys(names):
                        playlist_id = self._get_or_create_playlist(
                            name, user_id, state, playlist_by_name, playlist_by_id
                        )
                        state["pending_additions"].setdefault(playlist_id, []).append(uri)

                offset += 1
                state["progress_offset"] = offset
                self.cache.save()
                self._flush_ready_batches(state)
                logger.info("Processed liked tracks %s/%s", offset, total or "?")
            if len(items) < PAGE_SIZE:
                break
        self._flush_pending(state)
        if self.settings.playlist_by_artist:
            self._create_artist_playlists(user_id, state, playlist_by_name, playlist_by_id)
        self._flush_pending(state)

        for entry in list(state["playlists"]):
            if not str(entry["name"]).startswith(PLAYLIST_PREFIX):
                continue
            description = (
                f"Updated on {self._now().astimezone(UTC).isoformat()} using "
                "https://github.com/chetta19/Auto-Playlist-from-liked-songs"
            )
            self.spotify.update_playlist(str(entry["id"]), public=True, description=description)
            logger.info("Finalized managed playlist %s", entry["name"])

        self.cache.finish_successfully()
        logger.info("Playlist generation completed successfully")

    def _clear_existing_playlists(self, playlists: list[dict[str, Any]], state: dict[str, Any]) -> None:
        cleared = set(state["cleared_playlist_ids"])
        for playlist in playlists:
            playlist_id = str(playlist["id"])
            if playlist_id in cleared:
                continue
            self.spotify.replace_playlist_items(playlist_id, [])
            state["cleared_playlist_ids"].append(playlist_id)
            self.cache.save()
            logger.info("Cleared managed playlist %s", playlist.get("name", playlist_id))

    def _genres(self, artist_id: str, state: dict[str, Any]) -> list[str]:
        if artist_id not in state["genre_cache"]:
            artist = self.spotify.artist(artist_id)
            genres = artist.get("genres") or []
            state["genre_cache"][artist_id] = [g for g in genres if isinstance(g, str)]
            self.cache.save()
        return list(state["genre_cache"][artist_id])

    def _get_or_create_playlist(
        self,
        name: str,
        user_id: str,
        state: dict[str, Any],
        playlist_by_name: dict[str, str],
        playlist_by_id: dict[str, str],
    ) -> str:
        playlist_id = playlist_by_name.get(name)
        if playlist_id:
            return playlist_id
        created = self.spotify.create_playlist(user_id, name)
        playlist_id = str(created["id"])
        playlist_by_name[name] = playlist_id
        playlist_by_id[playlist_id] = name
        state["playlists"].append({"id": playlist_id, "name": name})
        # Newly created playlists are empty; remember that they are already clear
        # so a resumed job does not erase additions made before interruption.
        state["cleared_playlist_ids"].append(playlist_id)
        self.cache.save()
        logger.info("Created managed playlist %s", name)
        return playlist_id

    def _flush_ready_batches(self, state: dict[str, Any]) -> None:
        for playlist_id, uris in list(state["pending_additions"].items()):
            while len(uris) >= BATCH_SIZE:
                batch = uris[:BATCH_SIZE]
                self.spotify.add_playlist_items(playlist_id, batch)
                del uris[:BATCH_SIZE]
                if not uris:
                    state["pending_additions"].pop(playlist_id, None)
                self.cache.save()
                logger.info("Added %s tracks to playlist %s", len(batch), playlist_id)

    def _flush_pending(self, state: dict[str, Any]) -> None:
        for playlist_id, uris in list(state["pending_additions"].items()):
            while uris:
                batch = uris[:BATCH_SIZE]
                self.spotify.add_playlist_items(playlist_id, batch)
                del uris[: len(batch)]
                if not uris:
                    state["pending_additions"].pop(playlist_id, None)
                self.cache.save()
                logger.info("Added %s tracks to playlist %s", len(batch), playlist_id)

    def _create_artist_playlists(
        self,
        user_id: str,
        state: dict[str, Any],
        playlist_by_name: dict[str, str],
        playlist_by_id: dict[str, str],
    ) -> None:
        completed = set(state["completed_artist_ids"])
        in_progress = state.get("artist_in_progress")
        if isinstance(in_progress, str):
            # Pending items were persisted before this marker. Flush them without
            # re-queueing the artist's full list after a restart.
            self._flush_pending(state)
            if in_progress not in completed:
                state["completed_artist_ids"].append(in_progress)
            state["artist_in_progress"] = None
            self.cache.save()
            completed.add(in_progress)

        artists = list(state["artist_tracks"].items())
        for index, (artist_id, uris) in enumerate(artists, start=1):
            if artist_id in completed or len(uris) < self.settings.artist_min_likes:
                continue
            artist_name = state["artist_names"].get(artist_id, artist_id)
            playlist_name = f"{PLAYLIST_PREFIX}for artist - {artist_name}"
            playlist_id = self._get_or_create_playlist(
                playlist_name, user_id, state, playlist_by_name, playlist_by_id
            )
            state["pending_additions"].setdefault(playlist_id, []).extend(uris)
            state["artist_in_progress"] = artist_id
            self.cache.save()
            self._flush_pending(state)
            state["completed_artist_ids"].append(artist_id)
            state["artist_in_progress"] = None
            self.cache.save()
            logger.info("Processed artist playlist %s (%s/%s)", artist_name, index, len(artists))

