import io
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier

from src.assistant.__main__ import main
from src.assistant.reminders import ReminderStore
from src.assistant.tasks import TaskError, TaskStore


NOW = datetime(2026, 12, 9, 22, 30, tzinfo=UTC)


class TaskStoreTests(unittest.TestCase):
    def setUp(self):
        self.database = Path(self.enterContext(tempfile.TemporaryDirectory())) / "synthetic #1.sqlite3"

    def test_open_deadline_boundary_and_completed_list(self):
        with TaskStore.open(self.database, writable=True) as store:
            undated = store.add("Revisar notas", NOW)
            due = NOW + timedelta(seconds=1)
            dated = store.add("Revisar presupuesto", NOW, due=due)
            self.assertEqual(undated.status(due), "open")
            self.assertEqual(dated.status(due - timedelta(microseconds=1)), "open")
            self.assertEqual(dated.status(due), "overdue")
            self.assertEqual(store.reminders.list_reminders(), [])
            self.assertEqual(store.list_tasks(), [dated, undated])
            done = store.complete(dated.id, due)

        with TaskStore.open(self.database) as store:
            self.assertEqual(store.list_tasks(), [undated])
            self.assertEqual(store.list_tasks(include_completed=True), [undated, done])
            self.assertEqual(done.status(due), "completed")

    def test_completion_cancels_only_its_pending_reminder_and_is_idempotent(self):
        with TaskStore.open(self.database, writable=True) as store:
            task = store.add("Consultar agenda", NOW, due=NOW, remind=True)
            independent = store.reminders.add("Aviso independiente", NOW)
            done = store.complete(task.id, NOW)
            self.assertEqual(done, store.complete(task.id, NOW + timedelta(seconds=1)))
            self.assertEqual(datetime.fromisoformat(done.completed_at), NOW)
            self.assertEqual([item.reminder_id for item in store.reminders.notify_due(NOW)], [independent.id])
            states = {reminder.id: reminder.state for reminder in store.reminders.list_reminders()}
            self.assertEqual(states, {task.reminder_id: "cancelled", independent.id: "notified"})

    def test_completion_preserves_delivered_notice(self):
        with TaskStore.open(self.database, writable=True) as store:
            task = store.add("Entregar registro", NOW, due=NOW, remind=True)
            delivered = store.reminders.notify_due(NOW)
            self.assertEqual([item.reminder_id for item in delivered], [task.reminder_id])
            store.complete(task.id, NOW + timedelta(seconds=1))
            self.assertEqual(store.reminders.inbox(), delivered)
            self.assertEqual(store.reminders.list_reminders()[0].state, "notified")

    def test_cancelling_a_reminder_leaves_its_task_open(self):
        with TaskStore.open(self.database, writable=True) as store:
            task = store.add("Leer acta", NOW, due=NOW, remind=True)
            store.reminders.cancel(task.reminder_id)
            self.assertEqual(store.list_tasks(), [task])
            self.assertEqual(store.reminders.notify_due(NOW), [])
            self.assertEqual(store.complete(task.id, NOW).status(NOW), "completed")

    def test_completion_and_watcher_commit_one_consistent_outcome(self):
        with TaskStore.open(self.database, writable=True) as store:
            task = store.add("Resolver aviso", NOW, due=NOW, remind=True)
        ready = Barrier(2, timeout=5)

        def poll():
            with ReminderStore.open(self.database, writable=True) as reminders:
                ready.wait()
                return reminders.notify_due(NOW)

        with ThreadPoolExecutor(max_workers=1) as pool:
            job = pool.submit(poll)
            with TaskStore.open(self.database, writable=True) as store:
                ready.wait()
                done = store.complete(task.id, NOW)
            delivered = job.result(timeout=10)

        with TaskStore.open(self.database) as store:
            self.assertEqual(store.list_tasks(include_completed=True), [done])
            self.assertEqual(store.reminders.inbox(), delivered)
            reminder, = store.reminders.list_reminders()
            if delivered:
                self.assertEqual([item.reminder_id for item in delivered], [task.reminder_id])
                self.assertEqual(reminder.state, "notified")
            else:
                self.assertEqual(reminder.state, "cancelled")

    def test_failed_task_insert_rolls_back_its_reminder(self):
        with TaskStore.open(self.database, writable=True) as store:
            store.connection.execute("""
                CREATE TRIGGER fail_task_insert BEFORE INSERT ON tasks
                BEGIN SELECT RAISE(ABORT, 'synthetic task insert failure'); END
            """)
            with self.assertRaises(sqlite3.IntegrityError):
                store.add("Revisar acta", NOW, due=NOW, remind=True)
            self.assertEqual(store.list_tasks(include_completed=True), [])
            self.assertEqual(store.reminders.list_reminders(), [])
            store.connection.execute("DROP TRIGGER fail_task_insert")
            task = store.add("Revisar acta", NOW, due=NOW, remind=True)
            self.assertEqual([item.id for item in store.reminders.list_reminders()], [task.reminder_id])

    def test_failed_cancellation_rolls_back_task_completion(self):
        with TaskStore.open(self.database, writable=True) as store:
            task = store.add("Consultar acta", NOW, due=NOW, remind=True)
            store.connection.execute("""
                CREATE TRIGGER fail_task_reminder_cancellation BEFORE UPDATE ON reminders
                WHEN NEW.state = 'cancelled'
                BEGIN SELECT RAISE(ABORT, 'synthetic cancellation failure'); END
            """)
            with self.assertRaises(sqlite3.IntegrityError):
                store.complete(task.id, NOW)
            self.assertEqual(store.list_tasks(), [task])
            self.assertEqual(store.reminders.list_reminders()[0].state, "pending")
            store.connection.execute("DROP TRIGGER fail_task_reminder_cancellation")
            self.assertEqual(store.complete(task.id, NOW).status(NOW), "completed")
            self.assertEqual(store.reminders.list_reminders()[0].state, "cancelled")

    def test_additive_schema_preserves_existing_reminders_and_inbox(self):
        with ReminderStore.open(self.database, writable=True) as reminders:
            reminders.add("Aviso registrado", NOW)
            delivered = reminders.notify_due(NOW)
            independent = reminders.add("Aviso pendiente", NOW + timedelta(seconds=1))
        with TaskStore.open(self.database) as store:
            self.assertEqual(store.list_tasks(), [])
            self.assertIsNone(store.connection.execute(
                "SELECT name FROM sqlite_schema WHERE name = 'tasks'"
            ).fetchone())
        with TaskStore.open(self.database, writable=True) as store:
            task = store.add("Tarea nueva", NOW, due=NOW, remind=True)
            store.complete(task.id, NOW)
        with ReminderStore.open(self.database, writable=True) as reminders:
            self.assertEqual(reminders.inbox(), delivered)
            recovered = reminders.notify_due(NOW + timedelta(seconds=1))
            self.assertEqual([item.reminder_id for item in recovered], [independent.id])

    def test_invalid_task_inputs_leave_no_task_or_reminder(self):
        with TaskStore.open(self.database, writable=True) as store:
            with self.assertRaises(TaskError):
                store.add("  ", NOW)
            with self.assertRaises(TaskError):
                store.add("Sin fecha", NOW, remind=True)
            with self.assertRaises(TaskError):
                store.complete("missing-id", NOW)
            self.assertEqual(store.list_tasks(include_completed=True), [])
            self.assertEqual(store.reminders.list_reminders(), [])

    def test_concurrent_saves_return_one_task_and_leave_existing_tasks_intact(self):
        with TaskStore.open(self.database, writable=True) as store:
            manual = store.add("Tarea preexistente", NOW)
        ready = Barrier(2, timeout=5)

        def save():
            with TaskStore.open(self.database, writable=True) as store:
                ready.wait()
                return store.add_from_source("Revisar informe", NOW, fingerprint="same-fingerprint")

        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(save)
            second = pool.submit(save)
            task, created = first.result(timeout=10)
            repeated, also_created = second.result(timeout=10)

        self.assertEqual(task, repeated)
        self.assertNotEqual(created, also_created)
        with TaskStore.open(self.database) as store:
            self.assertCountEqual(store.list_tasks(), [manual, task])
            self.assertEqual(store.reminders.list_reminders(), [])

    def test_completed_source_task_is_returned_without_reopening_it(self):
        with TaskStore.open(self.database, writable=True) as store:
            task, created = store.add_from_source("Revisar informe", NOW, fingerprint="stable-source")
            self.assertTrue(created)
            completed = store.complete(task.id, NOW)
            saved, created = store.add_from_source("Revisar informe", NOW, fingerprint="stable-source")
            self.assertEqual((saved, created), (completed, False))
            self.assertEqual(store.list_tasks(), [])
            self.assertEqual(store.list_tasks(include_completed=True), [completed])

    def test_failed_fingerprint_insert_rolls_back_the_task_and_can_be_retried(self):
        with TaskStore.open(self.database, writable=True) as store:
            prior, _ = store.add_from_source("Tarea inicial", NOW, fingerprint="original")
            store.connection.execute("""
                CREATE TRIGGER fail_source_insert BEFORE INSERT ON task_sources
                BEGIN SELECT RAISE(ABORT, 'synthetic fingerprint failure'); END
            """)
            with self.assertRaises(sqlite3.IntegrityError):
                store.add_from_source("Enviar acta", NOW, fingerprint="retry")
            self.assertEqual(store.list_tasks(), [prior])
            store.connection.execute("DROP TRIGGER fail_source_insert")
            saved, created = store.add_from_source("Enviar acta", NOW, fingerprint="retry")
            self.assertTrue(created)
            self.assertCountEqual(store.list_tasks(), [prior, saved])


