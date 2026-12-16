"""Installed-app Google authorization for fixed, delegated scopes."""

import json
import logging
import webbrowser
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from threading import Lock
from typing import Any

from .knowledge import resolve_source_path


_REQUEST_TIMEOUT = 15
_AUTH_TIMEOUT = 180
_MAX_CONFIG_BYTES = 64 * 1024
_AUTH_URIS = {"https://accounts.google.com/o/oauth2/auth", "https://accounts.google.com/o/oauth2/v2/auth"}
_TOKEN_URIS = {"https://oauth2.googleapis.com/token", "https://accounts.google.com/o/oauth2/token"}
_FLOW_LOCK = Lock()


class GoogleOAuthError(Exception):
    """A sanitized desktop authorization failure."""


class GoogleOAuthUnavailable(GoogleOAuthError):
    """The optional desktop OAuth client library is unavailable."""


def _load_client_config(path: Path) -> dict[str, Any]:
    source = resolve_source_path(path, extensions=(".json",))
    if not source.is_file():
        raise GoogleOAuthError("Google desktop client JSON was not found. Set --client-config to its local path.")
    with source.open("rb") as stream:
        raw = stream.read(_MAX_CONFIG_BYTES + 1)
    if len(raw) > _MAX_CONFIG_BYTES:
        raise GoogleOAuthError("The Google desktop client JSON exceeds the configuration size limit.")
    try:
        config = json.loads(raw)
    except (ValueError, UnicodeError, RecursionError) as error:
        raise GoogleOAuthError("The Google desktop client configuration is invalid JSON.") from error
    client = config.get("installed") if isinstance(config, dict) and "web" not in config else None
    if not isinstance(client, dict) or any(
        not isinstance(client.get(field), str) or not client[field].strip()
        for field in ("client_id", "client_secret", "auth_uri", "token_uri")
    ):
        raise GoogleOAuthError("Select a Google OAuth client JSON for a Desktop app.")
    if client["auth_uri"] not in _AUTH_URIS or client["token_uri"] not in _TOKEN_URIS:
        raise GoogleOAuthError("The client configuration must use Google's official OAuth endpoints.")
    return {"installed": client}


@contextmanager
def _quiet_oauth() -> Iterator[None]:
    if not _FLOW_LOCK.acquire(blocking=False):
        raise GoogleOAuthError("A Google sign-in is already in progress.")
    loggers = [logging.getLogger(name) for name in (
        "google_auth_oauthlib.flow", "requests_oauthlib.oauth2_session",
        "oauthlib.oauth2.rfc6749.parameters",
    )]
    previous = [logger.disabled for logger in loggers]
    try:
        for logger in loggers:
            logger.disabled = True
        yield
    finally:
        for logger, disabled in zip(loggers, previous, strict=True):
            logger.disabled = disabled
        _FLOW_LOCK.release()


def authorize_google(client_config: Path, scope: str | tuple[str, ...], *, scope_error: str) -> str:
    config = _load_client_config(client_config)
    scopes = [scope] if isinstance(scope, str) else list(scope)
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow, WSGITimeoutError
        from oauthlib.oauth2 import OAuth2Error
        from requests.exceptions import RequestException
    except ImportError as error:
        raise GoogleOAuthUnavailable("The optional Google OAuth client dependency group is unavailable.") from error

    class DesktopFlow(InstalledAppFlow):
        def fetch_token(self, **kwargs):
            return super().fetch_token(timeout=_REQUEST_TIMEOUT, **kwargs)

    try:
        with _quiet_oauth():
            flow = DesktopFlow.from_client_config(config, scopes=scopes, autogenerate_code_verifier=True)
            with closing(flow.oauth2session):
                flow.oauth2session.max_redirects = 0
                credentials = flow.run_local_server(
                    host="127.0.0.1", port=0, timeout_seconds=_AUTH_TIMEOUT, authorization_prompt_message=None,
                    access_type="online", prompt="select_account",
                )
    except WSGITimeoutError:
        raise GoogleOAuthError("Google sign-in timed out. Run the command again when the browser is available.") from None
    except OAuth2Error as error:
        reason = ("Google authorization was denied." if error.error == "access_denied"
                  else "Google authorization could not be completed.")
        raise GoogleOAuthError(reason) from None
    except RequestException:
        raise GoogleOAuthError("The request to Google's authorization service failed.") from None
    except Warning:
        # oauthlib raises a Warning carrying token data when the granted scope changes.
        raise GoogleOAuthError(scope_error) from None
    except (OSError, webbrowser.Error, ValueError):
        raise GoogleOAuthError(
            "Google sign-in could not start or finish. Check the desktop configuration and browser callback."
        ) from None

    # OAuth can omit the returned scope when it matches the originally requested scope.
    granted = credentials.granted_scopes
    if granted is not None and set(granted) != set(scopes):
        raise GoogleOAuthError(scope_error)
    token = credentials.token
    if not isinstance(token, str) or not token or not token.isascii() or not token.isprintable() or " " in token:
        raise GoogleOAuthError("Google did not return a usable access token.")
    return token
