"""Local metadata and confirmed task links for simulated calls."""

import csv
import re
from datetime import UTC, datetime
from io import StringIO
from pathlib import Path
from sqlite3 import Connection, DataError
from urllib.parse import parse_qs

from .reminders import utc_timestamp
from .simulated_calls import CallReport, CallState, OutboundPreview
from .tasks import Task, TaskStore


_PAGE_SIZE = 25
_DIRECTIONS = {"inbound", "outbound"}
_CONSENTS = {"granted", "declined", "withdrawn", "not_granted", "not_requested", "unknown"}
_OUTCOMES = {state.value for state in CallState} | {"audio_failed"}
_METRIC_FIELDS = ("schema_version", "simulation_date_utc", "direction", "outcome", "consent",
                  "new_tasks", "reused_tasks", "render_ms")
_FILTERS = """
    WHERE (:direction IS NULL OR direction = :direction)
      AND (:consent IS NULL OR consent = :consent)
      AND (NOT :has_tasks OR EXISTS (SELECT 1 FROM simulated_call_tasks WHERE call_id = simulated_calls.id))
"""


def parse_history_query(query: str) -> dict:
    fields = parse_qs(query, keep_blank_values=True, strict_parsing=True, max_num_fields=4)
    if fields.keys() - {"before", "direction", "consent", "has_tasks"} or any(len(values) != 1 for values in fields.values()):
        raise ValueError("Unexpected or repeated call history parameter.")
    before, direction, consent, has_tasks = (
        fields.get(name, [None])[0] for name in ("before", "direction", "consent", "has_tasks")
    )
    if before is not None and re.fullmatch(r"[1-9][0-9]{0,17}", before) is None:
        raise ValueError("Invalid call history cursor.")
    if (direction is not None and direction not in _DIRECTIONS
            or consent is not None and consent not in _CONSENTS
            or has_tasks not in {None, "1"}):
        raise ValueError("Invalid call history filter.")
    return {"before": int(before) if before else None, "direction": direction,
            "consent": consent, "has_tasks": has_tasks == "1"}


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


def _has_history(connection: Connection) -> bool:
    return connection.execute(
        "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'simulated_calls'"
    ).fetchone() is not None


def _has_render_time(connection: Connection) -> bool:
    return any(column[1] == "render_ms" for column in connection.execute("PRAGMA table_info(simulated_calls)"))


class CallHistory:
    def __init__(self, database: Path) -> None:
        self.database = database

    def record(self, scenario: str | OutboundPreview, started: datetime, report: CallReport | None,
               *, render_ms: int | None = None) -> int:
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
                    consent TEXT NOT NULL,
                    render_ms INTEGER CHECK (render_ms >= 0)
                )
            """)
            if not _has_render_time(connection):
                connection.execute("ALTER TABLE simulated_calls ADD COLUMN render_ms INTEGER CHECK (render_ms >= 0)")
            connection.execute("""
                CREATE TABLE IF NOT EXISTS simulated_call_tasks (
                    call_id INTEGER NOT NULL REFERENCES simulated_calls (id),
                    task_id TEXT NOT NULL REFERENCES tasks (id),
                    created INTEGER NOT NULL CHECK (created IN (0, 1)),
                    PRIMARY KEY (call_id, task_id)
                )
            """)
            inserted = connection.execute("""
                INSERT INTO simulated_calls (started_at, direction, scenario, outcome, consent, render_ms)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (utc_timestamp(started), "outbound" if outbound else "inbound",
                  scenario.scenario if outbound else scenario, str(report.state) if report else "audio_failed",
                  _consent(report), render_ms))
            return inserted.lastrowid

    @staticmethod
    def link_task(connection: Connection, call_id: int, task: Task, created: bool) -> None:
        connection.execute("""
            INSERT INTO simulated_call_tasks (call_id, task_id, created) VALUES (?, ?, ?)
            ON CONFLICT (call_id, task_id) DO NOTHING
        """, (call_id, task.id, created))

    def list(self, before: int | None = None, *, direction: str | None = None,
             consent: str | None = None, has_tasks: bool = False) -> dict:
        if not self.database.is_file():
            return {"calls": [], "next_before": None}
        with TaskStore.open(self.database) as store:
            connection = store.connection
            if not _has_history(connection):
                return {"calls": [], "next_before": None}
            cursor = connection.execute(f"""
                SELECT id, started_at, direction, scenario, outcome, consent
                FROM simulated_calls {_FILTERS}
                  AND (:before IS NULL OR id < :before)
                ORDER BY id DESC LIMIT :limit
            """, {"before": before, "direction": direction, "consent": consent, "has_tasks": has_tasks,
                  "limit": _PAGE_SIZE + 1})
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

    def export_metrics(self, *, direction: str | None, consent: str | None, has_tasks: bool) -> dict:
        empty = {"count": 0, "csv": ""}
        if not self.database.is_file():
            return empty
        with TaskStore.open(self.database) as store:
            connection = store.connection
            if not _has_history(connection):
                return empty
            duration = "render_ms" if _has_render_time(connection) else "NULL"
            rows = connection.execute(f"""
                SELECT started_at, direction, outcome, consent, COALESCE(new_tasks, 0),
                       COALESCE(reused_tasks, 0), {duration}
                FROM simulated_calls
                LEFT JOIN (
                    SELECT call_id, SUM(created) AS new_tasks, COUNT(*) - SUM(created) AS reused_tasks
                    FROM simulated_call_tasks GROUP BY call_id
                ) AS links ON links.call_id = simulated_calls.id
                {_FILTERS}
                ORDER BY id DESC
            """, {"direction": direction, "consent": consent, "has_tasks": has_tasks})
            output = StringIO(newline="")
            writer = csv.writer(output)
            writer.writerow(_METRIC_FIELDS)
            count = 0
            for started, direction, outcome, consent, new, reused, render_ms in rows:
                if direction not in _DIRECTIONS or outcome not in _OUTCOMES or consent not in _CONSENTS:
                    raise DataError("Invalid call categories.")
                if render_ms is not None and (type(render_ms) is not int or render_ms < 0):
                    raise DataError("Invalid processing time.")
                try:
                    day = datetime.fromisoformat(started).astimezone(UTC).date()
                except (ValueError, TypeError, OverflowError) as exc:
                    raise DataError("Invalid call date.") from exc
                writer.writerow((1, day, direction, outcome, consent, new, reused, render_ms))
                count += 1
            return {"count": count, "csv": output.getvalue()} if count else empty
