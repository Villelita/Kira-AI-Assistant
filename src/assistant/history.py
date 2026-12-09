"""SQLite storage for conversation sessions the user chooses to save."""

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Literal
from uuid import uuid4

from .chat import Turn


@dataclass(frozen=True)
class SavedSession:
    id: str
    revision: int
    turns: tuple[Turn, ...]


class HistoryError(Exception):
    """A missing session or an update that raced another writer."""


class History:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA secure_delete = ON")
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                revision INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS turns (
                session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                revision INTEGER NOT NULL,
                user_text TEXT NOT NULL,
                assistant_text TEXT NOT NULL,
                PRIMARY KEY (session_id, revision)
            );
            CREATE TABLE IF NOT EXISTS audit (
                session_id TEXT NOT NULL,
                operation TEXT NOT NULL,
                outcome TEXT NOT NULL,
                occurred_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
        """)

    @classmethod
    @contextmanager
    def open(cls, path: Path) -> Iterator["History"]:
        path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(path)
        try:
            yield cls(connection)
        finally:
            connection.close()

    def _audit(self, session_id: str, operation: str, outcome: str = "ok") -> None:
        self.connection.execute(
            "INSERT INTO audit (session_id, operation, outcome) VALUES (?, ?, ?)",
            (session_id, operation, outcome),
        )

    def create(self) -> SavedSession:
        session_id = uuid4().hex
        with self.connection:
            self.connection.execute("INSERT INTO sessions (id) VALUES (?)", (session_id,))
            self._audit(session_id, "create")
        return SavedSession(session_id, 0, ())

    def load(self, session_id: str, operation: Literal["resume", "show"]) -> SavedSession:
        rows = self.connection.execute(
            """SELECT sessions.revision, turns.user_text, turns.assistant_text
               FROM sessions LEFT JOIN turns ON turns.session_id = sessions.id
               WHERE sessions.id = ? ORDER BY turns.revision""",
            (session_id,),
        ).fetchall()
        with self.connection:
            self._audit(session_id, operation, "ok" if rows else "missing")
        if not rows:
            raise HistoryError("Saved session not found.")
        turns = tuple(Turn(user, reply) for _, user, reply in rows if user is not None)
        return SavedSession(session_id, rows[0][0], turns)

    def list_sessions(self) -> list[tuple[str, str, int]]:
        return self.connection.execute(
            "SELECT id, updated_at, revision FROM sessions ORDER BY updated_at DESC, id"
        ).fetchall()

    def append(self, session_id: str, revision: int, turn: Turn) -> int:
        with self.connection:
            updated = self.connection.execute(
                """UPDATE sessions SET revision = revision + 1, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ? AND revision = ?""",
                (session_id, revision),
            ).rowcount
            if updated:
                self.connection.execute(
                    "INSERT INTO turns VALUES (?, ?, ?, ?)",
                    (session_id, revision + 1, turn.user, turn.assistant),
                )
            self._audit(session_id, "save_turn", "ok" if updated else "conflict")
        if not updated:
            raise HistoryError("The saved session changed. Resume it again before continuing.")
        return revision + 1

    def record_inference_failure(self, session_id: str) -> None:
        with self.connection:
            self._audit(session_id, "generate", "failed")

    def delete(self, session_id: str) -> None:
        with self.connection:
            deleted = self.connection.execute(
                "DELETE FROM sessions WHERE id = ?", (session_id,)
            ).rowcount
            self._audit(session_id, "delete", "ok" if deleted else "missing")
        if not deleted:
            raise HistoryError("Saved session not found.")
