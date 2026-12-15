import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlsplit

from src.assistant.calendar import CALENDAR_SCOPE, CalendarError, CalendarWindow, GoogleCalendar, authorize_calendar
from src.assistant.gmail import GMAIL_READ_SCOPE


DAY = {"first": "2026-12-14", "stop": "2026-12-15",
       "start_utc": "2026-12-14T06:00:00Z", "end_utc": "2026-12-15T06:00:00Z"}


def event(key, start, end, title=None, **extra):
    kind = "dateTime" if "T" in start else "date"
    return {"id": key, "summary": title or key, "start": {kind: start}, "end": {kind: end}, **extra}


class CalendarTests(unittest.TestCase):
    def setUp(self):
        self.window = CalendarWindow.from_request(DAY)
        self.calendar = GoogleCalendar("synthetic-only-token")

    def test_civil_and_utc_bounds_are_validated_without_inventing_24_hour_days(self):
        for values in ({"first": "2026-02-30"}, {"stop": "2026-12-24"},
                       {"start_utc": "2026-12-14T06:00:00"}, {"end_utc": "2026-12-14T01:00:00Z"},
                       {"end_utc": "2026-12-17T06:00:00Z"}, {"calendar_id": "elsewhere"}):
            with self.subTest(values=values), self.assertRaisesRegex(CalendarError, "calendarInvalid"):
                CalendarWindow.from_request(DAY | values)
        spring = CalendarWindow.from_request({"first": "2026-03-08", "stop": "2026-03-09",
                                              "start_utc": "2026-03-08T05:00:00Z", "end_utc": "2026-03-09T04:00:00Z"})
        self.assertEqual((spring.end_utc - spring.start_utc).total_seconds() / 3600, 23)

    def test_pages_keep_only_overlapping_instances_and_drop_nonessential_fields(self):
        pages = [
            {"nextPageToken": "next & page", "items": [
                event("ended", "2026-12-13T23:00:00-06:00", "2026-12-14T00:00:00-06:00"),
                event("crosses", "2026-12-13T23:30:00-06:00", "2026-12-14T00:30:00-06:00"),
                event("all-day", "2026-12-14", "2026-12-15", "<b>Holiday</b>", description="private body"),
                {"id": "gone", "status": "cancelled"},
            ]},
            {"items": [
                event("all-day", "2026-12-14", "2026-12-15"),
                event("past-date", "2026-12-13", "2026-12-14"),
                event("next-midnight", "2026-12-15T06:00:00Z", "2026-12-15T07:00:00Z"),
                event("multi-day", "2026-12-12", "2026-12-15"),
            ]},
        ]
        connection = MagicMock()
        responses = [MagicMock(status=200) for _ in pages]
        for response, page in zip(responses, pages, strict=True):
            response.__enter__.return_value = response
            response.read.return_value = json.dumps(page).encode()
        connection.getresponse.side_effect = responses
        with patch("src.assistant.calendar.http.client.HTTPSConnection", return_value=connection) as https:
            items, incomplete = self.calendar.list_events(self.window)
        self.assertFalse(incomplete)
        self.assertEqual([item.title for item in items], ["crosses", "<b>Holiday</b>", "multi-day"])
        self.assertEqual(items[0].start, "2026-12-14T05:30:00Z")
        self.assertEqual((items[1].start, items[1].end, items[1].all_day), ("2026-12-14", "2026-12-15", True))
        self.assertFalse(hasattr(items[1], "description"))
        https.assert_called_with("www.googleapis.com", timeout=15)
        for index, call in enumerate(connection.request.call_args_list):
            verb, target = call.args
            path = urlsplit(target)
            query = parse_qs(path.query)
            self.assertEqual((verb, path.path), ("GET", "/calendar/v3/calendars/primary/events"))
            self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer synthetic-only-token")
            self.assertEqual(query["timeMin"], ["2026-12-13T10:00:00Z"])
            self.assertEqual(query["timeMax"], ["2026-12-15T14:00:00Z"])
            self.assertEqual(query["timeZone"], ["UTC"])
            self.assertEqual(query["singleEvents"], ["true"])
            self.assertNotIn("description", query["fields"][0])
            self.assertEqual(query.get("pageToken"), ["next & page"] if index else None)

    def test_missing_or_capped_rows_are_reported_and_repeated_tokens_fail(self):
        with patch.object(self.calendar, "_get", return_value={"items": [{"id": "missing"}]}):
            self.assertEqual(self.calendar.list_events(self.window), ([], True))
        with patch.object(self.calendar, "_get", return_value={"nextPageToken": "same"}):
            with self.assertRaisesRegex(CalendarError, "calendarUnavailable"):
                self.calendar.list_events(self.window)
        with patch("src.assistant.calendar._MAX_PAGES", 1), \
                patch.object(self.calendar, "_get", return_value={"nextPageToken": "more"}):
            self.assertEqual(self.calendar.list_events(self.window), ([], True))

    def test_http_errors_and_redirects_never_surface_remote_response(self):
        connection = MagicMock()
        for status, error in ((302, "calendarUnavailable"), (401, "calendarExpired"),
                              (403, "calendarAccess"), (429, "calendarLimited")):
            response = MagicMock(status=status)
            response.__enter__.return_value = response
            connection.getresponse.return_value = response
            with self.subTest(status=status), patch("src.assistant.calendar.http.client.HTTPSConnection", return_value=connection):
                with self.assertRaisesRegex(CalendarError, error):
                    self.calendar.list_events(self.window)
            response.read.assert_not_called()

    @unittest.skipUnless(find_spec("google_auth_oauthlib"), "optional Google OAuth group")
    def test_calendar_consent_requests_only_owned_event_read_scope_and_rejects_a_gmail_grant(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        config = directory / "desktop.json"
        config.write_text(json.dumps({"installed": {
            "client_id": "test.apps.googleusercontent.com", "client_secret": "synthetic",
            "auth_uri": "https://accounts.google.com/o/oauth2/auth", "token_uri": "https://oauth2.googleapis.com/token",
        }}), encoding="utf-8")

        def consent(flow, **options):
            self.assertEqual((options["host"], options["port"], options["access_type"]), ("127.0.0.1", 0, "online"))
            flow.redirect_uri = "http://127.0.0.1:54321/"
            url, _ = flow.authorization_url(access_type=options["access_type"], prompt=options["prompt"])
            params = parse_qs(urlsplit(url).query)
            self.assertEqual(params["scope"], [CALENDAR_SCOPE])
            self.assertEqual(params["code_challenge_method"], ["S256"])
            return SimpleNamespace(token="synthetic-only-token", granted_scopes=[CALENDAR_SCOPE])

        target = "google_auth_oauthlib.flow.InstalledAppFlow.run_local_server"
        with patch(target, autospec=True, side_effect=consent):
            self.assertEqual(authorize_calendar(config), "synthetic-only-token")
        with patch(target, return_value=SimpleNamespace(token="synthetic-only-token",
                                                        granted_scopes=[CALENDAR_SCOPE, GMAIL_READ_SCOPE])):
            with self.assertRaisesRegex(CalendarError, "calendarAuth"):
                authorize_calendar(config)
