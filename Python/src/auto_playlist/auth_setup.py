"""One-time local Spotify authorization-code setup helper."""

from __future__ import annotations

import argparse
import http.server
import os
import secrets
import tempfile
import threading
import webbrowser
from collections.abc import Callable
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx

from .spotify import TOKEN_URL

SCOPES = (
    "user-read-email",
    "user-read-private",
    "playlist-read-private",
    "user-library-read",
    "playlist-modify-private",
    "playlist-modify-public",
)
DEFAULT_REDIRECT_URI = "http://127.0.0.1:5000/callback"
DEFAULT_TOKEN_PATH = Path.home() / ".config" / "auto-playlist" / "spotify-refresh-token"


class LocalAuthorizationError(RuntimeError):
    """Raised if local Spotify authorization cannot be completed safely."""


def validate_redirect_uri(uri: str) -> tuple[str, int, str]:
    parsed = urlsplit(uri)
    try:
        port = parsed.port
    except ValueError as exc:
        raise LocalAuthorizationError("Redirect URI contains an invalid port") from exc
    if (
        parsed.scheme != "http"
        or parsed.hostname != "127.0.0.1"
        or port is None
        or not parsed.path
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise LocalAuthorizationError(
            "Redirect URI must be an exact loopback URL such as "
            "http://127.0.0.1:5000/callback; register the same URI in Spotify settings"
        )
    return parsed.hostname, port, parsed.path


def build_authorization_url(client_id: str, redirect_uri: str, state: str) -> str:
    query = urlencode(
        {
            "client_id": client_id,
            "response_type": "code",
            "redirect_uri": redirect_uri,
            "scope": " ".join(SCOPES),
            "state": state,
        }
    )
    return f"https://accounts.spotify.com/authorize?{query}"


def exchange_authorization_code(
    *,
    client_id: str,
    client_secret: str,
    code: str,
    redirect_uri: str,
    client: httpx.Client | None = None,
) -> str:
    """Exchange a one-time code and return only the refresh token."""
    owns_client = client is None
    http = client or httpx.Client(timeout=30.0)
    try:
        response = http.post(
            TOKEN_URL,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": redirect_uri,
            },
            auth=(client_id, client_secret),
        )
    except httpx.RequestError as exc:
        raise LocalAuthorizationError("Could not reach Spotify's token endpoint") from exc
    finally:
        if owns_client:
            http.close()
    if response.status_code >= 400:
        raise LocalAuthorizationError(
            "Spotify rejected the authorization code; confirm the registered redirect URI and retry"
        )
    try:
        payload = response.json()
        token = payload["refresh_token"]
    except (ValueError, KeyError, TypeError) as exc:
        raise LocalAuthorizationError("Spotify did not return a refresh token") from exc
    if not isinstance(token, str) or not token:
        raise LocalAuthorizationError("Spotify did not return a refresh token")
    return token


def save_refresh_token(token: str, output: Path = DEFAULT_TOKEN_PATH) -> Path:
    """Write the token to a user-only file without printing it."""
    output = output.expanduser()
    output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(output.parent, 0o700)
    except OSError:
        pass
    temp_name: str | None = None
    try:
        fd, temp_name = tempfile.mkstemp(prefix=".refresh-token-", dir=output.parent)
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(token)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, output)
        temp_name = None
        os.chmod(output, 0o600)
    except OSError as exc:
        raise LocalAuthorizationError("Could not write the refresh token to the requested file") from exc
    finally:
        if temp_name:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
    return output


def run_local_authorization(
    client_id: str,
    client_secret: str,
    *,
    redirect_uri: str = DEFAULT_REDIRECT_URI,
    output: Path = DEFAULT_TOKEN_PATH,
    browser_open: Callable[[str], bool] = webbrowser.open,
    http_client: httpx.Client | None = None,
    timeout: int = 300,
) -> Path:
    host, port, callback_path = validate_redirect_uri(redirect_uri)
    state_value = secrets.token_urlsafe(32)
    try:
        server = http.server.HTTPServer((host, port), _callback_handler(state_value, callback_path))
    except OSError as exc:
        raise LocalAuthorizationError(
            f"Could not listen on the registered loopback redirect port {port}; close any conflicting local app"
        ) from exc
    server.timeout = timeout
    result: dict[str, str] = {}
    server.result = result  # type: ignore[attr-defined]
    auth_url = build_authorization_url(client_id, redirect_uri, state_value)
    thread = threading.Thread(target=server.handle_request, daemon=True)
    thread.start()
    try:
        if not browser_open(auth_url):
            print("Open this Spotify authorization URL in your browser:")
            print(auth_url)
        thread.join(timeout=timeout + 5)
        if thread.is_alive():
            raise LocalAuthorizationError("Timed out waiting for Spotify's local redirect")
    finally:
        server.server_close()
    error = result.get("error")
    if error:
        raise LocalAuthorizationError(f"Spotify authorization was not completed ({error})")
    code = result.get("code")
    if not code:
        raise LocalAuthorizationError("No authorization code was received")
    token = exchange_authorization_code(
        client_id=client_id,
        client_secret=client_secret,
        code=code,
        redirect_uri=redirect_uri,
        client=http_client,
    )
    return save_refresh_token(token, output)


def parse_callback(path: str, expected_state: str, callback_path: str) -> dict[str, str]:
    """Validate the local redirect without exposing its code in diagnostics."""
    parsed = urlsplit(path)
    query = parse_qs(parsed.query)
    if parsed.path != callback_path:
        return {"error": "unexpected callback path"}
    if query.get("state", [None])[0] != expected_state:
        return {"error": "state validation failed"}
    provider_error = query.get("error", [None])[0]
    if provider_error:
        return {"error": str(provider_error)}
    code = query.get("code", [None])[0]
    if not code:
        return {"error": "authorization code missing"}
    return {"code": str(code)}


def _callback_handler(expected_state: str, callback_path: str) -> type[http.server.BaseHTTPRequestHandler]:
    class CallbackHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            result = self.server.result  # type: ignore[attr-defined]
            result.update(parse_callback(self.path, expected_state, callback_path))
            body = b"Spotify authorization received. You may close this browser tab."
            self.send_response(200 if "code" in result else 400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, _format: str, *_args: object) -> None:
            # Do not log callback query strings (which contain the one-time code).
            return

    return CallbackHandler


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Authorize Spotify once on this computer and save a refresh token securely"
    )
    parser.add_argument(
        "--redirect-uri",
        default=os.environ.get("SPOTIFY_REDIRECT_URI", DEFAULT_REDIRECT_URI),
        help="must exactly match the redirect URI registered in your Spotify app",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_TOKEN_PATH,
        help="secure local file for the token (default: ~/.config/auto-playlist/spotify-refresh-token)",
    )
    args = parser.parse_args(argv)
    client_id = os.environ.get("SPOTIFY_CLIENT_ID", "").strip()
    client_secret = os.environ.get("SPOTIFY_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        parser.error("set SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET in your local environment")
    try:
        output = run_local_authorization(
            client_id,
            client_secret,
            redirect_uri=args.redirect_uri,
            output=args.output,
        )
    except LocalAuthorizationError as exc:
        parser.exit(1, f"Authorization failed: {exc}\n")
    print(f"Refresh token saved with owner-only permissions to: {output}")
    print("Upload it to Azure Key Vault as the SPOTIFY_REFRESH_TOKEN secret, then remove this local file.")
    return 0
