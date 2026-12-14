from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from auto_playlist.auth_setup import (
    DEFAULT_REDIRECT_URI,
    LocalAuthorizationError,
    build_authorization_url,
    exchange_authorization_code,
    parse_callback,
    save_refresh_token,
    validate_redirect_uri,
)
from auto_playlist.spotify import TOKEN_URL


def test_redirect_uri_requires_registered_loopback_uri():
    assert validate_redirect_uri(DEFAULT_REDIRECT_URI) == ("127.0.0.1", 5000, "/callback")
    for invalid in (
        "https://example.com/callback",
        "http://0.0.0.0:5000/callback",
        "http://127.0.0.1/callback",
        "http://127.0.0.1:5000/callback?unsafe=1",
        "http://127.0.0.1:not-a-port/callback",
    ):
        with pytest.raises(LocalAuthorizationError):
            validate_redirect_uri(invalid)


def test_callback_requires_matching_state_and_never_logs_code():
    result = parse_callback(
        "/callback?code=private-one-time-code&state=expected-state",
        "expected-state",
        "/callback",
    )
    assert result == {"code": "private-one-time-code"}
    assert parse_callback(
        "/callback?code=private-one-time-code&state=wrong-state",
        "expected-state",
        "/callback",
    ) == {"error": "state validation failed"}
    assert parse_callback(
        "/not-callback?code=private-one-time-code&state=expected-state",
        "expected-state",
        "/callback",
    ) == {"error": "unexpected callback path"}


def test_authorization_url_uses_scopes_redirect_and_state():
    url = build_authorization_url("fake-client-id", DEFAULT_REDIRECT_URI, "state-value")
    query = parse_qs(urlsplit(url).query)
    assert query["client_id"] == ["fake-client-id"]
    assert query["redirect_uri"] == [DEFAULT_REDIRECT_URI]
    assert query["response_type"] == ["code"]
    assert query["state"] == ["state-value"]
    assert "user-library-read" in query["scope"][0]
    assert "playlist-modify-private" in query["scope"][0]


def test_authorization_code_exchange_returns_only_refresh_token():
    requests = []

    def handler(request):
        requests.append(request)
        assert request.url == httpx.URL(TOKEN_URL)
        assert b"grant_type=authorization_code" in request.content
        assert b"code=fake-one-time-code" in request.content
        return httpx.Response(
            200,
            json={"access_token": "fake-access", "refresh_token": "fake-refresh", "expires_in": 3600},
            request=request,
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        token = exchange_authorization_code(
            client_id="fake-client-id",
            client_secret="fake-client-secret",
            code="fake-one-time-code",
            redirect_uri=DEFAULT_REDIRECT_URI,
            client=client,
        )
    assert token == "fake-refresh"
    assert len(requests) == 1


def test_exchange_failure_does_not_echo_response_body():
    def handler(request):
        return httpx.Response(400, json={"error_description": "private fake code"}, request=request)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client, pytest.raises(
        LocalAuthorizationError
    ) as error:
        exchange_authorization_code(
            client_id="fake-client-id",
            client_secret="fake-client-secret",
            code="fake-code",
            redirect_uri=DEFAULT_REDIRECT_URI,
            client=client,
        )
    assert "private fake code" not in str(error.value)


def test_refresh_token_file_is_owner_only_and_not_printed(tmp_path):
    output = save_refresh_token("fake-refresh-token", tmp_path / "private" / "token")
    assert output.read_text() == "fake-refresh-token\n"
    assert output.stat().st_mode & 0o777 == 0o600
    assert "fake-refresh-token" not in str(output)
