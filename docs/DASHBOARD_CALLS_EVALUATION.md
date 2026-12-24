# Dashboard call simulation evaluation

## Workflow

Open **Calls** in the local dashboard, choose **Inbound** or **Outbound**, and select a built-in scenario. Select **Simulate inbound call** to start an inbound run. An outbound run first displays the fictitious contact, purpose, and scenario. **Confirm simulated dial** submits a session-bound, single-use review that expires after five minutes. **Cancel** closes the review without running the simulation. When the simulation finishes, use the browser's audio controls to play the released WAV. Successful calls with consent show the transcript, source lines, and task suggestions.

The dashboard uses the existing scripted call state machine, Kira's local Supertonic voice, and local Whisper. The provider, contact list, microphone, and telephone network are outside this workflow. The simulated callee's consent is a different event from the owner's authorization to start the outbound call. Declined or withdrawn consent omits caller content. No-answer scenarios omit audio and transcript. The dashboard keeps the final WAV, transcript, and suggestions in the current page.

## Verification

The initial dashboard run passed 288 application tests and 27 research tests. The route tests verify the local session and origin, allowlisted request shapes, unchanged outbound preview, review expiry and cancellation, concurrent confirmation, shared engine contention, and recovery after an audio error. Both Edge variants passed, one with bounded fixture audio and one with the installed call audio engines.

The isolated Edge run used the installed Supertonic and Whisper engines for the call scenarios. In this run, the inbound clip was available after 13.30 seconds and the outbound clip after 13.96 seconds from its confirmation. Both clips decoded in the browser and showed the expected Spanish source-linked task. Playback started only after a user gesture in the browser test. Leaving the tab paused it. The test also verified cancellation without a dial, one dial after a double-click, no audio on a no-answer result, both UI languages, and layout at 320 and 390 pixels. The call workflow issued no Gmail or Calendar requests. Physical speaker output and real provider behavior were outside this test.

## Confirmed task saves

**Save to Tasks** opens the shared task confirmation with the title and source excerpt. Confirming submits the current review and selected suggestion. The task title preserves the owner and stated deadline. A scripted deadline stays as text and does not set a calendar deadline or schedule a reminder.

The local task database stores one source fingerprint per normalized simulated commitment. The action, owner, and deadline determine the fingerprint after Unicode normalization, case folding, and removal of punctuation and extra whitespace. Repeated requests and separate simulations that produce the same normalized commitment return the same task ID, including after restarting the dashboard. A different stated deadline can produce another task. This receipt applies to call suggestions and does not compare them semantically against manually created or Gmail tasks.

The Python regression passed 291 application tests and 27 research tests. The task save checks cover missing confirmation, a different session, invalid selection, stale and withdrawn results, concurrent submissions, restart, and distinct deadlines. An initial native-audio run transcribed a scripted verb incorrectly. The UI only offers saving when the extractor produces a suggestion. The fixture run checks repeatable deduplication independently of recognition variation.

In Edge with bounded fixture audio, closing the confirmation caused no save, two clicks on the confirm button sent one request, and replaying the same commitment left the Tasks count unchanged. One confirmed save updated the Tasks count in 62 ms.

A subsequent Edge run with the installed local speech engines generated a suggestion, saved it to the temporary Tasks database, and returned the existing task when confirmed again. In that run, confirmation to an updated Tasks count took 57 ms. Both browser variants passed.

## Simulated call history

The Calls tab lists dashboard simulations by most recent first. Each row shows the scenario, direction, date, outcome, scripted consent, and tasks explicitly saved from that run. The panel fetches 25 results at a time. It links a repeated commitment to the pre-existing task when the owner confirms the save. The history distinguishes granted, declined, withdrawn, not granted after disclosure, not requested, and unknown after an audio failure. Interrupted runs can show granted consent alongside the interruption outcome, while still releasing no caller content.

