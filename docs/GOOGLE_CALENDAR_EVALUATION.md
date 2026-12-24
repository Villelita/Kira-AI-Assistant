# Read-only Google Calendar evaluation

## Scope

The bilingual Calendar tab shows today or the current Monday–Sunday week from the selected account's primary Google calendar. Type `¿Qué tengo hoy?` or `¿Qué citas tengo esta semana?` in Chat to open the same agenda. A direct calendar question uses the read workflow after the owner connects. Imported text follows the ordinary Chat path. The app keeps consent credentials in server memory and visible agenda rows in the page.

## Live setup

1. In the Google Cloud project that owns the existing desktop OAuth client, enable the **Google Calendar API**. Use the project's approved test account while the consent configuration is in Testing. The default desktop client path is `.local/gmail-client.json`. The dashboard's `--client-config` option selects an existing Desktop app JSON at another path. [Google Calendar setup](https://developers.google.com/workspace/calendar/api/quickstart/python)
2. Open the local dashboard and choose **Calendar → Connect Google Calendar**. Select the account and approve the separate `https://www.googleapis.com/auth/calendar.events.owned.readonly` grant. Kira reads the primary calendar. The provider scope covers events on calendars owned by the account. [Google Calendar scopes](https://developers.google.com/workspace/calendar/api/auth)
3. Choose **Today** or **This week**. Use **Disconnect** to clear the local token and the rows in the current page. Provider consent can be managed through Google Account settings.

The existing `gmail` dependency group supplies the shared desktop OAuth library. The launcher detected `google-auth-oauthlib` 1.5.0 in the project environment.

## First live read

On December 19, 2026, the owner granted read-only access from the local Windows dashboard in Chrome. Google rejected the initial agenda request. The Google Cloud console subsequently showed the Calendar API enabled for the existing OAuth project, and both queries succeeded on retry with the same dashboard session.

| View | Displayed range in `America/Mexico_City` | Result |
| --- | --- | --- |
| Today | December 19, 2026 | Zero events and the normal empty agenda message. |
| This week | December 14–20, 2026 | Zero events and the normal empty agenda message. |

This run verified live consent, primary calendar access, the displayed local ranges, and the empty state. It did not include a populated event.

## Populated live read

On December 24, 2026, the owner approved a 15-minute test event on the primary calendar. The fixture was created directly in Google Calendar in Chrome. After the owner reauthorized the local dashboard's read scope, Kira displayed the same title and time interval in **Today** (December 24) and **This week** (December 21–27).

Google Calendar displayed the event in Eastern Time. Kira used the browser's `America/Mexico_City` time zone and displayed both endpoints one hour earlier. Converting both displays to UTC produced the same start and end. The evaluation records no account identifiers, credentials, or event contents. Kira used only its read workflow.

## Method

The browser calculates local midnight boundaries from its time-zone data and sends bounded civil dates and UTC instants to the local API. A timed event overlaps the period when `event.end > period.start` and `event.start < period.end`, using UTC instants. All-day events use date-only values and exclusive end dates. The provider request expands recurring instances, requests only identifiers, titles, status, and start and end fields, and pads the query to cover all-day events evaluated in the Calendar provider's time zone. The adapter filters to the requested range before returning any rows to the page. Pagination is limited to four pages of 100 items and output to 100 rows. The dashboard marks partial results. [Event listing](https://developers.google.com/workspace/calendar/api/v3/reference/events/list) · [Calendar time zones](https://developers.google.com/workspace/calendar/api/concepts/events-calendars)

## Verification

The synthetic provider serves a one-day event, an event that starts before midnight and ends in the next local day, and an event excluded from Today but included in the week. Unit fixtures also cover multi-day events, cancelled records, duplicate or looping pagination, exact query boundaries, OAuth scope widening, read failures, expired credentials, and disconnecting Calendar independently of Gmail.

The browser scenario verified the following behaviors:

- Opening Calendar and asking about the agenda while disconnected did not start a Google read or open consent automatically.
- Today showed the all-day event and the timed event across midnight. This week included the additional fixture. The UI rendered a markup-like title as plain text.
- The browser produced 23-hour and 25-hour local days for the two New York time changes. A repeated-hour event displayed both offsets. Mexico City preserved its Monday boundary and displayed its zone.
- An explicit Calendar question from Chat used the Calendar route without model inference. Imported text with the same wording remained an ordinary Chat message.
- The page worked at 320 and 390 pixels and rendered Spanish and English controls. Disconnect removed the displayed agenda.

The fixtures use synthetic events and simulate provider access. On December 14, 2026, Edge 159.0.4402.55 with Node.js 24.24.0 and CPython 3.12.16 displayed the Today list 50 ms after Connect and the weekly list 54 ms after a typed Chat question. These timings exclude Google network and consent time. The browser suite, 237 application unit tests, and 27 research unit tests passed.

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
node --test tests/browser/dashboard.mjs
```
