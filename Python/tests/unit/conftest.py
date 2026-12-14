from __future__ import annotations

import socket

import pytest

from auto_playlist.config import Settings


@pytest.fixture(autouse=True)
def block_network(monkeypatch):
    """Unit tests must never fall back to a real network connection."""
    def forbidden_connect(_socket, address):
        raise AssertionError(f"unit test attempted network access to {address!r}")

    monkeypatch.setattr(socket.socket, "connect", forbidden_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", forbidden_connect)


@pytest.fixture
def settings(tmp_path):
    return Settings(
        client_id="fake-client-id",
        client_secret="fake-client-secret",
        refresh_token="fake-refresh-token",
        cache_dir=tmp_path,
        playlist_by_year=True,
        playlist_by_genre=True,
        playlist_by_artist=True,
        artist_min_likes=2,
        request_delay_ms=0,
        retry_max_attempts=3,
    )
