# Supervised Chat reminder evaluation

## Supported requests

Start a direct Chat message with `Recuérdame` or `Recuerdame`, followed by one deadline and one reminder. The UI is bilingual. The command parser handles Spanish.

| Request | Behavior |
| --- | --- |
| `Recuérdame mañana a las 09:00 revisar el informe` | Resolve 09:00 tomorrow in the browser's time zone. |
| `Recuérdame el 2026-12-20 a las 4 p. m. revisar el informe` | Resolve a specified date with an explicit morning or afternoon time. |
| `Recuérdame en 10 minutos revisar el informe` | Add elapsed seconds, minutes, or hours to the current instant. |
| `Recuérdame mañana a las 9 revisar el informe` | Ask for clarification through the date and time form. |

Calendar days include `hoy`, `mañana`, `pasado mañana`, and `el YYYY-MM-DD`. The preview displays the local time, its UTC offset, and the time-zone name. Invalid calendar dates, elapsed deadlines, and ambiguous or nonexistent wall times need correction. The supported workflow creates one local reminder. The terminal watcher delivers it while the computer is active and the watcher is running.

## Evaluation

The browser test used synthetic input in Edge 159.0.4402.55 on Windows 11 with an Intel Core i5-12500H, Node.js 24.22.3, CPython 3.12.16, and SQLite 3.53.1. Most cases used `America/Mexico_City`. A second set used `America/New_York` to exercise a skipped time and a repeated time during offset changes.

- Edge clarified an ambiguous hour, displayed the review in both interface languages, canceled a reviewed and edited reminder, and sent an OCR draft through Chat without opening an action preview.
- In the two passing Edge runs, the browser displayed the reminder preview in 54 ms and 56 ms. Two button clicks sent one confirmation in each run. The restarted terminal watcher displayed the single notice 629.1 ms and 959.2 ms after its deadline, respectively. Each local inbox held one row for the reminder.
- Unit checks verified that unauthorized requests and preview never create a reminder, and that mismatched, expired, and past confirmations fail. Four concurrent confirmations returned the same reminder and one creation. A synthetic failure during receipt insertion rolled back the reminder and allowed the same confirmation to retry. A different dashboard session could not replay the receipt.
- 215 assistant unit tests, 27 research tests, and the Edge integration suite passed with simulated engines and with real OCR and diagnostic engines. An additional run timed out in the existing native tab capture picker before reaching the reminder tests. The passing real-engine run used the simulated capture source with native OCR. Broader Spanish phrasing and delivery while the computer is asleep remain outside the measured scope.

## Reproduce

Use the local project environment from the repository root. The browser test uses an isolated profile and a temporary reminder database, then starts, stops, and restarts the same CLI watcher used for the local workflow.

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
node --test tests/browser/dashboard.mjs
& .\scripts\make-ocr-fixtures.ps1
$env:DASHBOARD_OCR_FIXTURES = '.local/ocr-eval'
$env:DASHBOARD_REAL_DIAGNOSTICS = '1'
node --test tests/browser/dashboard.mjs
Remove-Item Env:DASHBOARD_OCR_FIXTURES
Remove-Item Env:DASHBOARD_REAL_DIAGNOSTICS
```
