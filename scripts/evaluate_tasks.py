"""Evaluate manual tasks and linked notifications through the local CLI."""

import json
import sqlite3
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep

from scripts.evaluate_reminders import (
    READY, check, cli, matching_lines, milliseconds, run, schedule, wait_for_line, watcher,
)


PAST_DEADLINE = "2000-01-01T00:00-06:00"


def task_command(database: Path, *arguments: str) -> str:
    result = subprocess.run(cli(database, "task", *arguments), capture_output=True, encoding="utf-8", timeout=15)
    result.check_returncode()
    return result.stdout


def add_linked_task(database: Path, title: str, flag: str, value: str) -> tuple[str, str, datetime]:
    task, reminder = task_command(database, "add", title, flag, value, "--remind").splitlines()
    reminder_id, deadline = reminder.removeprefix("Scheduled reminder: ").split(" | ")
    return task.removeprefix("Created: "), reminder_id, datetime.fromisoformat(deadline)


def evaluate(database: Path) -> dict:
    independent_id, _ = schedule(database, "Aviso independiente", "--at", PAST_DEADLINE)
    check(task_command(database, "list") == "No open tasks.\n", "The reminder-only database could not be listed.")
    undated_id = task_command(database, "add", "Ordenar notas").strip().removeprefix("Created: ")
    delivered_task, delivered_id, _ = add_linked_task(database, "Revisar minuta", "--due-at", PAST_DEADLINE)
    listing = task_command(database, "list")
    check(f"{undated_id} | open | Ordenar notas" in listing and f"{delivered_task} | overdue" in listing,
          f"The open list is missing an expected task state: {listing}")

    silent_task, silent_id, silent_due = add_linked_task(database, "Cerrar borrador", "--due-in", "4s")
    completed = task_command(database, "done", silent_task)
    check(completed.startswith(f"Completed: {silent_task} |"), f"Unexpected completion: {completed}")
    check(datetime.now(UTC) < silent_due, "The suppressed task must be completed before its deadline.")

    started = datetime.now(UTC)
    with watcher(database, "first-watch") as first:
        wait_for_line(READY, first)
        delivered_at = wait_for_line(f"Reminder due: {delivered_id} | Revisar minuta", first)
        wait_for_line(f"Reminder due: {independent_id} | Aviso independiente", first)

    task_command(database, "done", delivered_task)
    check(completed == task_command(database, "done", silent_task), "Repeating completion changed its result.")
    with watcher(database, "second-watch") as second:
        wait_for_line(READY, second)
        sleep(max(0, (silent_due - datetime.now(UTC)).total_seconds()) + 1.1)

    counts = {
        label: len(matching_lines(f"Reminder due: {reminder_id} |", first, second))
        for label, reminder_id in (
            ("completed_before_due", silent_id), ("completed_after_delivery", delivered_id),
            ("independent", independent_id),
        )
    }
    check(counts == {"completed_before_due": 0, "completed_after_delivery": 1, "independent": 1},
          f"Unexpected terminal deliveries: {counts}")
    inbox = run(database, "inbox").splitlines()
    check({line.split(" | ")[0] for line in inbox} == {delivered_id, independent_id} and len(inbox) == 2,
          f"Unexpected persisted notifications: {inbox}")
    check(f"{silent_id} | cancelled" in run(database, "list"), "The pending linked reminder was not cancelled.")
    open_tasks = task_command(database, "list").splitlines()
    check(open_tasks == [f"{undated_id} | open | Ordenar notas"], f"Unexpected open tasks: {open_tasks}")
    all_tasks = task_command(database, "list", "--all")
    check(f"{delivered_task} | completed" in all_tasks and f"{silent_task} | completed" in all_tasks,
          f"The history is missing completed tasks: {all_tasks}")

    return {
        "python": sys.version.split()[0],
        "sqlite": sqlite3.sqlite_version,
        "terminal_deliveries": counts,
        "inbox_rows_after_completion_and_restart": len(inbox),
        "open_tasks": len(open_tasks),
        "completed_tasks": 2,
        "linked_notice_observed_from_watcher_start_ms": milliseconds(delivered_at, started),
    }


def main() -> None:
    with TemporaryDirectory() as temporary:
        report = evaluate(Path(temporary) / "synthetic schedule.sqlite3")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
