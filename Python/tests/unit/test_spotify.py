from __future__ import annotations

import base64
import json
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import pytest

from auto_playlist.spotify import (
    TOKEN_URL,
    SpotifyApiError,
    SpotifyAuthenticationError,
    SpotifyClient,
)

FIXTURE_DIR = Path(__file__).parents[1] / "fixtures" / "spotify"


def fixture_payload(name):
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


def response(request, payload, status=200, headers=None):
    return httpx.Response(status, json=payload, headers=headers or {}, request=request)


def test_refresh_token_grant_and_authenticated_profile(settings):
    requests = []

    def handler(request):
        requests.append(request)
        if request.url == httpx.URL(TOKEN_URL):
            assert request.headers["Authorization"] == "Basic " + base64.b64encode(
                b"fake-client-id:fake-client-secret"
            ).decode()
            assert parse_qs(request.content.decode()) == {
                "grant_type": ["refresh_token"],
                "refresh_token": ["fake-refresh-token"],
            }
            return response(request, fixture_payload("token-success.json"))
        assert request.headers["Authorization"] == "Bearer fake-access-token"
        return response(request, fixture_payload("profile.json"))

    with SpotifyClient(settings, transport=httpx.MockTransport(handler)) as client:
        profile = client.current_user()
    assert profile["id"] == "fake-user-id"
    assert len(requests) == 2


def test_rejected_refresh_token_has_actionable_safe_error(settings):
    def handler(request):
        return response(request, fixture_payload("token-invalid.json"), 400)

    with SpotifyClient(settings, transport=httpx.MockTransport(handler)) as client, pytest.raises(
        SpotifyAuthenticationError
    ) as error:
        client.current_user()
    text = str(error.value)
    assert "reauthorize" in text
    assert "fake-refresh-token" not in text
    assert "fake authorization failure" not in text


def test_access_token_is_refreshed_after_expiry(settings):
    token_count = 0
    current_time = [1000.0]

    def handler(request):
        nonlocal token_count
        if request.url == httpx.URL(TOKEN_URL):
            token_count += 1
            return response(request, {"access_token": f"fake-access-{token_count}", "expires_in": 60})
        return response(request, {"id": "user-1"})

    with SpotifyClient(
        settings,
        transport=httpx.MockTransport(handler),
        clock=lambda: current_time[0],
    ) as client:
        client.current_user()
        current_time[0] += 60
        client.current_user()
    assert token_count == 2


def test_401_refreshes_access_token_and_retries_once(settings):
    token_count = 0
    api_count = 0

    def handler(request):
        nonlocal token_count, api_count
        if request.url == httpx.URL(TOKEN_URL):
            token_count += 1
            return response(request, {"access_token": f"fake-access-{token_count}", "expires_in": 3600})
        api_count += 1
        if api_count == 1:
            return response(request, {"error": "expired"}, 401)
        assert request.headers["Authorization"] == "Bearer fake-access-2"
        return response(request, {"id": "user-1"})

    with SpotifyClient(settings, transport=httpx.MockTransport(handler)) as client:
        assert client.current_user()["id"] == "user-1"
    assert token_count == 2
    assert api_count == 2


def test_optional_replacement_refresh_token_is_only_in_memory(settings, caplog):
    token_count = 0

    def handler(request):
        nonlocal token_count
        if request.url == httpx.URL(TOKEN_URL):
            token_count += 1
            return response(
                request,
                {
                    "access_token": f"fake-access-{token_count}",
                    "expires_in": 3600,
                    "refresh_token": "rotated-fake-refresh",
                },
            )
        return response(request, {"id": "user-1"})

    with SpotifyClient(settings, transport=httpx.MockTransport(handler)) as client:
        client.current_user()
        client._expires_at = 0
        client.current_user()
        assert client._refresh_token == "rotated-fake-refresh"
    assert "rotated-fake-refresh" not in caplog.text
    assert "Update the Key Vault secret" in caplog.text


def test_429_retries_after_server_delay(settings):
    attempts = 0
    waits = []

    def handler(request):
        nonlocal attempts
        if request.url == httpx.URL(TOKEN_URL):
            return response(request, {"access_token": "fake-access", "expires_in": 3600})
        attempts += 1
        if attempts == 1:
            return response(request, fixture_payload("rate-limit.json"), 429, {"Retry-After": "0.25"})
        return response(request, {"id": "user-1"})

    with SpotifyClient(settings, transport=httpx.MockTransport(handler), sleep=waits.append) as client:
        assert client.current_user()["id"] == "user-1"
    assert attempts == 2
    assert waits == [0.25]


