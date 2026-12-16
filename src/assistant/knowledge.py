"""Explicitly indexed text snapshots and local full-text passage search."""

import hashlib
import os
import re
import sqlite3
import unicodedata
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path


MAX_SOURCE_BYTES = 2 * 1024**2
MAX_PASSAGE_CHARS = 1200
PASSAGE_LIMIT = 3
_TEXT_EXTENSIONS = (".txt", ".md")
WORD = re.compile(r"[^\W_]+")
STOP_WORDS = frozenset(
    "a al con cual cuál cuales cuáles cuando cuándo de del donde dónde el en es esta este "
    "la las lo los me o para por que qué se si su un una y".split()
)
CURRENT_EMBEDDING = """
    ON e.passage_id = p.rowid AND e.path_key = s.path_key
        AND e.source_digest = s.digest AND e.model_key = ?
"""


class KnowledgeError(Exception):
    """An invalid source or an unavailable index operation."""


@dataclass(frozen=True)
class Passage:
    source: Path
    first_line: int
    last_line: int
    text: str


@dataclass(frozen=True)
class PassageSnapshot:
    id: int
    path_key: str
    source_digest: str
    text: str
    source_name: str


def _local_path(path: Path, extensions: tuple[str, ...] = _TEXT_EXTENSIONS) -> Path:
    absolute = Path(os.path.abspath(path))
    if absolute.drive.startswith("\\\\"):
        raise KnowledgeError("Select a local file instead of a network path.")
    if absolute.suffix.lower() not in extensions:
        raise KnowledgeError(f"Select a {' or '.join(extensions)} file.")
    return absolute


def resolve_source_path(path: Path, *, extensions: tuple[str, ...] = _TEXT_EXTENSIONS) -> Path:
    absolute = _local_path(path, extensions)
    for part in (*reversed(absolute.parents), absolute):
        if part.is_symlink() or part.is_junction():
            raise KnowledgeError("Select the original file instead of a linked path.")
    resolved = absolute.resolve()
    if resolved != absolute:
        raise KnowledgeError("Select the original file instead of a linked path.")
    return resolved


def _line_parts(line: str) -> Iterator[str]:
    while len(line) > MAX_PASSAGE_CHARS:
        end = line.rfind(" ", 0, MAX_PASSAGE_CHARS + 1)
        if end < 1:
            end = MAX_PASSAGE_CHARS
        yield line[:end]
        line = line[end:]
    if line:
        yield line


def _passages(text: str) -> Iterator[tuple[int, int, str]]:
    first_line = last_line = size = 0
    pieces: list[str] = []
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    for number, line in enumerate(lines, start=1):
        if not line.strip():
            if pieces:
                yield first_line, last_line, "\n".join(pieces)
                pieces.clear()
                size = 0
            continue

        for piece in _line_parts(line):
            if pieces and size + 1 + len(piece) > MAX_PASSAGE_CHARS:
                yield first_line, last_line, "\n".join(pieces)
                pieces.clear()
                size = 0
            if not pieces:
                first_line = number
            else:
                size += 1
            pieces.append(piece)
            size += len(piece)
            last_line = number
    if pieces:
        yield first_line, last_line, "\n".join(pieces)


def _query(question: str) -> str:
    words = WORD.findall(unicodedata.normalize("NFC", question).lower())
    terms = list(dict.fromkeys(word for word in words if word not in STOP_WORDS))[:24]
    return " OR ".join(f'"{term}"' for term in terms)


