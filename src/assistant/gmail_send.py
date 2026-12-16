"""Single-recipient Gmail replies and durable send receipts."""

import base64
import http.client
import json
import re
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from email import policy
from email.message import EmailMessage
from email.utils import format_datetime, make_msgid
from hashlib import sha256
from pathlib import Path

from .gmail import _display_header, _metadata_reply_target
from .google_oauth import GoogleOAuthError, authorize_google
from .mail import MailError, resolve_reply_target
from .mail_draft import reply_subject


MAX_BODY_CHARS = 4000
GMAIL_SEND_SCOPE = "https://www.googleapis.com/auth/gmail.send"
SEND_SCOPES = (GMAIL_SEND_SCOPE, "openid", "https://www.googleapis.com/auth/userinfo.email")
_USERINFO_HOST = "openidconnect.googleapis.com"
_GMAIL_HOST = "gmail.googleapis.com"
_SEND_PATH = "/gmail/v1/users/me/messages/send"
_REQUEST_TIMEOUT = 15
_MAX_RESPONSE_BYTES = 16 * 1024
_GOOGLE_ID = re.compile(r"[A-Za-z0-9_-]{1,256}")
_MESSAGE_ID = re.compile(r"<[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+>")


class GmailSendError(Exception):
    """A safe dashboard status for preparation, authorization, or sending."""


def _verified_address(value: object) -> str:
    if not isinstance(value, str) or len(value) > 254:
        raise GmailSendError("gmailSendAccount")
    try:
        address = resolve_reply_target([value], []).address
    except (MailError, ValueError, RecursionError):
        raise GmailSendError("gmailSendAccount") from None
    if address != value:
        raise GmailSendError("gmailSendAccount")
    return address


def reply_body(value: object) -> str:
    if (not isinstance(value, str) or not value.strip() or len(value) > MAX_BODY_CHARS
            or any(ord(char) < 32 and char not in "\n\r\t" for char in value)
            or any(0xD800 <= ord(char) <= 0xDFFF for char in value)):
        raise GmailSendError("gmailSendBody")
    return "\n".join(value.splitlines()) + "\n"


@dataclass(frozen=True)
class GmailReply:
    source_id: str
    thread_id: str
    parent_id: str
    references: str
    sender: str
    recipient: str
    subject: str
    body: str

    @classmethod
    def prepare(cls, source_id: str, thread_id: str, headers: dict[str, list[str]], sender: str, body: str) -> "GmailReply":
        target = _metadata_reply_target(headers)
        parents = headers.get("message-id", [])
        subjects = headers.get("subject", [])
        if (target is None or not _GOOGLE_ID.fullmatch(thread_id) or len(parents) != 1
                or len(parents[0]) > 254 or not _MESSAGE_ID.fullmatch(parents[0].strip()) or len(subjects) != 1):
            raise GmailSendError("gmailSendIneligible")
        subject = reply_subject(_display_header(subjects[0]))
        if not 0 < len(subject) <= 512 or not subject.isprintable():
            raise GmailSendError("gmailSendIneligible")
        parent = parents[0].strip()
        references = _MESSAGE_ID.findall(" ".join(headers.get("references", []))[:4096])[-15:]
        references = " ".join([*(item for item in references if item != parent and len(item) <= 254), parent])
        return cls(source_id, thread_id, parent, references, _verified_address(sender), target.address, subject, body)

    def gmail_payload(self) -> bytes:
        message = EmailMessage(policy=policy.SMTP)
        message["From"] = self.sender
        message["To"] = self.recipient
        message["Subject"] = self.subject
        message["Date"] = format_datetime(datetime.now(UTC))
        message["Message-ID"] = make_msgid(domain="kira.local")
        message["In-Reply-To"] = self.parent_id
        message["References"] = self.references
        message.set_content(self.body, charset="utf-8", cte="quoted-printable")
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
        return json.dumps({"raw": raw, "threadId": self.thread_id}).encode("utf-8")


def _request(host: str, path: str, token: str, *, body: bytes | None = None) -> tuple[int, bytes]:
    with closing(http.client.HTTPSConnection(host, timeout=_REQUEST_TIMEOUT)) as connection:
        connection.set_debuglevel(0)
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        connection.request("POST" if body is not None else "GET", path, body=body, headers=headers)
        with connection.getresponse() as response:
            return response.status, response.read(_MAX_RESPONSE_BYTES + 1)


def _json_object(raw: bytes) -> dict:
    if len(raw) > _MAX_RESPONSE_BYTES:
        raise ValueError("Oversized Gmail response")
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("Unexpected Gmail response")
    return value


