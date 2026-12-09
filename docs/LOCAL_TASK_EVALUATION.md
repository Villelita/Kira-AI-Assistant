# Local task evaluation

On December 7, 2026, the local task workflow was evaluated on Windows 11 using CPython 3.12.16 and SQLite 3.53.1. The evaluator uses synthetic task titles, a temporary database, and the normal CLI entry point. Each task and reminder command runs in a separate process. The same foreground watcher used in PowerShell delivers notices.

## CLI results

| Scenario | Observed result |
| --- | --- |
| List tasks from a database initialized by the reminder workflow | Empty task list. The existing standalone reminder later delivered. |
| Create tasks with and without deadlines | The task without a deadline appeared as open. The task with an earlier deadline appeared as overdue. |
| Complete a task before its linked deadline | The reminder state became cancelled. Zero terminal notices and zero inbox rows for that reminder after the deadline and a watcher restart. |
| Complete a task after its linked notice arrived | One terminal notice and one persistent inbox row. Reopening the watcher did not repeat delivery. |
| Deliver a standalone reminder in the same run | One terminal notice and one persistent inbox row. |
| Inspect task history after the run | One open task, two completed tasks, and two durable notifications. Repeating completion returned the original completion timestamp. |

The first watcher presented the already-overdue linked notice 185.3 ms after process launch. That observation includes startup, output capture, and the evaluator's 25 ms sampling interval. The run exercises foreground delivery and process restarts within one Windows session.

## Automated checks

All 11 task tests passed within the 71 application tests. The 5 XOR tests and 8 intent-classification tests also passed. The task tests check the exact overdue boundary, optional inputs, idempotent completion, reminder-only schema compatibility, and competing completion and delivery writes. A simulated task-insert failure rolled back its linked reminder. A simulated cancellation failure rolled back task completion, leaving both records eligible for retry.

## Reproduce

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m scripts.evaluate_tasks
& .\.venv\Scripts\python.exe -B -X utf8 -m scripts.evaluate_reminders
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit -v
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research -v
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research/intent -v
```

The tested workflow covers manual task creation and completion with one optional notice at the deadline. Terminal delivery depends on an active foreground watcher. The inbox remains available after it closes.
