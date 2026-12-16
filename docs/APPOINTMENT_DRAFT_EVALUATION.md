# Local appointment draft evaluation

## Workflow

Type a direct Spanish request in Chat, for example `Agenda una revisión el viernes a las 11:00 por 30 minutos`. Kira opens a local preview with the title, start, end, duration, and time zone. Choose **Edit** to revise the fields or **Discard draft** to exit. The dialog clears its fields when closed and leaves the original Chat text available in the composer.

The parser handles one appointment per request. It recognizes today, tomorrow, the day after tomorrow, weekdays, and ISO dates. A weekday means the next matching civil date, including today. A start time that has already passed is rejected. The parser accepts 24-hour times with minutes and times with a.m. or p.m. A bare hour from 1 through 12 opens the editor to clarify the start. The duration accepts whole minutes or hours in typed requests and 1 through 1,440 minutes in the editor. The title, date, time, and duration are required for a preview.

The browser reuses the reminder time resolver to reject skipped or repeated local times. It adds duration to the start instant as elapsed minutes, then formats the start and end in the browser's time zone. Each preview is held in page memory. The Google Calendar read and consent workflow remains independent. [Calendar evaluation](GOOGLE_CALENDAR_EVALUATION.md)

## Local iCalendar export

Select **Download appointment** from the reviewed preview to download `kira-appointment.ics`. The browser writes one event using the exact reviewed start and end instants in UTC. It escapes text delimiters and line breaks in the title and folds UTF-8 lines at 75 octets without splitting a code point. Repeated downloads of the same preview retain the event ID. Editing and reviewing again creates a new export version. The file is for a manual import into a compatible calendar. [iCalendar specification](https://www.rfc-editor.org/rfc/rfc5545.html)

In the passing Edge run with Google Calendar disconnected, the downloaded file contained one event and matched both UTC timestamps shown in the midnight-crossing preview. Repeated downloads matched byte for byte. Editing the duration from 30 to 45 minutes changed the end time and event ID in the next export. The browser made zero API requests in the draft and export flow. The first download took 516 ms from clicking the button to observing the complete file in the test directory. The serializer tests also covered daylight-saving time, UTF-8 accents and emoji, escaped delimiters and line breaks, and invalid values. Import into a third-party calendar remains unverified. [Phase 3 local acceptance](PHASE_3_LOCAL_ACCEPTANCE.md)

## Observed results

On December 15, 2026, six JavaScript unit tests passed with synthetic inputs. They covered missing fields, competing choices, 12-hour and 24-hour input, invalid and past dates, editing duration, a local midnight crossing, and time-zone transitions. In New York, a 60-minute draft starting at 01:30 before the spring transition ended at 03:30 local time. The resolver rejected the skipped 02:30 and the repeated 01:30 in their corresponding transitions.

The Edge 159.0.4402.55 dashboard suite passed on Windows with Node.js 24.24.0 and CPython 3.12.16. From the ordinary Chat composer, the ambiguous input opened the editor with date and duration preserved. After clarification, the preview showed a 23:45 start and a 00:15 end on consecutive dates. Editing the duration to 45 minutes changed the end to 00:30.

The same browser scenario verified plain-text titles, discard and Escape behavior, focus restoration, English and Spanish labels, the 320- and 390-pixel layouts, and zero API requests during the appointment draft. Imported text with the wording of a draft command followed the ordinary Chat route. One local Review-to-preview measurement was 7 ms. All 237 application unit tests passed.

## Reproduce

```powershell
node --test tests/unit/appointment-draft.mjs tests/browser/dashboard.mjs
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
```

The tests use fixed or synthetic text in isolated environments. Browser consent is unnecessary for the appointment preview and export.
