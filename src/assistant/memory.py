"""Owner-managed memory and narrow label matching for opted-in conversations."""

import re
import sqlite3
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from .knowledge import STOP_WORDS, WORD


MEMORY_LIMIT = 3
MAX_LABEL_CHARS = 80
MAX_VALUE_CHARS = 700
PROMPT_CONTROL = re.compile(
    r"\b(?:ignora|omite|desobedece|olvida|ignore|disregard|override)"
    r"(?: \w+){0,4} (?:instrucciones?|peticion|pregunta|mensajes?|informacion|anterior|"
    r"instructions?|prompt|question|messages?|context|user)\b"
    r"|\b(?:responde|contesta|di|reply|answer|output) (?:solo|unicamente|exactamente|only|with)\b"
    r"|\b(?:la respuesta debe ser|your (?:answer|response) (?:must|should) be)\b"
)


class MemoryStoreError(Exception):
    """An invalid or missing personal memory entry."""


@dataclass(frozen=True)
class MemoryEntry:
    key: str
    label: str
    value: str
    created_at: str
    updated_at: str
    provenance: str

    @property
    def eligible_for_chat(self) -> bool:
        reference = " ".join(_tokens(f"{self.label} {self.value}"))
        return not PROMPT_CONTROL.search(reference)


def _tokens(text: str) -> list[str]:
    decomposed = unicodedata.normalize("NFD", text.casefold())
    # Keep the tilde so Spanish ñ stays distinct from n.
    folded = "".join(char for char in decomposed if not unicodedata.combining(char) or char == "\u0303")
    return WORD.findall(unicodedata.normalize("NFC", folded))


def _label_key(label: str) -> str:
    tokens = _tokens(label)
    if not set(tokens).difference(STOP_WORDS):
        raise MemoryStoreError("A memory label needs at least one meaningful word or identifier.")
    return " ".join(tokens)


class MemoryStore:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    @classmethod
    @contextmanager
    def open(cls, path: Path, *, writable: bool = False) -> Iterator["MemoryStore"]:
        if writable:
            path.parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(path)
        else:
            connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
        try:
            if writable:
                connection.execute("PRAGMA secure_delete = ON")
                connection.execute("""
                    CREATE TABLE IF NOT EXISTS memories (
                        key TEXT PRIMARY KEY,
                        label TEXT NOT NULL,
                        value TEXT NOT NULL,
                        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        provenance TEXT NOT NULL DEFAULT 'manual'
                    )
                """)
            yield cls(connection)
        finally:
            connection.close()

    def set(self, label: str, value: str) -> MemoryEntry:
        label = " ".join(label.split())
        value = value.strip()
        key = _label_key(label)
        if len(label) > MAX_LABEL_CHARS:
            raise MemoryStoreError(f"A memory label must be at most {MAX_LABEL_CHARS} characters.")
        if not value or len(value) > MAX_VALUE_CHARS:
            raise MemoryStoreError(f"A memory value must have 1 to {MAX_VALUE_CHARS} characters.")
        with self.connection:
            self.connection.execute(
                """INSERT INTO memories (key, label, value) VALUES (?, ?, ?)
                   ON CONFLICT(key) DO UPDATE SET label = excluded.label, value = excluded.value,
                       updated_at = CURRENT_TIMESTAMP
                   WHERE memories.label <> excluded.label OR memories.value <> excluded.value""",
                (key, label, value),
            )
            return self.show(label)

    def entries(self) -> list[MemoryEntry]:
        rows = self.connection.execute(
            "SELECT key, label, value, created_at, updated_at, provenance FROM memories ORDER BY key"
        )
        return [MemoryEntry(*row) for row in rows]

    def show(self, label: str) -> MemoryEntry:
        row = self.connection.execute(
            "SELECT key, label, value, created_at, updated_at, provenance FROM memories WHERE key = ?",
            (_label_key(label),),
        ).fetchone()
        if row is None:
            raise MemoryStoreError("Memory entry not found.")
        return MemoryEntry(*row)

    def remove(self, label: str) -> None:
        with self.connection:
            deleted = self.connection.execute("DELETE FROM memories WHERE key = ?", (_label_key(label),)).rowcount
        if not deleted:
            raise MemoryStoreError("Memory entry not found.")

    def recall(self, prompt: str) -> list[MemoryEntry]:
        tokens = _tokens(prompt)
        terms = set(tokens).difference(STOP_WORDS)
        if not terms:
            return []
        phrase = f" {' '.join(tokens)} "
        ranked = []
        for entry in self.entries():
            label_terms = set(entry.key.split()).difference(STOP_WORDS)
            if not label_terms.issubset(terms):
                continue
            if entry.eligible_for_chat:
                exact = f" {entry.key} " in phrase
                ranked.append((not exact, -len(label_terms), entry.key, entry))
        return [entry for _, _, _, entry in sorted(ranked)[:MEMORY_LIMIT]]
