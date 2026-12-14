"""Direct Spotify OAuth refresh and Web API client."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterator, Mapping
from typing import Any, Self
from urllib.parse import urlparse

import httpx

from .config import Settings

logger = logging.getLogger(__name__)

TOKEN_URL = "https://accounts.spotify.com/api/token"
API_BASE_URL = "https://api.spotify.com/v1"


class SpotifyError(RuntimeError):
    """Base class for safe, user-facing Spotify errors."""


class SpotifyAuthenticationError(SpotifyError):
    """Raised for failed or rejected token refreshes."""


class SpotifyApiError(SpotifyError):
    """Raised for non-retryable Spotify API responses."""

    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        super().__init__(f"Spotify API request failed (HTTP {status_code}): {message}")


class SpotifyClient:
    """A synchronous API client whose HTTP transport is injectable for unit tests."""

    def __init__(
        self,
        settings: Settings,
        *,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.time,
        timeout: float = 30.0,
    ) -> None:
        self.settings = settings
        self._sleep = sleep
        self._clock = clock
        self._http = httpx.Client(transport=transport, timeout=timeout)
        self._access_token: str | None = None
        self._refresh_token = settings.refresh_token
        self._expires_at = 0.0
        self._last_request_at: float | None = None

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _refresh_access_token(self) -> None:
        try:
            response = self._http.post(
                TOKEN_URL,
                data={"grant_type": "refresh_token", "refresh_token": self._refresh_token},
                auth=(self.settings.client_id, self.settings.client_secret),
            )
        except httpx.RequestError as exc:
            raise SpotifyAuthenticationError("Could not reach Spotify's token endpoint") from exc
        if response.status_code >= 400:
            raise SpotifyAuthenticationError(
                "Spotify rejected the configured refresh token or client credentials; "
                "reauthorize the Spotify account and update the Key Vault secret"
            )
        try:
            payload = response.json()
            token = payload["access_token"]
            expires_in = int(payload["expires_in"])
        except (ValueError, KeyError, TypeError) as exc:
            raise SpotifyAuthenticationError("Spotify returned an invalid token response") from exc
        if not isinstance(token, str) or not token or expires_in <= 0:
            raise SpotifyAuthenticationError("Spotify returned an invalid token response")
        replacement = payload.get("refresh_token")
        if isinstance(replacement, str) and replacement:
            self._refresh_token = replacement
            logger.warning(
                "Spotify returned a replacement refresh token. Update the Key Vault secret "
                "before the next job execution; token value was not logged."
            )
        self._access_token = token
        self._expires_at = self._clock() + expires_in

    def _token(self, *, force_refresh: bool = False) -> str:
        if force_refresh or self._access_token is None or self._clock() >= self._expires_at - 30:
            self._refresh_access_token()
        assert self._access_token is not None
        return self._access_token

    def _pace(self) -> None:
        delay = self.settings.request_delay_ms / 1000.0
        if self._last_request_at is not None and delay > 0:
            elapsed = self._clock() - self._last_request_at
            if elapsed < delay:
                self._sleep(delay - max(0.0, elapsed))
        self._last_request_at = self._clock()

    @staticmethod
    def _retry_after(response: httpx.Response, fallback: float) -> float:
        raw = response.headers.get("Retry-After")
        if raw:
            try:
                return max(0.0, float(raw))
            except ValueError:
                pass
        return fallback

    @staticmethod
    def _safe_path(url: str) -> str:
        parsed = urlparse(url)
        return parsed.path or "/"

    def request(
        self,
        method: str,
        path_or_url: str,
        *,
        params: Mapping[str, Any] | None = None,
        json: Any = None,
    ) -> Any:
        url = path_or_url if path_or_url.startswith("https://") else f"{API_BASE_URL}{path_or_url}"
        refreshed_after_401 = False
        max_attempts = self.settings.retry_max_attempts
        for attempt in range(1, max_attempts + 1):
            token = self._token()
            self._pace()
            try:
                response = self._http.request(
                    method,
                    url,
                    params=params,
                    json=json,
                    headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
                )
            except httpx.RequestError as exc:
                if attempt >= max_attempts:
                    raise SpotifyApiError(0, "network request failed after retry limit") from exc
                self._sleep(min(2 ** (attempt - 1), 30))
                continue
            if response.status_code == 401 and not refreshed_after_401:
                self._token(force_refresh=True)
                refreshed_after_401 = True
                continue
            if response.status_code == 429 or response.status_code >= 500:
                if attempt >= max_attempts:
                    raise SpotifyApiError(response.status_code, "retry limit exceeded")
                wait = self._retry_after(response, min(2 ** (attempt - 1), 30))
                logger.warning("Spotify returned HTTP %s; retrying after %.2f seconds", response.status_code, wait)
                self._sleep(wait)
                continue
            if response.status_code >= 400:
                raise SpotifyApiError(response.status_code, f"request to {self._safe_path(url)} was rejected")
            if response.status_code == 204 or not response.content:
                return None
            try:
                return response.json()
            except ValueError as exc:
                raise SpotifyError("Spotify returned a malformed JSON response") from exc
        raise SpotifyApiError(0, "request retry limit exceeded")

    def get(self, path_or_url: str, *, params: Mapping[str, Any] | None = None) -> Any:
        return self.request("GET", path_or_url, params=params)

    def post(self, path: str, *, json: Any = None) -> Any:
        return self.request("POST", path, json=json)

    def put(self, path: str, *, json: Any = None) -> Any:
        return self.request("PUT", path, json=json)

    def pages(self, path: str, *, params: Mapping[str, Any] | None = None) -> Iterator[dict[str, Any]]:
        next_url: str | None = path
        next_params = dict(params or {})
        while next_url:
            payload = self.get(next_url, params=next_params or None)
            if not isinstance(payload, dict) or not isinstance(payload.get("items", []), list):
                raise SpotifyError(f"Malformed paginated response from {self._safe_path(next_url)}")
            yield from (item for item in payload.get("items", []) if isinstance(item, dict))
            next_url = payload.get("next")
            next_params = {}

    def current_user(self) -> dict[str, Any]:
        payload = self.get("/me")
        if not isinstance(payload, dict) or not payload.get("id"):
            raise SpotifyError("Spotify did not return a valid current-user profile")
        return payload

    def current_playlists(self) -> Iterator[dict[str, Any]]:
        return self.pages("/me/playlists", params={"limit": 50})

    def saved_tracks(self, *, offset: int, limit: int = 50) -> dict[str, Any]:
        payload = self.get("/me/tracks", params={"limit": limit, "offset": offset})
        if not isinstance(payload, dict) or not isinstance(payload.get("items", []), list):
            raise SpotifyError("Spotify returned a malformed saved-tracks page")
        return payload

    def artist(self, artist_id: str) -> dict[str, Any]:
        payload = self.get(f"/artists/{artist_id}")
        if not isinstance(payload, dict):
            raise SpotifyError("Spotify returned a malformed artist response")
        return payload

    def create_playlist(self, user_id: str, name: str) -> dict[str, Any]:
        payload = self.post(
            f"/users/{user_id}/playlists",
            json={"name": name, "public": False},
        )
        if not isinstance(payload, dict) or not payload.get("id"):
            raise SpotifyError("Spotify did not return the created playlist")
        return payload

    def replace_playlist_items(self, playlist_id: str, uris: list[str]) -> None:
        self.put(f"/playlists/{playlist_id}/items", json={"uris": uris})

    def add_playlist_items(self, playlist_id: str, uris: list[str]) -> None:
        if not uris:
            return
        if len(uris) > 40:
            raise ValueError("Spotify playlist additions are limited to 40 items per request")
        self.post(f"/playlists/{playlist_id}/items", json={"uris": uris})

    def update_playlist(self, playlist_id: str, *, public: bool, description: str) -> None:
        self.put(
            f"/playlists/{playlist_id}",
            json={"public": public, "description": description},
        )