class KnowledgeIndex:
    def __init__(self, connection: sqlite3.Connection, *, read_only: bool = False) -> None:
        self.connection = connection
        if read_only:
            return
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA secure_delete = ON")
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS sources (
                path_key TEXT PRIMARY KEY,
                path TEXT NOT NULL,
                digest TEXT NOT NULL,
                passage_count INTEGER NOT NULL
            );
            CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(
                path_key UNINDEXED, first_line UNINDEXED, last_line UNINDEXED, body,
                tokenize = 'unicode61 remove_diacritics 2'
            );
            CREATE TABLE IF NOT EXISTS passage_embeddings (
                passage_id INTEGER PRIMARY KEY,
                path_key TEXT NOT NULL REFERENCES sources(path_key) ON DELETE CASCADE,
                source_digest TEXT NOT NULL,
                model_key TEXT NOT NULL,
                vector BLOB NOT NULL
            );
            CREATE INDEX IF NOT EXISTS passage_embeddings_source ON passage_embeddings(path_key);
        """)

    @classmethod
    @contextmanager
    def open(cls, path: Path, *, read_only: bool = False) -> Iterator["KnowledgeIndex"]:
        if read_only:
            connection = sqlite3.connect(f"{path.absolute().as_uri()}?mode=ro", uri=True, timeout=1.0)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(path)
        try:
            yield cls(connection, read_only=read_only)
        finally:
            connection.close()

    def add(self, path: Path) -> tuple[Path, int, bool]:
        source = resolve_source_path(path)
        if not source.is_file():
            raise KnowledgeError(f"Source file not found: {source}")
        with source.open("rb") as file:
            content = file.read(MAX_SOURCE_BYTES + 1)
        if len(content) > MAX_SOURCE_BYTES:
            raise KnowledgeError(f"Source exceeds the 2 MiB limit: {source}")
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise KnowledgeError(f"Source must be UTF-8 text: {source}") from error

        path_key = os.path.normcase(str(source))
        digest = hashlib.sha256(content).hexdigest()
        passages = list(_passages(text))
        with self.connection:
            updated = self.connection.execute(
                """INSERT INTO sources (path_key, path, digest, passage_count) VALUES (?, ?, ?, ?)
                   ON CONFLICT(path_key) DO UPDATE SET path = excluded.path,
                       digest = excluded.digest, passage_count = excluded.passage_count
                   WHERE sources.digest <> excluded.digest""",
                (path_key, str(source), digest, len(passages)),
            ).rowcount
            if updated:
                self.connection.execute("DELETE FROM passage_embeddings WHERE path_key = ?", (path_key,))
                self.connection.execute("INSERT INTO passages(passages, rank) VALUES ('secure-delete', 1)")
                self.connection.execute("DELETE FROM passages WHERE path_key = ?", (path_key,))
                self.connection.executemany(
                    "INSERT INTO passages (path_key, first_line, last_line, body) VALUES (?, ?, ?, ?)",
                    ((path_key, first, last, body) for first, last, body in passages),
                )
        return source, len(passages), bool(updated)

    def list_sources(self) -> list[tuple[str, int]]:
        return self.connection.execute(
            "SELECT path, passage_count FROM sources ORDER BY path_key"
        ).fetchall()

    def remove(self, path: Path) -> None:
        path_key = os.path.normcase(str(_local_path(path)))
        with self.connection:
            deleted = self.connection.execute(
                "DELETE FROM sources WHERE path_key = ?", (path_key,)
            ).rowcount
            if deleted:
                self.connection.execute("DELETE FROM passages WHERE path_key = ?", (path_key,))
        if not deleted:
            raise KnowledgeError("Source is not indexed.")

    def search(self, question: str) -> list[Passage]:
        query = _query(question)
        if not query:
            return []
        rows = self.connection.execute(
            """SELECT sources.path, passages.first_line, passages.last_line, passages.body
               FROM passages JOIN sources ON sources.path_key = passages.path_key
               WHERE passages MATCH ? ORDER BY bm25(passages), passages.rowid LIMIT ?""",
            (query, PASSAGE_LIMIT),
        )
        return [Passage(Path(path), first, last, body) for path, first, last, body in rows]

    def embedding_coverage(self, model_key: str) -> tuple[int, int]:
        return self.connection.execute(
            f"""SELECT COUNT(e.passage_id), COUNT(*)
                FROM passages p JOIN sources s ON p.path_key = s.path_key
                LEFT JOIN passage_embeddings e {CURRENT_EMBEDDING}""",
            (model_key,),
        ).fetchone()

    def pending_embeddings(self, model_key: str, *, after: int, limit: int) -> list[PassageSnapshot]:
        rows = self.connection.execute(
            f"""SELECT p.rowid, s.path_key, s.digest, p.body, s.path
                FROM passages p JOIN sources s ON p.path_key = s.path_key
                LEFT JOIN passage_embeddings e {CURRENT_EMBEDDING}
                WHERE p.rowid > ? AND e.passage_id IS NULL ORDER BY p.rowid LIMIT ?""",
            (model_key, after, limit),
        )
        return [
            PassageSnapshot(rowid, key, digest, body, Path(path).stem)
            for rowid, key, digest, body, path in rows
        ]

    def store_embeddings(
        self, model_key: str, snapshots: Sequence[PassageSnapshot], vectors: Sequence[bytes]
    ) -> int:
        parameters = (
            (model_key, vector, item.id, item.path_key, item.source_digest, item.text)
            for item, vector in zip(snapshots, vectors, strict=True)
        )
        with self.connection:
            return self.connection.executemany(
                """INSERT INTO passage_embeddings (passage_id, path_key, source_digest, model_key, vector)
                   SELECT p.rowid, s.path_key, s.digest, ?, ?
                   FROM passages p JOIN sources s ON p.path_key = s.path_key
                   WHERE p.rowid = ? AND s.path_key = ? AND s.digest = ? AND p.body = ?
                   ON CONFLICT(passage_id) DO UPDATE SET path_key = excluded.path_key,
                       source_digest = excluded.source_digest, model_key = excluded.model_key,
                       vector = excluded.vector
                   WHERE passage_embeddings.path_key <> excluded.path_key
                       OR passage_embeddings.source_digest <> excluded.source_digest
                       OR passage_embeddings.model_key <> excluded.model_key""",
                parameters,
            ).rowcount

    def embedding_candidates(self, model_key: str) -> Iterator[tuple[int, Passage, bytes]]:
        rows = self.connection.execute(
            f"""SELECT p.rowid, s.path, p.first_line, p.last_line, p.body, e.vector
                FROM passages p JOIN sources s ON p.path_key = s.path_key
                JOIN passage_embeddings e {CURRENT_EMBEDDING}""",
            (model_key,),
        )
        for rowid, path, first, last, body, vector in rows:
            yield rowid, Passage(Path(path), first, last, body), vector