class TaskCliTests(unittest.TestCase):
    def setUp(self):
        self.database = Path(self.enterContext(tempfile.TemporaryDirectory())) / "tasks.sqlite3"

    def command(self, *args):
        output, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            status = main(["--reminder-db", str(self.database), *args])
        return status, output.getvalue(), errors.getvalue()

    def test_create_list_and_complete_a_linked_task(self):
        status, output, errors = self.command(
            "task", "add", "Revisar índice\n\x1b[31mNota",
            "--due-at", "2000-01-01T00:00-06:00", "--remind",
        )
        self.assertEqual((status, errors), (0, ""))
        created, reminder = output.splitlines()
        task_id = created.removeprefix("Created: ")
        reminder_id, due = reminder.removeprefix("Scheduled reminder: ").split(" | ")
        self.assertEqual(datetime.fromisoformat(due), datetime(2000, 1, 1, 6, tzinfo=UTC))
        output = self.command("task", "list")[1]
        self.assertIn(f"{task_id} | overdue | due {due} | reminder {reminder_id}", output)
        self.assertIn("Revisar índice [31mNota", output)
        self.assertNotIn("\x1b", output)
        done = self.command("task", "done", task_id)
        self.assertEqual(done[0], 0)
        self.assertEqual(self.command("task", "done", task_id), done)
        self.assertEqual(self.command("task", "list"), (0, "No open tasks.\n", ""))
        self.assertIn(f"{task_id} | completed", self.command("task", "list", "--all")[1])
        self.assertIn(f"{reminder_id} | cancelled", self.command("reminder", "list")[1])

    def test_empty_database_and_invalid_deadline(self):
        self.assertEqual(self.command("task", "list"), (0, "No open tasks.\n", ""))
        self.assertEqual(self.command("task", "list", "--all"), (0, "No tasks.\n", ""))
        self.assertEqual(self.command("task", "done", "missing-id")[0], 1)
        self.assertEqual(self.command("task", "add", "Sin zona", "--due-at", "2026-12-09T16:30")[0], 1)
        self.assertFalse(self.database.exists())
        with self.assertRaises(SystemExit) as error:
            self.command("task", "add", "Dos fechas", "--due-in", "5s", "--due-at", "2026-12-09T16:30Z")
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(self.command("task", "add", "Sin fecha", "--remind")[0], 1)
        self.assertEqual(self.command("task", "list"), (0, "No open tasks.\n", ""))


if __name__ == "__main__":
    unittest.main()
