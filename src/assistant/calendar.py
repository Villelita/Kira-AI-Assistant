"""Read a bounded agenda from the authenticated user's primary Google calendar."""

import http.client
import json
import re
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from urllib.parse import urlencode

from .google_oauth import GoogleOAuthError, GoogleOAuthUnavailable, authorize_google
from .knowledge import KnowledgeError


CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar.events.owned.readonly"
_HOST = "www.googleapis.com"
_PATH = "/calendar/v3/calendars/primary/events"
_RESPONSE_LIMIT = 512 * 1024
_PAGE_SIZE = 100
_MAX_PAGES = 4
_MAX_EVENTS = 100
_ZONE_MARGIN = timedelta(hours=14)
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_TIMESTAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})"
)


class CalendarError(Exception):
    """A safe Calendar error code for the local dashboard."""


def _civil_date(value: object) -> date:
    if not isinstance(value, str) or not _DATE.fullmatch(value):
        raise ValueError
    return date.fromisoformat(value)


def _instant(value: object) -> datetime:
    if not isinstance(value, str) or not _TIMESTAMP.fullmatch(value):
        raise ValueError
    return datetime.fromisoformat(value).astimezone(UTC)


def _utc_timestamp(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")


@dataclass(frozen=True)
class CalendarWindow:
    first: date
    stop: date
    start_utc: datetime
    end_utc: datetime

    @classmethod
    def from_request(cls, payload: dict) -> "CalendarWindow":
        if set(payload) != {"first", "stop", "start_utc", "end_utc"}:
            raise CalendarError("calendarInvalid")
        try:
            first, stop = _civil_date(payload["first"]), _civil_date(payload["stop"])
            start_utc, end_utc = _instant(payload["start_utc"]), _instant(payload["end_utc"])
            day_count = (stop - first).days
            if (day_count not in {1, 7} or not 2 <= first.year <= stop.year <= 9998 or start_utc >= end_utc
                    or abs(start_utc - datetime.combine(first, time.min, UTC)) > _ZONE_MARGIN
                    or abs(end_utc - datetime.combine(stop, time.min, UTC)) > _ZONE_MARGIN):
                raise ValueError
        except (ValueError, OverflowError):
            raise CalendarError("calendarInvalid") from None
        return cls(first, stop, start_utc, end_utc)


@dataclass(frozen=True)
class CalendarEvent:
    title: str
    start: str
    end: str
    all_day: bool


def _event_in_window(item: dict, window: CalendarWindow) -> CalendarEvent | None:
    raw_start, raw_end = item.get("start"), item.get("end")
    if not isinstance(raw_start, dict) or not isinstance(raw_end, dict):
        raise ValueError
    title = item.get("summary", "")
    if not isinstance(title, str):
        raise ValueError
    title = " ".join(title.split())[:240]
    if "date" in raw_start or "date" in raw_end:
        first, stop = _civil_date(raw_start.get("date")), _civil_date(raw_end.get("date"))
        if first >= stop or "dateTime" in raw_start or "dateTime" in raw_end:
            raise ValueError
        if stop > window.first and first < window.stop:
            return CalendarEvent(title, first.isoformat(), stop.isoformat(), True)
    else:
        start, end = _instant(raw_start.get("dateTime")), _instant(raw_end.get("dateTime"))
        if start >= end:
            raise ValueError
        if end > window.start_utc and start < window.end_utc:
            return CalendarEvent(title, _utc_timestamp(start), _utc_timestamp(end), False)
    return None


def authorize_calendar(client_config: Path) -> str:
    try:
        return authorize_google(client_config, CALENDAR_SCOPE,
                                scope_error="Google did not grant Calendar read permission for owned calendars.")
    except GoogleOAuthUnavailable:
        raise CalendarError("calendarClientUnavailable") from None
    except (GoogleOAuthError, KnowledgeError, OSError):
        raise CalendarError("calendarAuth") from None


class GoogleCalendar:
    def __init__(self, token: str) -> None:
        self._token = token

    def _get(self, params: dict[str, str]) -> dict:
        try:
            with closing(http.client.HTTPSConnection(_HOST, timeout=15)) as connection:
                connection.request("GET", f"{_PATH}?{urlencode(params)}", headers={
                    "Authorization": f"Bearer {self._token}", "Accept": "application/json",
                })
                with connection.getresponse() as response:
                    if response.status != 200:
                        code = {401: "calendarExpired", 403: "calendarAccess", 429: "calendarLimited"}
                        raise CalendarError(code.get(response.status, "calendarUnavailable"))
                    data = response.read(_RESPONSE_LIMIT + 1)
            if len(data) > _RESPONSE_LIMIT:
                raise ValueError
            page = json.loads(data)
            if not isinstance(page, dict):
                raise ValueError
        except (OSError, ValueError, RecursionError, http.client.HTTPException):
            raise CalendarError("calendarUnavailable") from None
        return page

    def list_events(self, window: CalendarWindow) -> tuple[list[CalendarEvent], bool]:
        # Google matches all-day events in the calendar's zone. Cover the possible
        # calendar midnights, then filter the results to the requested civil dates and instants.
        first_possible = datetime.combine(window.first, time.min, UTC) - _ZONE_MARGIN
        last_possible = datetime.combine(window.stop, time.min, UTC) + _ZONE_MARGIN
        params = {
            "timeMin": _utc_timestamp(min(window.start_utc, first_possible)),
            "timeMax": _utc_timestamp(max(window.end_utc, last_possible)),
            "timeZone": "UTC", "singleEvents": "true", "showDeleted": "false", "orderBy": "startTime",
            "maxResults": str(_PAGE_SIZE),
            "fields": "nextPageToken,items(id,status,summary,start(date,dateTime),end(date,dateTime))",
        }
        events = []
        seen_ids = set()
        seen_tokens = set()
        incomplete = False
        for _ in range(_MAX_PAGES):
            page = self._get(params)
            items = page.get("items", [])
            if not isinstance(items, list) or len(items) > _PAGE_SIZE:
                raise CalendarError("calendarUnavailable")
            for item in items:
                if isinstance(item, dict) and item.get("status") == "cancelled":
                    continue
                event_id = item.get("id") if isinstance(item, dict) else None
                if not isinstance(event_id, str) or not event_id or len(event_id) > 1024:
                    incomplete = True
                    continue
                if event_id in seen_ids:
                    continue
                try:
                    event = _event_in_window(item, window)
                except (ValueError, OverflowError):
                    incomplete = True
                    continue
                seen_ids.add(event_id)
                if event is not None:
                    if len(events) == _MAX_EVENTS:
                        return events, True
                    events.append(event)
            if "nextPageToken" not in page:
                return events, incomplete
            token = page["nextPageToken"]
            if not isinstance(token, str) or not 1 <= len(token) <= 1024 or token in seen_tokens:
                raise CalendarError("calendarUnavailable")
            seen_tokens.add(token)
            params["pageToken"] = token
        return events, True
