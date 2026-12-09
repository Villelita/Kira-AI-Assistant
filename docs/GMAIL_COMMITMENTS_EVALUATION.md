# Gmail task preview evaluation

The preview was evaluated on Windows 11 with CPython 3.12.16 and the existing Gmail client. The Spanish extractor uses deterministic CPU rules. The [fixture](../tests/fixtures/gmail_commitments_es_v1.json) contains 13 invented email bodies with 10 labeled tasks. Each task was matched by its decoded line number and an action keyword. Owner and deadline text were checked separately for matched tasks.

| Measure | Observed |
| --- | --- |
| Correct task suggestions | 8 |
| Extra suggestions | 1 |
| Missed tasks | 2 |
| Precision | 8 of 9 suggestions (88.9%) |
| Recall | 8 of 10 labeled tasks (80.0%) |
| Correct owner text and deadline text, respectively | 8 of 8 matches each |

The rules missed one polite request and one commitment phrased as `Voy a`. They suggested a conditional review that the fixture labeled as paused. The extractor preserved a pair of competing dates for confirmation and omitted tasks in the recognized quoted and forwarded sections. The measurements describe this small synthetic fixture.

The Windows launcher ran from a separate directory against simulated Gmail responses. Selecting entry 2 retrieved that message's content and displayed the expected task, owner, relative date, and evidence line. The CLI tests cover invalid choices, cancellation, original line numbers, relative and competing dates, an empty inbox, one selected body request, and byte-identical existing task storage.

## HTML-only message follow-up

The owner's screenshot confirmed that numbered selection worked against Gmail. An HTML-only welcome email reported the missing plain-text body, and a promotional message produced an empty suggestion list. The task preview now extracts local text from an eligible HTML body when the plain part is missing, empty, or unreadable. It marks evidence line numbers as lines of the extracted text.

A Windows launcher run with a synthetic HTML-only Gmail response displayed the current task on extracted line 2 and omitted an action inside a block quote. CLI regressions also cover encoded entities, recognized Gmail quote containers, invisible markup, attachments, preferring nonempty plain text, and HTML promotions without tasks. All 167 application tests and 18 research tests passed. The labeled rules scores remained unchanged. Live verification of the HTML fallback is pending.

## Confirmed local saves

The Windows launcher ran from a separate directory with synthetic Gmail responses and a temporary task database. Declining the confirmation left the database absent. Confirming the selected task created one record with the stated deadline converted from 16:30 at UTC−06:00 to 22:30 UTC. A second confirmation returned the existing record. The temporary database contained one task and zero reminders.

The six added regressions cover selected and repeated saves, ambiguous deadlines, cancellation and terminal interruption, concurrent saves, completed tasks, and rollback when insertion of a source fingerprint fails. The rollback test then retries successfully. All 173 application tests and 18 research tests passed. The extraction metrics remained at 88.9% precision and 80.0% recall on the synthetic fixture. Verification with a live owner-selected task is pending.

## Reproduce

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m scripts.evaluate_gmail_commitments
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit -p 'test_gmail.py' -v
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit -p 'test_tasks.py' -v
```
