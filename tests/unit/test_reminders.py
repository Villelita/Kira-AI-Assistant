import io
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from src.assistant.__main__ import main
from src.assistant.reminders import ReminderError, ReminderStore, absolute_deadline, relative_deadline


NOW = datetime(2026, 12, 9, 22, 30, tzinfo=UTC)


class ReminderDeadlineTests(unittest.TestCase):
    def test_relative_duration_units_and_utc_offsets(self):
        local = datetime.fromisoformat("2026-12-09T16:30:00-06:00")
        for duration, delta in (("1s", timedelta(seconds=1)), ("2m", timedelta(minutes=2)),
                                ("3h", timedelta(hours=3)), ("4d", timedelta(days=4))):
            with self.subTest(duration=duration):
                due = relative_deadline(duration, local)
                self.assertEqual(due, NOW + delta)
                self.assertIs(due.tzinfo, UTC)

    def test_absolute_times_normalize_equivalent_offsets(self):
        for value in ("2026-12-09T16:30:00-06:00", "2026-12-09T22:30Z",
                      "2026-12-10T04:00+05:30"):
            with self.subTest(value=value):
                self.assertEqual(absolute_deadline(value), NOW)
        self.assertEqual(absolute_deadline("2026-12-09T22:30:00.123456Z").microsecond, 123456)

    def test_invalid_dates_durations_and_naive_clocks_are_rejected(self):
        for value in ("2026-12-09", "2026-12-09T22:30", "2026-02-30T22:30Z",
                      "2026-12-09T22:30-06:99", "2026-12-09T22:30+24:00",
                      "0001-01-01T00:00+01:00"):
            with self.subTest(value=value), self.assertRaises(ReminderError):
                absolute_deadline(value)
        for duration in ("0s", "-1s", "1.5m", "10", "3w", "99999999999999d"):
            with self.subTest(duration=duration), self.assertRaises(ReminderError):
                relative_deadline(duration, NOW)
        with self.assertRaises(ReminderError):
            relative_deadline("1s", NOW.replace(tzinfo=None))


class ReminderStoreTests(unittest.TestCase):
    def setUp(self):
        self.database = Path(self.enterContext(tempfile.TemporaryDirectory())) / "synthetic #1.sqlite3"

    def test_persist_before_at_and_after_the_deadline(self):
        with ReminderStore.open(self.database, writable=True) as store:
            first = store.add("Revisar notas", NOW)
            second = store.add("Revisar notas", NOW + timedelta(microseconds=1))
            self.assertNotEqual(first.id, second.id)
            self.assertEqual(store.notify_due(NOW - timedelta(microseconds=1)), [])

        with ReminderStore.open(self.database, writable=True) as store:
            self.assertEqual([r.state for r in store.list_reminders()], ["pending", "pending"])
            notified, = store.notify_due(NOW)
            self.assertEqual(notified.reminder_id, first.id)
            self.assertEqual(datetime.fromisoformat(notified.recorded_at), NOW)
            self.assertEqual(store.notify_due(NOW), [])

        with ReminderStore.open(self.database, writable=True) as store:
            recovered, = store.notify_due(NOW + timedelta(seconds=1))
            self.assertEqual(recovered.reminder_id, second.id)
            self.assertEqual(store.notify_due(NOW + timedelta(seconds=2)), [])

        with ReminderStore.open(self.database) as store:
            self.assertEqual(store.inbox(), [notified, recovered])
            self.assertEqual([r.state for r in store.list_reminders()], ["notified", "notified"])
            with self.assertRaises(sqlite3.OperationalError):
                store.add("Read-only handle", NOW)

    def test_cancellation_excludes_delivery_and_preserves_the_record(self):
        with ReminderStore.open(self.database, writable=True) as store:
            with self.assertRaises(ReminderError):
                store.add("  ", NOW)
            cancelled = store.add("Cancelar este aviso", NOW)
            delivered = store.add("Conservar este aviso", NOW)
            store.cancel(cancelled.id)
            self.assertEqual([n.reminder_id for n in store.notify_due(NOW)], [delivered.id])
            for reminder_id in (cancelled.id, delivered.id, "not-found"):
                with self.subTest(reminder_id=reminder_id), self.assertRaises(ReminderError):
                    store.cancel(reminder_id)
            self.assertEqual({r.id: r.state for r in store.list_reminders()},
                             {cancelled.id: "cancelled", delivered.id: "notified"})

    def test_two_watchers_claim_each_due_reminder_once(self):
        with ReminderStore.open(self.database, writable=True) as store:
            first = store.add("Primer aviso", NOW - timedelta(seconds=1))
            second = store.add("Segundo aviso", NOW)
        ready = Barrier(2, timeout=5)

        def poll():
            with ReminderStore.open(self.database, writable=True) as store:
                ready.wait()
                return store.notify_due(NOW)

        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(poll) for _ in range(2)]
            results = [job.result(timeout=10) for job in jobs]
        self.assertEqual(sorted(map(len, results)), [0, 2])
        with ReminderStore.open(self.database) as store:
            self.assertEqual([n.reminder_id for n in store.inbox()], [first.id, second.id])

    def test_cancellation_and_delivery_resolve_to_one_outcome(self):
        with ReminderStore.open(self.database, writable=True) as store:
            reminder = store.add("Aviso en disputa", NOW)
        ready = Barrier(2, timeout=5)

        def cancel():
            with ReminderStore.open(self.database, writable=True) as store:
                ready.wait()
                try:
                    store.cancel(reminder.id)
                except ReminderError:
                    return False
                return True

        with ThreadPoolExecutor(max_workers=1) as pool:
            job = pool.submit(cancel)
            with ReminderStore.open(self.database, writable=True) as store:
                ready.wait()
                notified = store.notify_due(NOW)
            cancelled = job.result(timeout=10)

        with ReminderStore.open(self.database) as store:
            self.assertNotEqual(cancelled, bool(notified))
            self.assertEqual(store.inbox(), notified)
            self.assertEqual(store.list_reminders()[0].state, "cancelled" if cancelled else "notified")

    def test_failed_batch_rolls_back_state_and_inbox_and_can_retry(self):
        with ReminderStore.open(self.database, writable=True) as store:
            accepted = store.add("Primer aviso", NOW - timedelta(seconds=1))
            rejected = store.add("Segundo aviso", NOW)
            store.connection.execute("""
                CREATE TRIGGER fail_notification BEFORE INSERT ON reminder_inbox
                WHEN EXISTS (SELECT 1 FROM reminder_inbox)
                BEGIN SELECT RAISE(ABORT, 'synthetic inbox failure'); END
            """)
            with self.assertRaises(sqlite3.IntegrityError):
                store.notify_due(NOW)
            self.assertEqual(store.inbox(), [])
            self.assertEqual([r.state for r in store.list_reminders()], ["pending", "pending"])
            store.connection.execute("DROP TRIGGER fail_notification")
            self.assertEqual([n.reminder_id for n in store.notify_due(NOW)], [accepted.id, rejected.id])


