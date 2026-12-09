# Local reminder evaluation

On December 7, 2026, the first Phase 3 milestone was evaluated on Windows 11 with the project-managed CPython 3.12.16 and SQLite 3.53.1. The evaluation uses synthetic Spanish reminders, a temporary SQLite database, and the normal `python -m src.assistant` entry point. Watchers run in independent processes. The database and terminal logs are discarded after the run.

## CLI results

| Scenario | Terminal notices | Persisted inbox rows | Observed delay |
| --- | ---: | ---: | --- |
| Stop the watcher and restart it before the deadline | 1 | 1 | 207.4 ms after the deadline |
| Start the watcher with an overdue reminder | 1 | 1 | 185.8 ms from process launch |
| Keep two watchers open until a new reminder becomes due | 1 across both watchers | 1 | 818.9 ms after the deadline |
| Cancel a pending reminder before starting the watcher | 0 | 0 | None |

Later watcher starts did not reprint delivered reminders. The inbox reopened with three rows and the cancelled reminder remained visible in the reminder list with its `cancelled` state. The evaluator samples captured terminal output every 25 ms. The timings are single-run observations, including output capture and sampling. The watcher checks immediately at startup and waits one second between completed polls.

## Automated checks

All 11 reminder tests passed within the 60 application tests. The 5 XOR tests and 8 intent-classification tests also passed. The reminder tests check exact deadline boundaries with an injected UTC instant, invalid dates and durations, equivalent offsets, read-only inspection, restart, terminal rendering, and concurrency. A synthetic inbox write failure in a batch rolled back both the state updates and any inbox inserts. A later poll recorded both reminders once.

## Reproduce

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m scripts.evaluate_reminders
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit -v
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research -v
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research/intent -v
```

The delivery target is the foreground terminal, with a durable inbox for recovery. Timely delivery depends on the watcher running and the machine being awake. The run measures short one-time schedules and process restarts within one Windows session. A watcher that stops after committing the inbox row can be reopened to view the notice via `reminder inbox`.