class GmailSender:
    def __init__(self, token: str, email: str) -> None:
        self._token = token
        self.email = email

    def send(self, reply: GmailReply) -> str:
        if self.email.casefold() != reply.sender.casefold():
            raise GmailSendError("gmailSendAccount")
        body = reply.gmail_payload()
        try:
            status, raw = _request(_GMAIL_HOST, _SEND_PATH, self._token, body=body)
            if status in {401, 403}:
                raise GmailSendError("gmailSendPermission")
            if status in {400, 404, 413, 429}:
                raise GmailSendError("gmailSendRejected")
            if status != 200:
                raise GmailSendError("gmailSendUnknown")
            result = _json_object(raw)
        except (OSError, http.client.HTTPException, ValueError, RecursionError):
            raise GmailSendError("gmailSendUnknown") from None
        message_id = result.get("id")
        if not isinstance(message_id, str) or not _GOOGLE_ID.fullmatch(message_id) or result.get("threadId") != reply.thread_id:
            raise GmailSendError("gmailSendUnknown")
        return message_id


def authorize_sender(client: Path, expected_email: str) -> GmailSender:
    expected = _verified_address(expected_email)
    try:
        token = authorize_google(client, SEND_SCOPES, scope_error="Google did not grant the requested Gmail send and identity permissions.")
        status, raw = _request(_USERINFO_HOST, "/v1/userinfo", token)
        if status != 200:
            raise GmailSendError("gmailSendPermission")
        profile = _json_object(raw)
    except (GoogleOAuthError, OSError, http.client.HTTPException, ValueError, RecursionError):
        raise GmailSendError("gmailSendPermission") from None
    address = _verified_address(profile.get("email"))
    if profile.get("email_verified") is not True or address.casefold() != expected.casefold():
        raise GmailSendError("gmailSendAccount")
    return GmailSender(token, address)


class GmailSendReceipts:
    """Record a reservation before transmission and allow no blind retries."""

    def __init__(self, database: Path) -> None:
        self.database = database

    @contextmanager
    def _open(self):
        self.database.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.database)) as connection, connection:
            connection.execute("""CREATE TABLE IF NOT EXISTS gmail_send_receipts (
                attempt TEXT PRIMARY KEY,
                source_digest BLOB NOT NULL,
                reply_digest BLOB NOT NULL,
                started_utc TEXT NOT NULL,
                finished_utc TEXT,
                state TEXT NOT NULL CHECK (state IN ('pending', 'sent', 'rejected', 'unknown')),
                provider_id TEXT
            )""")
            yield connection

    @staticmethod
    def _digests(reply: GmailReply) -> tuple[bytes, bytes]:
        source = sha256(json.dumps([reply.sender.casefold(), reply.source_id]).encode()).digest()
        fingerprint = asdict(reply)
        fingerprint["sender"] = reply.sender.casefold()
        return source, sha256(json.dumps(fingerprint, sort_keys=True).encode()).digest()

    @staticmethod
    def _check(connection: sqlite3.Connection, source: bytes, fingerprint: bytes) -> None:
        found = connection.execute(
            """SELECT state FROM gmail_send_receipts WHERE source_digest = ?
               AND (state IN ('pending', 'unknown') OR (reply_digest = ? AND state = 'sent'))
               ORDER BY CASE WHEN state = 'sent' THEN 1 ELSE 0 END LIMIT 1""", (source, fingerprint),
        ).fetchone()
        if found:
            raise GmailSendError("gmailSendAlready" if found[0] == "sent" else "gmailSendUnknown")

    def check(self, reply: GmailReply) -> None:
        with self._open() as connection:
            self._check(connection, *self._digests(reply))

    def reserve(self, attempt: str, reply: GmailReply) -> None:
        source, fingerprint = self._digests(reply)
        with self._open() as connection:
            connection.execute("BEGIN IMMEDIATE")
            self._check(connection, source, fingerprint)
            connection.execute(
                "INSERT INTO gmail_send_receipts (attempt, source_digest, reply_digest, started_utc, state) VALUES (?, ?, ?, ?, 'pending')",
                (attempt, source, fingerprint, datetime.now(UTC).isoformat()),
            )

    def finish(self, attempt: str, state: str, provider_id: str | None = None) -> None:
        with self._open() as connection:
            updated = connection.execute("""UPDATE gmail_send_receipts SET state = ?, finished_utc = ?, provider_id = ?
                                            WHERE attempt = ? AND state = 'pending'""",
                                         (state, datetime.now(UTC).isoformat(), provider_id, attempt)).rowcount
            if updated != 1:
                raise GmailSendError("gmailSendUnknown")