def test_retry_limit_is_enforced(settings):
    def handler(request):
        if request.url == httpx.URL(TOKEN_URL):
            return response(request, {"access_token": "fake-access", "expires_in": 3600})
        return response(request, fixture_payload("server-error.json"), 503)

    with SpotifyClient(
        settings, transport=httpx.MockTransport(handler), sleep=lambda _: None
    ) as client, pytest.raises(SpotifyApiError, match="retry limit"):
        client.current_user()


def test_playlist_creation_uses_mocked_response_fixture(settings):
    def handler(request):
        if request.url == httpx.URL(TOKEN_URL):
            return response(request, fixture_payload("token-success.json"))
        assert request.method == "POST"
        assert request.url.path == "/v1/users/user-1/playlists"
        assert json.loads(request.read()) == {"name": "Liked Songs - Fixture", "public": False}
        return response(request, fixture_payload("playlist-created.json"))

    with SpotifyClient(settings, transport=httpx.MockTransport(handler)) as client:
        playlist = client.create_playlist("user-1", "Liked Songs - Fixture")
    assert playlist["id"] == "fake-created-playlist"


def test_playlist_mutation_endpoints_use_bounded_json_payloads(settings):
    recorded = []

    def handler(request):
        if request.url == httpx.URL(TOKEN_URL):
            return response(request, fixture_payload("token-success.json"))
        recorded.append(request)
        return httpx.Response(204, request=request)

    with SpotifyClient(settings, transport=httpx.MockTransport(handler)) as client:
        client.replace_playlist_items("playlist-1", [])
        client.add_playlist_items("playlist-1", ["spotify:track:fake-1", "spotify:track:fake-2"])
        client.update_playlist("playlist-1", public=True, description="safe description")
        with pytest.raises(ValueError, match="limited to 40"):
            client.add_playlist_items("playlist-1", [f"spotify:track:{i}" for i in range(41)])

    assert [(request.method, request.url.path) for request in recorded] == [
        ("PUT", "/v1/playlists/playlist-1/items"),
        ("POST", "/v1/playlists/playlist-1/items"),
        ("PUT", "/v1/playlists/playlist-1"),
    ]
    assert json.loads(recorded[0].read()) == {"uris": []}
    assert json.loads(recorded[1].read()) == {
        "uris": ["spotify:track:fake-1", "spotify:track:fake-2"]
    }
    assert json.loads(recorded[2].read()) == {
        "public": True,
        "description": "safe description",
    }


def test_playlist_artist_and_saved_track_fixtures(settings):
    def handler(request):
        if request.url == httpx.URL(TOKEN_URL):
            return response(request, fixture_payload("token-success.json"))
        if request.url.path == "/v1/me/playlists":
            return response(request, fixture_payload("managed-playlists-page.json"))
        if request.url.path == "/v1/artists/fake-artist-id":
            return response(request, fixture_payload("artist-genres.json"))
        if request.url.path == "/v1/me/tracks":
            return response(request, fixture_payload("tracks-page.json"))
        return response(request, {}, 404)

    with SpotifyClient(settings, transport=httpx.MockTransport(handler)) as client:
        playlists = list(client.current_playlists())
        artist = client.artist("fake-artist-id")
        track_page = client.saved_tracks(offset=0)
    assert [item["id"] for item in playlists] == [
        "fake-managed-playlist", "fake-unmanaged-playlist"
    ]
    assert artist["genres"] == ["alternative metal", "indie rock"]
    assert track_page["items"] == []


def test_pagination_uses_next_url(settings):
    paths = []

    def handler(request):
        if request.url == httpx.URL(TOKEN_URL):
            return response(request, {"access_token": "fake-access", "expires_in": 3600})
        paths.append(str(request.url))
        if request.url.params.get("offset") == "0":
            return response(
                request,
                {
                    "items": [{"id": "one"}],
                    "next": "https://api.spotify.com/v1/me/playlists?limit=50&offset=50",
                },
            )
        return response(request, {"items": [{"id": "two"}], "next": None})

    with SpotifyClient(settings, transport=httpx.MockTransport(handler)) as client:
        items = list(client.pages("/me/playlists", params={"limit": 50, "offset": 0}))
    assert [item["id"] for item in items] == ["one", "two"]
    assert len(paths) == 2
    assert "offset=50" in paths[1]


def test_non_retryable_error_does_not_expose_response_body(settings):
    def handler(request):
        if request.url == httpx.URL(TOKEN_URL):
            return response(request, {"access_token": "fake-access", "expires_in": 3600})
        return response(request, {"message": "fake-private-response"}, 403)

    with SpotifyClient(settings, transport=httpx.MockTransport(handler)) as client, pytest.raises(
        SpotifyApiError
    ) as error:
        client.current_user()
    assert "fake-private-response" not in str(error.value)
