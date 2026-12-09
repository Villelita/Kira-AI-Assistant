"""On-demand Gmail inbox metadata and selected message reads."""

import base64
import binascii
import http.client
import json
import logging
import re
import webbrowser
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.errors import HeaderParseError, MessageError
from email.header import decode_header, make_header
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode

from .knowledge import resolve_source_path
from .mail import MAX_EMAIL_BYTES, MailError, ReplyTarget, resolve_reply_target


GMAIL_SCOPE = "https://www.googleapis.com/auth/gmail.metadata"
GMAIL_READ_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
MAX_INBOX_RESULTS = 5
_HOST = "gmail.googleapis.com"
_MESSAGES = "/gmail/v1/users/me/messages"
_REQUEST_TIMEOUT = 15
_AUTH_TIMEOUT = 180
_MAX_PAGES = 5
_MAX_RESPONSE_BYTES = 256 * 1024
_MAX_RAW_CHARS = 4 * ((MAX_EMAIL_BYTES + 2) // 3)
_MAX_MESSAGE_RESPONSE_BYTES = _MAX_RAW_CHARS + 4096
_MAX_CONFIG_BYTES = 64 * 1024
_AUTH_URIS = {"https://accounts.google.com/o/oauth2/auth", "https://accounts.google.com/o/oauth2/v2/auth"}
_TOKEN_URIS = {"https://oauth2.googleapis.com/token", "https://accounts.google.com/o/oauth2/token"}
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
_BASE64URL = re.compile(r"[A-Za-z0-9_-]+={0,2}")
_NO_REPLY_ADDRESS = re.compile(
    r"(?:^|[^a-z0-9])(?:no[-_.]*reply|do[-_.]*not[-_.]*reply|mailer[-_.]*daemon)(?=$|[^a-z0-9])",
)
_LIST_HEADERS = ("List-Id", "List-Unsubscribe")


class GmailError(Exception):
    """A sanitized Gmail configuration, authorization, or read failure."""


class _GmailHTTPError(GmailError):
    def __init__(self, status: int) -> None:
        self.status = status
        messages = {
            401: "Gmail authorization expired or was rejected. Run the command again to authorize.",
            403: "Gmail denied access. Check API enablement and consent for this command.",
            429: "Gmail is limiting requests. Try again later.",
        }
        super().__init__(messages.get(status, f"Gmail returned HTTP {status}."))


@dataclass(frozen=True)
class InboxEntry:
    message_id: str
    sender: str
    subject: str
    received_at: datetime | None
    reply_target: ReplyTarget | None = None


def _load_client_config(path: Path) -> dict[str, Any]:
    source = resolve_source_path(path, extensions=(".json",))
    if not source.is_file():
        raise GmailError("Google desktop client JSON was not found. Set --client-config to its local path.")
    with source.open("rb") as stream:
        raw = stream.read(_MAX_CONFIG_BYTES + 1)
    if len(raw) > _MAX_CONFIG_BYTES:
        raise GmailError("The Google desktop client JSON exceeds the configuration size limit.")
    try:
        config = json.loads(raw)
    except (ValueError, UnicodeError, RecursionError) as error:
        raise GmailError("The Google desktop client configuration is invalid JSON.") from error
    client = config.get("installed") if isinstance(config, dict) and "web" not in config else None
    if not isinstance(client, dict) or any(
        not isinstance(client.get(field), str) or not client[field].strip()
        for field in ("client_id", "client_secret", "auth_uri", "token_uri")
    ):
        raise GmailError("Select a Google OAuth client JSON for a Desktop app.")
    if client["auth_uri"] not in _AUTH_URIS or client["token_uri"] not in _TOKEN_URIS:
        raise GmailError("The client configuration must use Google's official OAuth endpoints.")
    return {"installed": client}


@contextmanager
def _quiet_oauth() -> Iterator[None]:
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


def authorize_gmail(client_config: Path, *, scope: str = GMAIL_SCOPE) -> str:
    if scope not in (GMAIL_SCOPE, GMAIL_READ_SCOPE):
        raise GmailError("This command does not support the requested Gmail permission.")
    permission = "metadata-only" if scope == GMAIL_SCOPE else "read-only"
    scope_error = f"Google did not return the requested Gmail {permission} permission."
    config = _load_client_config(client_config)
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow, WSGITimeoutError
        from oauthlib.oauth2 import OAuth2Error
        from requests.exceptions import RequestException
    except ImportError as error:
        raise GmailError("Install the optional Gmail dependency group to access Gmail.") from error

    class DesktopFlow(InstalledAppFlow):
        def fetch_token(self, **kwargs):
            return super().fetch_token(timeout=_REQUEST_TIMEOUT, **kwargs)

    try:
        with _quiet_oauth():
            flow = DesktopFlow.from_client_config(config, scopes=[scope], autogenerate_code_verifier=True)
            with closing(flow.oauth2session):
                flow.oauth2session.max_redirects = 0
                credentials = flow.run_local_server(
                    host="127.0.0.1", port=0, timeout_seconds=_AUTH_TIMEOUT, authorization_prompt_message=None,
                    access_type="online", prompt="select_account",
                )
    except WSGITimeoutError:
        raise GmailError("Google sign-in timed out. Run the command again when the browser is available.") from None
    except OAuth2Error as error:
        reason = ("Google authorization was denied." if error.error == "access_denied"
                  else "Google authorization could not be completed.")
        raise GmailError(reason) from None
    except RequestException:
        raise GmailError("The request to Google's authorization service failed.") from None
    except Warning:
        # oauthlib raises a Warning carrying token data when the granted scope changes.
        raise GmailError(scope_error) from None
    except (OSError, webbrowser.Error, ValueError):
        raise GmailError(
            "Google sign-in could not start or finish. Check the desktop configuration and browser callback."
        ) from None

    # OAuth can omit the returned scope when it matches the originally requested scope.
    granted = credentials.granted_scopes
    if granted is not None and set(granted) != {scope}:
        raise GmailError(scope_error)
    token = credentials.token
    if not isinstance(token, str) or not token or not token.isascii() or not token.isprintable() or " " in token:
        raise GmailError("Google did not return a usable access token.")
    return token


def _display_header(value: str) -> str:
    try:
        return str(make_header(decode_header(value)))
    except (HeaderParseError, LookupError, UnicodeError, ValueError):
        return value


def _metadata_reply_target(values: dict[str, list[str]]) -> ReplyTarget | None:
    if any(header.casefold() in values for header in _LIST_HEADERS):
        return None
    if any(value.partition(";")[0].strip().casefold() != "no" for value in values.get("auto-submitted", [])):
        return None
    try:
        target = resolve_reply_target(values.get("from", []), values.get("reply-to", []))
    except (MailError, MessageError, ValueError, RecursionError):
        return None
    local_part = target.address.rpartition("@")[0].casefold()
    if _NO_REPLY_ADDRESS.search(local_part):
        return None
    return target


def _metadata_entry(message: dict[str, Any], message_id: str, *, for_reply: bool = False) -> InboxEntry:
    if message.get("id") != message_id:
        raise GmailError("Gmail returned metadata for an unexpected message.")
    payload = message.get("payload", {})
    headers = payload.get("headers", []) if isinstance(payload, dict) else None
    if not isinstance(headers, list):
        raise GmailError("Gmail returned malformed message headers.")
    values: dict[str, list[str]] = {}
    for header in headers:
        name = header.get("name") if isinstance(header, dict) else None
        value = header.get("value") if isinstance(header, dict) else None
        if not isinstance(name, str) or not isinstance(value, str):
            raise GmailError("Gmail returned malformed message headers.")
        values.setdefault(name.casefold(), []).append(value)
    timestamp = message.get("internalDate")
    received_at = None
    if timestamp is not None:
        if not isinstance(timestamp, str) or not timestamp.isascii() or not timestamp.removeprefix("-").isdecimal():
            raise GmailError("Gmail returned an invalid received timestamp.")
        try:
            received_at = _EPOCH + timedelta(milliseconds=int(timestamp))
        except (ValueError, OverflowError) as error:
            raise GmailError("Gmail returned an invalid received timestamp.") from error
    return InboxEntry(message_id, _display_header(values.get("from", [""])[0]),
                      _display_header(values.get("subject", [""])[0]), received_at,
                      _metadata_reply_target(values) if for_reply else None)


def require_message_id(value: object) -> str:
    if not isinstance(value, str) or not 1 <= len(value) <= 256 or not value.isprintable() or not value.strip():
        raise GmailError("A valid Gmail message identifier is required. Use the ID shown by mail inbox.")
    return value


def _message_path(message_id: str) -> str:
    encoded_id = quote(message_id, safe="").replace(".", "%2E")
    return f"{_MESSAGES}/{encoded_id}"


class GmailInbox:
    def __init__(self, token: str) -> None:
        self._token = token

    def _get(self, path: str, params: dict[str, str | list[str]], *, message_body: bool = False) -> dict[str, Any]:
        target = f"{path}?{urlencode(params, doseq=True)}"
        kind = "message" if message_body else "metadata"
        limit = _MAX_MESSAGE_RESPONSE_BYTES if message_body else _MAX_RESPONSE_BYTES
        try:
            with closing(http.client.HTTPSConnection(_HOST, timeout=_REQUEST_TIMEOUT)) as connection:
                connection.set_debuglevel(0)
                connection.request("GET", target, headers={
                    "Authorization": f"Bearer {self._token}", "Accept": "application/json",
                })
                with connection.getresponse() as response:
                    if response.status != 200:
                        raise _GmailHTTPError(response.status)
                    raw = response.read(limit + 1)
        except TimeoutError:
            raise GmailError(f"The Gmail {kind} request timed out.") from None
        except (OSError, http.client.HTTPException, ValueError):
            raise GmailError("The connection to the Gmail API failed.") from None
        if len(raw) > limit:
            raise GmailError(f"Gmail returned a response larger than the {kind} limit.")
        try:
            payload = json.loads(raw)
        except (ValueError, UnicodeError, RecursionError) as error:
            raise GmailError("Gmail returned an invalid JSON response.") from error
        if not isinstance(payload, dict):
            raise GmailError("Gmail returned an unexpected response.")
        return payload

    def _message_ids(self, limit: int) -> tuple[str, ...]:
        ids: dict[str, None] = {}
        seen_tokens = set()
        params = {"labelIds": "INBOX", "fields": "messages(id),nextPageToken"}
        for _ in range(_MAX_PAGES):
            result = self._get(_MESSAGES, {**params, "maxResults": str(limit - len(ids))})
            messages = result.get("messages", [])
            if not isinstance(messages, list):
                raise GmailError("Gmail returned a malformed inbox listing.")
            for item in messages:
                message_id = require_message_id(item.get("id") if isinstance(item, dict) else None)
                ids[message_id] = None
                if len(ids) == limit:
                    return tuple(ids)
            page_token = result.get("nextPageToken")
            if page_token is None:
                return tuple(ids)
            if not isinstance(page_token, str) or not page_token or page_token in seen_tokens:
                raise GmailError("Gmail returned an invalid or repeated page token.")
            seen_tokens.add(page_token)
            params["pageToken"] = page_token
        return tuple(ids)

    def list_recent(self, limit: int, *, for_reply: bool = False) -> list[InboxEntry]:
        if not 1 <= limit <= MAX_INBOX_RESULTS:
            raise GmailError(f"Choose an inbox limit from 1 to {MAX_INBOX_RESULTS}.")
        entries = []
        headers = ["From", "Subject"]
        if for_reply:
            headers.extend(("Reply-To", "Auto-Submitted", *_LIST_HEADERS))
        for message_id in self._message_ids(limit):
            try:
                payload = self._get(_message_path(message_id), {
                    "format": "metadata", "metadataHeaders": headers,
                    "fields": "id,internalDate,payload(headers(name,value))",
                })
            except _GmailHTTPError as error:
                if error.status == 404:
                    continue
                raise
            entries.append(_metadata_entry(payload, message_id, for_reply=for_reply))
        return sorted(entries, key=lambda entry: entry.received_at or datetime.min.replace(tzinfo=UTC), reverse=True)

    def read_message(self, message_id: str) -> bytes:
        path = _message_path(require_message_id(message_id))
        try:
            payload = self._get(path, {"format": "raw", "fields": "id,raw"}, message_body=True)
        except _GmailHTTPError as error:
            if error.status == 404:
                raise GmailError("Gmail could not find that message in the authorized account.") from None
            raise
        if payload.get("id") != message_id:
            raise GmailError("Gmail returned an unexpected message identifier.")

        raw = payload.get("raw")
        if not isinstance(raw, str) or not raw:
            raise GmailError("Gmail returned no raw message content.")
        if len(raw) > _MAX_RAW_CHARS:
            raise GmailError("The Gmail message exceeds the 16 MiB inspection limit.")
        if not _BASE64URL.fullmatch(raw):
            raise GmailError("Gmail returned an invalid Base64URL message.")

        unpadded = raw.rstrip("=")
        padding = -len(unpadded) % 4
        if len(raw) - len(unpadded) not in (0, padding):
            raise GmailError("Gmail returned an invalid Base64URL message.")
        try:
            content = base64.b64decode(unpadded + "=" * padding, altchars=b"-_", validate=True)
        except binascii.Error:
            raise GmailError("Gmail returned an invalid Base64URL message.") from None
        if len(content) > MAX_EMAIL_BYTES:
            raise GmailError("The Gmail message exceeds the 16 MiB inspection limit.")
        return content