class ReminderCliTests(unittest.TestCase):
    def setUp(self):
        self.database = Path(self.enterContext(tempfile.TemporaryDirectory())) / "reminders.sqlite3"

    def command(self, *args):
        output, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            status = main(["--reminder-db", str(self.database), "reminder", *args])
        return status, output.getvalue(), errors.getvalue()

    def test_list_inbox_and_invalid_schedule_do_not_create_database(self):
        self.assertEqual(self.command("list"), (0, "No reminders.\n", ""))
        self.assertEqual(self.command("inbox"), (0, "No reminder notifications.\n", ""))
        status, _, errors = self.command("add", "Revisar índice", "--at", "2026-12-09T16:30")
        self.assertEqual(status, 1)
        self.assertIn("UTC offset", errors)
        self.assertFalse(self.database.exists())

    def test_add_requires_exactly_one_deadline(self):
        for options in ((), ("--in", "5m", "--at", "2026-12-09T22:30Z")):
            with self.subTest(options=options), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                main(["--reminder-db", str(self.database), "reminder", "add", "Aviso", *options])
            self.assertEqual(error.exception.code, 2)
        self.assertFalse(self.database.exists())

    def test_cli_watch_emits_safe_notification_after_commit(self):
        status, output, errors = self.command("add", "Revisar índice\n\x1b[31mNota", "--at", "2000-01-01T00:00Z")
        self.assertEqual((status, errors), (0, ""))
        reminder_id = output.split()[1]
        with patch("src.assistant.__main__.time.sleep", side_effect=KeyboardInterrupt):
            status, output, errors = self.command("watch")
        self.assertEqual(status, 130)
        self.assertIn("Reminder watcher stopped.", errors)
        self.assertIn(f"Reminder due: {reminder_id} | Revisar índice [31mNota\n", output)
        self.assertNotIn("\x1b", output)
        self.assertIn(f"{reminder_id} | notified", self.command("list")[1])
        self.assertIn(reminder_id, self.command("inbox")[1])
        self.assertEqual(self.command("cancel", reminder_id)[0], 1)


if __name__ == "__main__":
    unittest.main()