SQLite stores the metadata and task links and keeps them across restarts. Task creation or lookup and link creation commit together. The history stores no audio, transcript, report excerpts, unconfirmed suggestions, or access credentials. It starts with new dashboard simulations, including no-answer outcomes and controlled audio failures. Canceled reviews do not represent calls. Previous terminal and dashboard runs remain outside this record because they had no durable call history.

On December 19, 2026, 294 application tests, 27 research tests, 10 JavaScript unit tests, and the integrated Edge dashboard test passed. The browser verified the empty state and confirmed consent, saved and reused task links, canceled outbound previews, no-answer outcomes, language switching, pagination, and identical history after reload. Fixture audio kept those checks reproducible. Backend tests also reopened the dashboard on the same temporary database and injected a link error. The failed transaction left no task or link. Retrying saved one task and one link. No provider was connected.

## Simulated call history filters

**Direction**, **Consent**, and **With saved tasks** can be combined. SQLite selects matching records before pagination so older matches remain visible. Saved tasks include links to tasks created for the current call and links to tasks reused after deduplication. Changing the selection starts a new result list. **Show older calls** preserves the selection.

On December 19, 2026, 295 application tests, 27 research tests, 10 JavaScript unit tests, and the integrated Edge dashboard test passed. The API tests used synthetic calls and a temporary database to verify malformed filters, combined matches beyond the first unfiltered page, and pagination of matching rows. The Edge test verified the Spanish and English no-match messages, filter combinations, clearing the filters, and the Calls view at 320, 390, and 1440 pixels. The test used fixture audio without a telephony provider.

## Simulated call metrics

In **Calls**, choose **Export metrics (CSV)**. The authenticated local endpoint applies the current direction, consent, and saved-task filters to the entire history. The browser downloads `kira-simulated-calls.csv` in UTF-8 and shows a row count. An empty selection produces a message without a file. Each export is a snapshot. Replace the previous file when refreshing the same selection in Power BI.

| Column | Meaning |
| --- | --- |
| `schema_version` | Export format version 1. |
| `simulation_date_utc` | UTC start date in YYYY-MM-DD format. |
| `direction`, `outcome`, `consent` | Fixed categories from the simulation history. |
| `new_tasks`, `reused_tasks` | Counts of distinct confirmed task links, split by whether this call created or reused the task. |
| `render_ms` | Elapsed whole milliseconds for local rendering, including speech synthesis, transcription, and WAV preparation. |

The monotonic timer starts immediately before the audio renderer and stops when it returns. It excludes confirmation, database writes, browser playback, and network time. The field stays blank for earlier records, audio failures, and runs without audio. A zero is a measured duration under one millisecond. For a median, use only measured rows and report their count separately.

On December 24, 2026, 297 application tests, 27 research tests, and 10 JavaScript unit tests passed. The integrated Edge scenario passed with fixture audio and again with the installed Supertonic and Whisper engines. Both runs used a temporary database and an isolated browser profile. The browser checked the downloaded CSV against the matching history, including records beyond the two-row test page. It verified the bilingual controls and empty results. API checks covered legacy storage, malformed input, authentication, multiple tasks on one call, and reused task links.

The installed-engine run exported **28,718 ms** for one inbound simulation and **29,266 ms** for one answered outbound simulation. The no-answer row was blank. The browser observed audio after 28,941 ms and 29,469 ms respectively. These are single observations of scripted local scenarios on the Windows development laptop. They do not establish typical latency or provider performance.

## Reproduce

Run this from the project root with the existing local audio assets available for the second case. The Edge test creates an isolated browser profile and uses synthetic fixtures for all calls.

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
node --test tests/unit/appointment-draft.mjs tests/browser/dashboard.mjs
$env:DASHBOARD_REAL_CALL_AUDIO = '1'
node --test tests/browser/dashboard.mjs
Remove-Item Env:DASHBOARD_REAL_CALL_AUDIO
```
