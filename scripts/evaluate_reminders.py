"""Exercise the reminder CLI with temporary storage and independent processes."""

import json
import os
import sqlite3
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep


READY = "Watching for reminders."


def cli(database: Path, *arguments: str, python: str = sys.executable) -> list[str]:
    return [python, "-B", "-X", "utf8", "-m", "src.assistant", "--reminder-db", str(database),
            *arguments]


def run(database: Path, *arguments: str) -> str:
    result = subprocess.run(cli(database, "reminder", *arguments), capture_output=True, encoding="utf-8", timeout=15)
    result.check_returncode()
    return result.stdout


@contextmanager
def watcher(database: Path, name: str) -> Iterator[Path]:
    log = database.parent / f"{name}.log"
    # Launch the actual Windows interpreter so termination stops the watcher itself.
    python = str(Path(sys.base_prefix) / "python.exe") if os.name == "nt" else sys.executable
    with log.open("wb") as output, subprocess.Popen(
        cli(database, "reminder", "watch", python=python), stdin=subprocess.DEVNULL,
        stdout=output, stderr=subprocess.STDOUT,
    ) as process:
        try:
            yield log
            if process.poll() is not None:
                raise RuntimeError(f"The watcher stopped early. {log.read_text(encoding='utf-8')}")
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=5)


def matching_lines(prefix: str, *logs: Path) -> list[str]:
    return [
        line
        for log in logs
        for line in log.read_text(encoding="utf-8", errors="replace").splitlines()
        if line.startswith(prefix)
    ]


def wait_for_line(prefix: str, *logs: Path) -> datetime:
    timeout = monotonic() + 12
    while monotonic() < timeout:
        if matching_lines(prefix, *logs):
            return datetime.now(UTC)
        sleep(0.025)
    raise RuntimeError(f"Timed out waiting for {prefix!r} in {', '.join(log.name for log in logs)}.")


def schedule(database: Path, text: str, flag: str, value: str) -> tuple[str, datetime]:
    saved = run(database, "add", text, flag, value).strip().removeprefix("Scheduled: ")
    reminder_id, due = saved.split(" | ")
    return reminder_id, datetime.fromisoformat(due)


def check(condition: bool, description: str) -> None:
    if not condition:
        raise RuntimeError(description)


def milliseconds(later: datetime, earlier: datetime) -> float:
    return round((later - earlier).total_seconds() * 1000, 1)


def evaluate(database: Path) -> dict:
    with watcher(database, "initial") as initial:
        wait_for_line(READY, initial)
        first_id, first_due = schedule(database, "Revisar índice del taller", "--in", "5s")
    first_notice = f"Reminder due: {first_id} | Revisar índice del taller"
    check(not matching_lines(first_notice, initial), "The initial watcher delivered before its restart.")

    with watcher(database, "restarted") as restarted:
        ready_at = wait_for_line(READY, restarted)
        check(ready_at < first_due, "The watcher must restart before the deadline.")
        first_seen = wait_for_line(first_notice, restarted)
        check(first_seen >= first_due, "The first reminder arrived early.")

    earlier = (datetime.now(UTC) - timedelta(seconds=2)).astimezone(timezone(timedelta(hours=-6)))
    overdue_id, overdue_due = schedule(database, "Leer notas pendientes", "--at", earlier.isoformat())
    cancelled_id, _ = schedule(database, "Omitir aviso de prueba", "--at", earlier.isoformat())
    check(cancelled_id in run(database, "cancel", cancelled_id), "The cancel command did not confirm the ID.")

    overdue_start = datetime.now(UTC)
    check(overdue_due < overdue_start, "The overdue fixture is still in the future.")
    with watcher(database, "overdue") as overdue:
        overdue_seen = wait_for_line(f"Reminder due: {overdue_id} | Leer notas pendientes", overdue)

    with watcher(database, "concurrent-a") as left, watcher(database, "concurrent-b") as right:
        wait_for_line(READY, left)
        wait_for_line(READY, right)
        shared_id, shared_due = schedule(database, "Revisar aviso concurrente", "--in", "2s")
        shared_seen = wait_for_line(f"Reminder due: {shared_id} | Revisar aviso concurrente", left, right)
        check(shared_seen >= shared_due, "The concurrent reminder arrived early.")
        sleep(1.25)

    logs = initial, restarted, overdue, left, right
    counts = {
        label: len(matching_lines(f"Reminder due: {reminder_id} |", *logs))
        for label, reminder_id in (
            ("restart", first_id), ("overdue", overdue_id), ("concurrent", shared_id), ("cancelled", cancelled_id)
        )
    }
    check(counts == {"restart": 1, "overdue": 1, "concurrent": 1, "cancelled": 0},
          f"Unexpected terminal deliveries: {counts}")
    inbox_ids = [line.split(" | ")[0] for line in run(database, "inbox").splitlines()]
    check(inbox_ids == [first_id, overdue_id, shared_id], f"Unexpected persisted notifications: {inbox_ids}")
    states = {fields[0]: fields[1] for fields in
              (line.split(" | ", 2) for line in run(database, "list").splitlines())}
    check(states == {first_id: "notified", overdue_id: "notified", shared_id: "notified", cancelled_id: "cancelled"},
          f"Unexpected reminder states: {states}")

    return {
        "python": sys.version.split()[0],
        "sqlite": sqlite3.sqlite_version,
        "terminal_deliveries": counts,
        "inbox_rows_after_restart": len(inbox_ids),
        "restart_terminal_delay_from_deadline_ms": milliseconds(first_seen, first_due),
        "overdue_terminal_delay_from_process_launch_ms": milliseconds(overdue_seen, overdue_start),
        "concurrent_terminal_delay_from_deadline_ms": milliseconds(shared_seen, shared_due),
    }


def main() -> None:
    with TemporaryDirectory() as temporary:
        report = evaluate(Path(temporary) / "synthetic reminders.sqlite3")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
