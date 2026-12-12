"""Session-bound review and confirmation of a one-time Chat reminder."""

import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from threading import Lock
from time import monotonic
from unicodedata import category
from uuid import uuid4

from .reminders import Reminder, ReminderError, ReminderStore, absolute_deadline, utc_timestamp


_REVIEW_SECONDS = 300
_TOKEN = re.compile(r"[0-9a-f]{32}")


class ReminderActionError(Exception):
    """A safe error code for Chat reminder actions."""


@dataclass(frozen=True)
class _Review:
    approval_id: str
    text: str
    due: datetime
    expires: float


def _approval_id(session: str, token: str) -> str:
    return sha256(f"{session}:{token}".encode("ascii")).hexdigest()


def _request_token(payload: dict, fields: set[str]) -> str:
    token = payload.get("review")
    if payload.keys() != fields or not isinstance(token, str) or not _TOKEN.fullmatch(token):
        raise ReminderActionError("invalidRequest")
    return token


class ReminderActions:
    def __init__(self, database: Path) -> None:
        self.database = database
        self._pending: _Review | None = None
        self._lock = Lock()

    def preview(self, payload: dict, session: str) -> dict:
        if payload.keys() != {"text", "due"}:
            raise ReminderActionError("invalidRequest")
        text = payload["text"]
        text = " ".join(text.split()) if isinstance(text, str) else ""
        if not 1 <= len(text) <= 240 or any(category(char) in {"Cc", "Cs"} for char in text):
            raise ReminderActionError("reminderText")
        if not isinstance(payload["due"], str):
            raise ReminderActionError("reminderDate")
        try:
            due = absolute_deadline(payload["due"])
        except ReminderError:
            raise ReminderActionError("reminderDate") from None
        with self._lock:
            if due <= datetime.now(UTC):
                raise ReminderActionError("reminderPast")
            token = uuid4().hex
            self._pending = _Review(_approval_id(session, token), text, due, monotonic() + _REVIEW_SECONDS)
        return {"review": token, "text": text, "due": utc_timestamp(due)}

    def cancel(self, payload: dict, session: str) -> dict:
        approval_id = _approval_id(session, _request_token(payload, {"review"}))
        with self._lock:
            cancelled = self._pending is not None and self._pending.approval_id == approval_id
            if cancelled:
                self._pending = None
            elif self._confirmed(approval_id) is not None:
                raise ReminderActionError("reminderAlreadySaved")
            return {"cancelled": cancelled}

    def _confirmed(self, approval_id: str) -> Reminder | None:
        if not self.database.is_file():
            return None
        with ReminderStore.open(self.database) as store:
            if not store.connection.execute(
                "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'chat_reminder_receipts'"
            ).fetchone():
                return None
            row = store.connection.execute("""
                SELECT reminders.id, reminders.text, reminders.due_at, reminders.state
                FROM chat_reminder_receipts JOIN reminders ON reminders.id = chat_reminder_receipts.reminder_id
                WHERE chat_reminder_receipts.approval_id = ?
            """, (approval_id,)).fetchone()
        return Reminder(*row) if row else None

    def _validate_review(self, review: _Review) -> None:
        if monotonic() >= review.expires:
            raise ReminderActionError("reminderReviewExpired")
        if review.due <= datetime.now(UTC):
            raise ReminderActionError("reminderPast")

    def confirm(self, payload: dict, session: str) -> dict:
        approval_id = _approval_id(session, _request_token(payload, {"review", "confirmed"}))
        if payload["confirmed"] is not True:
            raise ReminderActionError("reminderConfirmation")
        with self._lock:
            review = self._pending
            if review is None or review.approval_id != approval_id:
                saved = self._confirmed(approval_id)
                if saved is None:
                    raise ReminderActionError("reminderReviewExpired")
                return {"reminder": asdict(saved), "created": False}
            self._validate_review(review)
            with ReminderStore.open(self.database, writable=True) as store, store.connection:
                store.connection.execute("BEGIN IMMEDIATE")
                self._validate_review(review)
                store.connection.execute("""
                    CREATE TABLE IF NOT EXISTS chat_reminder_receipts (
                        approval_id TEXT PRIMARY KEY NOT NULL,
                        reminder_id TEXT NOT NULL UNIQUE REFERENCES reminders (id),
                        actor TEXT NOT NULL,
                        operation TEXT NOT NULL,
                        outcome TEXT NOT NULL,
                        recorded_at TEXT NOT NULL
                    )
                """)
                saved = store.insert_pending(review.text, review.due)
                store.connection.execute("""
                    INSERT INTO chat_reminder_receipts
                        (approval_id, reminder_id, actor, operation, outcome, recorded_at)
                    VALUES (?, ?, 'dashboard-owner', 'reminder.create', 'allowed', ?)
                """, (approval_id, saved.id, utc_timestamp(datetime.now(UTC))))
            self._pending = None
            return {"reminder": asdict(saved), "created": True}
