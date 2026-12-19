"""Local metadata and confirmed task links for simulated calls."""

from datetime import datetime
from pathlib import Path
from sqlite3 import Connection

from .reminders import utc_timestamp
from .simulated_calls import CallReport, CallState, OutboundPreview
from .tasks import Task, TaskStore


_PAGE_SIZE = 25


def _consent(report: CallReport | None) -> str:
    if report is None:
        return "unknown"
    if report.state == CallState.WITHDRAWN:
        return "withdrawn"
    if report.state == CallState.DECLINED:
        return "declined"
    if any(entry.outcome == "consent_granted" for entry in report.audit):
        return "granted"
    return "not_granted" if report.disclosure else "not_requested"


class CallHistory:
    def __init__(self, database: Path) -> None:
        self.database = database

    def record(self, scenario: str | OutboundPreview, started: datetime, report: CallReport | None) -> int:
        outbound = isinstance(scenario, OutboundPreview)
        with TaskStore.open(self.database, writable=True) as store, store.connection as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("""
                CREATE TABLE IF NOT EXISTS simulated_calls (
                    id INTEGER PRIMARY KEY,
                    started_at TEXT NOT NULL,
                    direction TEXT NOT NULL,
                    scenario TEXT NOT NULL,
                    outcome TEXT NOT NULL,
                    consent TEXT NOT NULL
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS simulated_call_tasks (
                    call_id INTEGER NOT NULL REFERENCES simulated_calls (id),
                    task_id TEXT NOT NULL REFERENCES tasks (id),
                    created INTEGER NOT NULL CHECK (created IN (0, 1)),
                    PRIMARY KEY (call_id, task_id)
                )
            """)
            inserted = connection.execute("""
                INSERT INTO simulated_calls (started_at, direction, scenario, outcome, consent)
                VALUES (?, ?, ?, ?, ?)
            """, (utc_timestamp(started), "outbound" if outbound else "inbound",
                  scenario.scenario if outbound else scenario, str(report.state) if report else "audio_failed", _consent(report)))
            return inserted.lastrowid

    @staticmethod
    def link_task(connection: Connection, call_id: int, task: Task, created: bool) -> None:
        connection.execute("""
            INSERT INTO simulated_call_tasks (call_id, task_id, created) VALUES (?, ?, ?)
            ON CONFLICT (call_id, task_id) DO NOTHING
        """, (call_id, task.id, created))

    def list(self, before: int | None = None) -> dict:
        if not self.database.is_file():
            return {"calls": [], "next_before": None}
        with TaskStore.open(self.database) as store:
            connection = store.connection
            if connection.execute(
                "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'simulated_calls'"
            ).fetchone() is None:
                return {"calls": [], "next_before": None}
            cursor = connection.execute("""
                SELECT id, started_at, direction, scenario, outcome, consent
                FROM simulated_calls WHERE (? IS NULL OR id < ?) ORDER BY id DESC LIMIT ?
            """, (before, before, _PAGE_SIZE + 1))
            keys = [column[0] for column in cursor.description]
            rows = cursor.fetchall()
            calls = {row[0]: {**dict(zip(keys, row)), "tasks": []} for row in rows[:_PAGE_SIZE]}
            if calls:
                placeholders = ",".join("?" for _ in calls)
                links = connection.execute(f"""
                    SELECT links.call_id, tasks.id, tasks.title, links.created
                    FROM simulated_call_tasks AS links JOIN tasks ON tasks.id = links.task_id
                    WHERE links.call_id IN ({placeholders}) ORDER BY links.rowid
                """, tuple(calls))
                for call_id, task_id, title, created in links:
                    calls[call_id]["tasks"].append({"id": task_id, "title": title, "created": bool(created)})
            return {"calls": list(calls.values()), "next_before": rows[_PAGE_SIZE - 1][0] if len(rows) > _PAGE_SIZE else None}
