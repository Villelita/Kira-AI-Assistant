"""Persistent one-time reminders and their local notification inbox."""

import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4


_DURATION = re.compile(r"([1-9][0-9]*)([smhd])")
_SECONDS_PER_UNIT = {"s": 1, "m": 60, "h": 3600, "d": 86400}
_ABSOLUTE_TIME = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}"
    r"(?::[0-9]{2}(?:\.[0-9]{1,6})?)?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


class ReminderError(Exception):
    """An invalid or unavailable reminder."""


def _utc(instant: datetime) -> datetime:
    if instant.utcoffset() is None:
        raise ReminderError("A reminder time requires a UTC offset.")
    return instant.astimezone(UTC)


def relative_deadline(duration: str, now: datetime) -> datetime:
    match = _DURATION.fullmatch(duration)
    if match is None:
        raise ReminderError("Use a positive duration followed by s, m, h, or d (for example, 5m).")
    amount, unit = match.groups()
    try:
        return _utc(now) + timedelta(seconds=int(amount) * _SECONDS_PER_UNIT[unit])
    except (ValueError, OverflowError) as error:
        raise ReminderError("The duration is too large.") from error


def absolute_deadline(value: str) -> datetime:
    if _ABSOLUTE_TIME.fullmatch(value):
        try:
            return _utc(datetime.fromisoformat(value))
        except (ValueError, OverflowError):
            pass
    raise ReminderError("Use a valid ISO date and time with a UTC offset, for example 2026-12-09T16:30:00-06:00.")


def utc_timestamp(instant: datetime) -> str:
    # Fixed-width UTC strings preserve chronological order in SQLite.
    return _utc(instant).isoformat(timespec="microseconds")


@dataclass(frozen=True)
class Reminder:
    id: str
    text: str
    due_at: str
    state: str


@dataclass(frozen=True)
class Notification:
    reminder_id: str
    text: str
    due_at: str
    recorded_at: str


class ReminderStore:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    @classmethod
    @contextmanager
    def open(cls, path: Path, *, writable: bool = False) -> Iterator["ReminderStore"]:
        if writable:
            path.parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(path)
        else:
            connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)

        try:
            if writable:
                connection.execute("PRAGMA foreign_keys = ON")
                connection.executescript("""
                    BEGIN;
                    CREATE TABLE IF NOT EXISTS reminders (
                        id TEXT PRIMARY KEY NOT NULL,
                        text TEXT NOT NULL,
                        due_at TEXT NOT NULL,
                        state TEXT NOT NULL CHECK (state IN ('pending', 'notified', 'cancelled'))
                    );
                    CREATE INDEX IF NOT EXISTS pending_reminders_due
                        ON reminders (due_at, id) WHERE state = 'pending';
                    CREATE TABLE IF NOT EXISTS reminder_inbox (
                        reminder_id TEXT PRIMARY KEY NOT NULL REFERENCES reminders (id),
                        recorded_at TEXT NOT NULL
                    );
                    COMMIT;
                """)
            yield cls(connection)
        finally:
            connection.close()

    def add(self, text: str, due: datetime) -> Reminder:
        with self.connection:
            return self.insert_pending(text, due)

    def insert_pending(self, text: str, due: datetime) -> Reminder:
        """Insert a reminder as part of the caller's transaction."""
        text = text.strip()
        if not text:
            raise ReminderError("Enter the reminder text.")
        reminder = Reminder(uuid4().hex, text, utc_timestamp(due), "pending")
        self.connection.execute(
            "INSERT INTO reminders (id, text, due_at, state) VALUES (?, ?, ?, ?)",
            (reminder.id, reminder.text, reminder.due_at, reminder.state),
        )
        return reminder

    def list_reminders(self) -> list[Reminder]:
        rows = self.connection.execute(
            "SELECT id, text, due_at, state FROM reminders ORDER BY due_at, id"
        )
        return [Reminder(*row) for row in rows]

    def cancel(self, reminder_id: str) -> None:
        with self.connection:
            if not self.cancel_pending(reminder_id):
                raise ReminderError("No pending reminder matches that ID.")

    def cancel_pending(self, reminder_id: str) -> bool:
        """Cancel a pending reminder as part of the caller's transaction."""
        return bool(self.connection.execute(
            "UPDATE reminders SET state = 'cancelled' WHERE id = ? AND state = 'pending'",
            (reminder_id,),
        ).rowcount)

    def notify_due(self, now: datetime) -> list[Notification]:
        timestamp = utc_timestamp(now)
        # Keep idle polls read-only. The write rechecks eligibility under the write lock.
        with closing(self.connection.execute(
            "SELECT 1 FROM reminders WHERE state = 'pending' AND due_at <= ? LIMIT 1", (timestamp,)
        )) as cursor:
            if cursor.fetchone() is None:
                return []

        with self.connection:
            rows = self.connection.execute(
                """UPDATE reminders SET state = 'notified'
                   WHERE state = 'pending' AND due_at <= ?
                   RETURNING id, text, due_at""",
                (timestamp,),
            ).fetchall()
            self.connection.executemany(
                "INSERT INTO reminder_inbox (reminder_id, recorded_at) VALUES (?, ?)",
                ((reminder_id, timestamp) for reminder_id, _, _ in rows),
            )
        return sorted(
            (Notification(*row, timestamp) for row in rows),
            key=lambda item: (item.due_at, item.reminder_id),
        )

    def inbox(self) -> list[Notification]:
        rows = self.connection.execute("""
            SELECT reminders.id, reminders.text, reminders.due_at, reminder_inbox.recorded_at
            FROM reminder_inbox JOIN reminders ON reminders.id = reminder_inbox.reminder_id
            ORDER BY reminder_inbox.recorded_at, reminders.due_at, reminders.id
        """)
        return [Notification(*row) for row in rows]
