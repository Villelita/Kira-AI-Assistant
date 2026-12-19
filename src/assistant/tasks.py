"""Local tasks with optional deadlines, linked reminders, and source fingerprints."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from .reminders import ReminderStore, utc_timestamp


class TaskError(Exception):
    """An invalid or unavailable task."""


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    created_at: str
    due_at: str | None
    completed_at: str | None
    reminder_id: str | None

    def status(self, now: datetime) -> str:
        if self.completed_at is not None:
            return "completed"
        if self.due_at is not None and self.due_at <= utc_timestamp(now):
            return "overdue"
        return "open"


class TaskStore:
    def __init__(self, reminders: ReminderStore) -> None:
        self.reminders = reminders
        self.connection = reminders.connection

    @classmethod
    @contextmanager
    def open(cls, path: Path, *, writable: bool = False) -> Iterator["TaskStore"]:
        with ReminderStore.open(path, writable=writable) as reminders:
            if writable:
                with reminders.connection:
                    reminders.connection.execute("""
                        CREATE TABLE IF NOT EXISTS tasks (
                            id TEXT PRIMARY KEY NOT NULL,
                            title TEXT NOT NULL,
                            created_at TEXT NOT NULL,
                            due_at TEXT,
                            completed_at TEXT,
                            reminder_id TEXT UNIQUE REFERENCES reminders (id)
                        )
                    """)
            yield cls(reminders)

    def add(
        self, title: str, now: datetime, *, due: datetime | None = None, remind: bool = False,
    ) -> Task:
        with self.connection:
            return self._insert_task(title, now, due=due, remind=remind)

    def add_from_source(
        self, title: str, now: datetime, *, fingerprint: str, due: datetime | None = None,
        on_saved: Callable[[Task, bool], None] | None = None,
    ) -> tuple[Task, bool]:
        """Find or create a task and optionally link it within the same transaction."""
        with self.connection:
            # Acquire the write lock before looking for an existing source.
            self.connection.execute("BEGIN IMMEDIATE")
            self.connection.execute("""
                CREATE TABLE IF NOT EXISTS task_sources (
                    fingerprint TEXT PRIMARY KEY NOT NULL,
                    task_id TEXT UNIQUE NOT NULL REFERENCES tasks (id)
                )
            """)
            existing = self.connection.execute("""
                SELECT tasks.id, tasks.title, tasks.created_at, tasks.due_at, tasks.completed_at, tasks.reminder_id
                FROM task_sources JOIN tasks ON tasks.id = task_sources.task_id
                WHERE task_sources.fingerprint = ?
            """, (fingerprint,)).fetchone()
            created = existing is None
            if existing is None:
                task = self._insert_task(title, now, due=due)
                self.connection.execute("INSERT INTO task_sources (fingerprint, task_id) VALUES (?, ?)",
                                        (fingerprint, task.id))
            else:
                task = Task(*existing)
            if on_saved is not None:
                on_saved(task, created)
            return task, created

    def _insert_task(
        self, title: str, now: datetime, *, due: datetime | None = None, remind: bool = False,
    ) -> Task:
        title = title.strip()
        if not title:
            raise TaskError("Enter the task title.")

        created_at = utc_timestamp(now)
        due_at = utc_timestamp(due) if due is not None else None
        reminder_id = None
        if remind:
            if due is None:
                raise TaskError("--remind requires --due-in or --due-at.")
            reminder_id = self.reminders.insert_pending(title, due).id
        task = Task(uuid4().hex, title, created_at, due_at, None, reminder_id)
        self.connection.execute(
            """INSERT INTO tasks (id, title, created_at, due_at, reminder_id)
               VALUES (?, ?, ?, ?, ?)""",
            (task.id, task.title, task.created_at, task.due_at, task.reminder_id),
        )
        return task

    def list_tasks(self, *, include_completed: bool = False) -> list[Task]:
        # A database created by the reminder-only version has no task table yet.
        if self.connection.execute(
            "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'tasks'"
        ).fetchone() is None:
            return []
        rows = self.connection.execute("""
            SELECT id, title, created_at, due_at, completed_at, reminder_id
            FROM tasks
            WHERE completed_at IS NULL OR ?
            ORDER BY completed_at IS NOT NULL, due_at NULLS LAST, created_at, id
        """, (include_completed,))
        return [Task(*row) for row in rows]

    def complete(self, task_id: str, now: datetime) -> Task:
        with self.connection:
            updated = self.connection.execute(
                "UPDATE tasks SET completed_at = ? WHERE id = ? AND completed_at IS NULL",
                (utc_timestamp(now), task_id),
            ).rowcount
            row = self.connection.execute(
                "SELECT id, title, created_at, due_at, completed_at, reminder_id FROM tasks WHERE id = ?",
                (task_id,),
            ).fetchone()
            if row is None:
                raise TaskError("Task not found.")
            task = Task(*row)
            if updated and task.reminder_id is not None:
                self.reminders.cancel_pending(task.reminder_id)
        return task
