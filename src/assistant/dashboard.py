"""Local web panel for voice, chat, tasks, and selected Gmail messages."""

import argparse
import json
import re
import sqlite3
import sys
import webbrowser
from collections.abc import Callable
from contextlib import contextmanager, nullcontext
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from hashlib import sha256
from hmac import compare_digest
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from secrets import token_urlsafe
from threading import Event, Lock
from time import monotonic
from typing import Any
from unicodedata import category
from urllib.parse import unquote

from .calendar import CalendarError, CalendarWindow, GoogleCalendar, authorize_calendar
from .call_history import parse_history_query
from .chat import ContextBudgetExceeded, GenerationCancelled, InferenceError, InferenceUnavailable, Turn, respond
from .commitments import Candidate, MAX_CANDIDATES, extract_mail_commitments
from .dashboard_calls import DashboardCallError, DashboardCalls
from .diagnostics import diagnose
from .gmail import GMAIL_READ_SCOPE, MAX_INBOX_RESULTS, GmailError, GmailInbox, authorize_gmail
from .gmail_send import GmailReply, GmailSendError, GmailSender, GmailSendReceipts, authorize_sender, reply_body
from .gmail_tasks import gmail_task_title, save_gmail_task, suggested_deadline
from .image_ocr import MAX_IMAGE_BYTES, OCR_FORMATS, OCR_LANGUAGES, ImageOcrError, LocalImageOcr
from .image_vision import MAX_QUESTION_CHARS, ImageVisionError, LocalImageVision
from .knowledge import KnowledgeError
from .live_voice import LiveVoice, voice_run_id
from .llama import LOCAL_ROOT, LOOPBACK, LocalLlamaCompletion
from .mail import MailError, inspect_mime
from .mail_summary import summarize_mail
from .mcp_documents import DocumentSearchError, search_documents, validate_query
from .reminder_actions import ReminderActionError, ReminderActions
from .reminders import ReminderError, absolute_deadline
from .speech import MAX_REQUEST_BYTES as MAX_SPEECH_REQUEST_BYTES
from .speech import LocalSpeech, SpeechError
from .spoken_reply import SpokenReply
from .tasks import Task, TaskError, TaskStore
from .voice import LANGUAGES, MAX_AUDIO_BYTES, MAX_SECONDS, TIMEOUT_SECONDS as VOICE_TIMEOUT, LocalWhisper, VoiceError
from .web_read import WebReadError, summarize_web_link


_ASSET_ROOT = Path(__file__).with_name("dashboard_assets")
_ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/panel.css": ("panel.css", "text/css; charset=utf-8"),
    "/panel.js": ("panel.js", "text/javascript; charset=utf-8"),
    "/calendar-view.js": ("calendar-view.js", "text/javascript; charset=utf-8"),
    "/reminder-draft.js": ("reminder-draft.js", "text/javascript; charset=utf-8"),
    "/appointment-draft.js": ("appointment-draft.js", "text/javascript; charset=utf-8"),
    "/voice-capture.js": ("voice-capture.js", "text/javascript; charset=utf-8"),
}
_MAX_REQUEST_BYTES = 8192
_DEFAULT_KNOWLEDGE_DB = LOCAL_ROOT / "knowledge.sqlite3"
_GMAIL_SEND_REVIEW_SECONDS = 300
_MAX_GMAIL_REPLY_BYTES = 32 * 1024
_MAX_CHAT_BYTES = 96 * 1024
_CHAT_TURNS = 3
_CHAT_PROMPT_CHARS = 1500
_CHAT_REPLY_CHARS = 4096
_TASK_ID = re.compile(r"[0-9a-f]{32}")
_RUN_ID = re.compile(r"[0-9a-f]{32}")
_SESSION_HEADER = "X-Assistant-Session"
_SPEECH_LANGUAGE_HEADER = "X-Assistant-Speech-Language"
_VOICE_RUN_HEADER = "X-Assistant-Voice-Run"
_IMAGE_LANGUAGE_HEADER = "X-Assistant-Image-Language"
_IMAGE_RUN_HEADER = "X-Assistant-Image-Run"
_IMAGE_QUESTION_HEADER = "X-Assistant-Image-Question"
_CONTENT_POLICY = ("default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src blob:; media-src blob:; "
                   "base-uri 'none'; frame-ancestors 'none'; form-action 'none'")


class PanelError(Exception):
    def __init__(self, status: HTTPStatus, code: str) -> None:
        super().__init__(code)
        self.status = status
        self.code = code


@dataclass(frozen=True)
class _PendingReview:
    token: str
    message_id: str
    content_digest: bytes
    candidates: tuple[Candidate, ...]


@dataclass(frozen=True)
class _PendingSend:
    token: str
    source_review: str
    expires: float
    reply: GmailReply


def _task_data(task: Task, now: datetime) -> dict:
    return {"id": task.id, "title": task.title, "due": task.due_at, "status": task.status(now)}


def _chat_text(value: Any, limit: int) -> str:
    if not isinstance(value, str) or len(value) > limit or not value.strip():
        raise PanelError(HTTPStatus.BAD_REQUEST, "chatInvalid")
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise PanelError(HTTPStatus.BAD_REQUEST, "chatInvalid") from None
    return value.strip()


def _chat_input(payload: dict) -> tuple[str, list[Turn]]:
    prompt = _chat_text(payload.get("prompt"), _CHAT_PROMPT_CHARS)
    history = payload.get("turns", [])
    if not isinstance(history, list) or len(history) > _CHAT_TURNS:
        raise PanelError(HTTPStatus.BAD_REQUEST, "chatInvalid")
    turns = []
    for item in history:
        if not isinstance(item, dict) or set(item) != {"user", "assistant"}:
            raise PanelError(HTTPStatus.BAD_REQUEST, "chatInvalid")
        turns.append(Turn(_chat_text(item["user"], _CHAT_PROMPT_CHARS),
                          _chat_text(item["assistant"], _CHAT_REPLY_CHARS)))
    return prompt, turns


def _chat_run_id(payload: dict) -> str:
    run_id = payload.get("id")
    if not isinstance(run_id, str) or not _RUN_ID.fullmatch(run_id):
        raise PanelError(HTTPStatus.BAD_REQUEST, "chatInvalid")
    return run_id


def _run_chat(prompt: str, turns: list[Turn], emit: Callable[[str], None], cancel: Event | None = None) -> str:
    try:
        engine = LocalLlamaCompletion(cancel=cancel) if cancel is not None else LocalLlamaCompletion()
        return respond(engine, turns, prompt, emit).text.strip()
    except InferenceUnavailable:
        raise PanelError(HTTPStatus.SERVICE_UNAVAILABLE, "chatUnavailable") from None
    except ContextBudgetExceeded:
        raise PanelError(HTTPStatus.UNPROCESSABLE_ENTITY, "chatContext") from None
    except (InferenceError, OSError):
        raise PanelError(HTTPStatus.BAD_GATEWAY, "chatFailed") from None


class Dashboard:
    def __init__(self, database: Path, client_config: Path, *, knowledge_db: Path = _DEFAULT_KNOWLEDGE_DB) -> None:
        self.database = database
        self.client_config = client_config
        self.knowledge_db = knowledge_db
        self.voice = LocalWhisper()
        self.speech = LocalSpeech()
        self.image_ocr = LocalImageOcr()
        self.image_vision = LocalImageVision(self.image_ocr)
        self.reminder_actions = ReminderActions(database)
        self._inference_lock = Lock()
        self.calls = DashboardCalls(self.speech, self.voice, self._inference_lock, database)
        self.live_voice = LiveVoice(self.transcribe)
        self._chat_lock = Lock()
        self._active_chat: tuple[str, Event] | None = None
        self._image_lock = Lock()
        self._active_image: tuple[str, Event] | None = None
        self._gmail_lock = Lock()
        self._calendar_lock = Lock()
        self._web_lock = Lock()
        self._document_lock = Lock()
        self._calendar: GoogleCalendar | None = None
        self._inbox: GmailInbox | None = None
        self._messages: list[dict] = []
        self._review: _PendingReview | None = None
        self._gmail_sender: GmailSender | None = None
        self._pending_send: _PendingSend | None = None
        self._send_receipts = GmailSendReceipts(database)

    def voice_status(self) -> dict:
        return {"ready": self.voice.ready(), "max_seconds": MAX_SECONDS}

    def read_web_link(self, payload: dict) -> dict:
        if set(payload) != {"url"} or not isinstance(payload["url"], str):
            raise PanelError(HTTPStatus.BAD_REQUEST, "webInvalid")
        if not self._web_lock.acquire(blocking=False):
            raise PanelError(HTTPStatus.CONFLICT, "webBusy")
        try:
            return asdict(summarize_web_link(payload["url"]))
        except WebReadError as error:
            code = str(error)
            status = {
                "webInvalid": HTTPStatus.BAD_REQUEST,
                "webSourceBlocked": HTTPStatus.FORBIDDEN,
                "webTimeout": HTTPStatus.GATEWAY_TIMEOUT,
                "webTooLarge": HTTPStatus.UNPROCESSABLE_ENTITY,
                "webFormat": HTTPStatus.UNPROCESSABLE_ENTITY,
                "webNoText": HTTPStatus.UNPROCESSABLE_ENTITY,
            }.get(code, HTTPStatus.BAD_GATEWAY)
            raise PanelError(status, code) from None
        finally:
            self._web_lock.release()

    def search_documents(self, payload: dict) -> dict:
        try:
            query = validate_query(payload)
        except DocumentSearchError as error:
            raise PanelError(HTTPStatus.BAD_REQUEST, str(error)) from None
        if not self._document_lock.acquire(blocking=False):
            raise PanelError(HTTPStatus.CONFLICT, "documentsBusy")
        try:
            return search_documents(self.knowledge_db, query)
        except DocumentSearchError as error:
            code = str(error)
            status = {"documentsNoIndex": HTTPStatus.CONFLICT, "documentsTimeout": HTTPStatus.GATEWAY_TIMEOUT}
            raise PanelError(status.get(code, HTTPStatus.BAD_GATEWAY), code) from None
        finally:
            self._document_lock.release()

    def engine_status(self) -> dict:
        return diagnose(self.voice, self.speech, self.image_ocr, run=False)

    def test_engines(self, payload: dict) -> dict:
        if set(payload) != {"run"} or payload["run"] is not True:
            raise PanelError(HTTPStatus.BAD_REQUEST, "invalidRequest")
        if not self._inference_lock.acquire(blocking=False):
            raise PanelError(HTTPStatus.CONFLICT, "diagnosticsBusy")
        try:
            return diagnose(self.voice, self.speech, self.image_ocr, run=True)
        finally:
            self._inference_lock.release()

    def transcribe(
        self, content: bytes, language: str, *, timeout: int = VOICE_TIMEOUT, cancel: Event | None = None,
    ) -> dict:
        if not self._inference_lock.acquire(blocking=False):
            raise VoiceError("voiceBusy")
        try:
            if cancel is None:
                return {"text": self.voice.transcribe(content, language)}
            if cancel.is_set():
                raise VoiceError("voiceCancelled")
            return {"text": self.voice.transcribe(content, language, timeout=timeout, cancel=cancel)}
        finally:
            self._inference_lock.release()

    def synthesize(self, payload: dict) -> bytes:
        if not self._inference_lock.acquire(blocking=False):
            raise PanelError(HTTPStatus.CONFLICT, "speechBusy")
        try:
            return self.speech.synthesize(payload.get("text"), payload.get("language"))
        except SpeechError as error:
            code = str(error)
            status = {
                "speechInvalid": HTTPStatus.BAD_REQUEST,
                "speechUnavailable": HTTPStatus.SERVICE_UNAVAILABLE,
                "speechTimeout": HTTPStatus.GATEWAY_TIMEOUT,
            }.get(code, HTTPStatus.BAD_GATEWAY)
            raise PanelError(status, code) from None
        finally:
            self._inference_lock.release()

    def recognize_image(self, content: bytes, mime: str, language: str) -> dict:
        if not self._inference_lock.acquire(blocking=False):
            raise PanelError(HTTPStatus.CONFLICT, "imageBusy")
        try:
            return {"text": self.image_ocr.recognize(content, mime, language)}
        except ImageOcrError as error:
            code = str(error)
            status = {
                "imageInvalid": HTTPStatus.BAD_REQUEST,
                "imageDimensions": HTTPStatus.UNPROCESSABLE_ENTITY,
                "imageNoText": HTTPStatus.UNPROCESSABLE_ENTITY,
                "imageTextLimit": HTTPStatus.UNPROCESSABLE_ENTITY,
                "imageUnavailable": HTTPStatus.SERVICE_UNAVAILABLE,
                "imageTimeout": HTTPStatus.GATEWAY_TIMEOUT,
            }.get(code, HTTPStatus.BAD_GATEWAY)
            raise PanelError(status, code) from None
        finally:
            self._inference_lock.release()

    def chat(self, payload: dict) -> dict:
        prompt, turns = _chat_input(payload)
        if not self._inference_lock.acquire(blocking=False):
            raise PanelError(HTTPStatus.CONFLICT, "chatBusy")
        try:
            return {"text": _run_chat(prompt, turns, lambda _: None)}
        finally:
            self._inference_lock.release()

    def ask_image(
        self, content: bytes, mime: str, question: str, language: str, run_id: str, start: Callable[[], None],
    ) -> dict:
        if not self._inference_lock.acquire(blocking=False):
            raise PanelError(HTTPStatus.CONFLICT, "imageBusy")
        cancel = Event()
        with self._image_lock:
            self._active_image = (run_id, cancel)
        try:
            start()
            try:
                text = self.image_vision.answer(content, mime, question, language, cancel=cancel)
                terminal = {"type": "done", "text": text}
            except GenerationCancelled:
                terminal = {"type": "cancelled"}
            except ImageVisionError as error:
                terminal = {"type": "error", "error": str(error)}
        finally:
            with self._image_lock:
                cancelled = cancel.is_set()
                self._active_image = None
            self._inference_lock.release()
        return {"type": "cancelled"} if cancelled else terminal

    def cancel_image(self, payload: dict) -> dict:
        run_id = payload.get("id")
        if not isinstance(run_id, str) or not _RUN_ID.fullmatch(run_id):
            raise PanelError(HTTPStatus.BAD_REQUEST, "imageQuestionInvalid")
        with self._image_lock:
            active = self._active_image
            if active is None or active[0] != run_id:
                return {"cancelled": False}
            active[1].set()
            return {"cancelled": True}

    def stream_chat(self, payload: dict, start: Callable[[], None], emit: Callable[[dict], None]) -> dict:
        prompt, turns = _chat_input(payload)
        run_id = _chat_run_id(payload)
        language = payload.get("speech_language")
        if language is not None and (not isinstance(language, str) or language not in LANGUAGES):
            raise PanelError(HTTPStatus.BAD_REQUEST, "speechInvalid")
        if not self._inference_lock.acquire(blocking=False):
            raise PanelError(HTTPStatus.CONFLICT, "chatBusy")
        cancel = Event()
        write_lock = Lock()

        def send(event: dict) -> None:
            with write_lock:
                emit(event)

        with self._chat_lock:
            self._active_chat = (run_id, cancel)
        try:
            start()
            try:
                audio = SpokenReply(self.speech, language, cancel, send) if language is not None else nullcontext()
                with audio as spoken:
                    def forward(part: str) -> None:
                        send({"type": "delta", "text": part})
                        if spoken is not None:
                            spoken.add(part)

                    text = _run_chat(prompt, turns, forward, cancel)
                    if spoken is not None:
                        send({"type": "text_done"})
                        spoken.finish(text)
                terminal = {"type": "done", "text": text}
            except GenerationCancelled:
                terminal = {"type": "cancelled"}
            except PanelError as error:
                terminal = {"type": "error", "error": error.code}
        finally:
            with self._chat_lock:
                cancelled = cancel.is_set()
                self._active_chat = None
            self._inference_lock.release()
        return {"type": "cancelled"} if cancelled and terminal["type"] != "error" else terminal

    def cancel_chat(self, payload: dict) -> dict:
        run_id = _chat_run_id(payload)
        with self._chat_lock:
            active = self._active_chat
            if active is None or active[0] != run_id:
                return {"cancelled": False}
            active[1].set()
            return {"cancelled": True}

    def list_tasks(self) -> dict:
        now = datetime.now(UTC)
        if not self.database.is_file():
            return {"tasks": []}
        with TaskStore.open(self.database) as store:
            return {"tasks": [_task_data(task, now) for task in store.list_tasks(include_completed=True)]}

    def add_task(self, payload: dict) -> dict:
        title = payload.get("title")
        title = " ".join(title.split()) if isinstance(title, str) else ""
        if not 1 <= len(title) <= 240 or any(category(char) in {"Cc", "Cs"} for char in title):
            raise PanelError(HTTPStatus.BAD_REQUEST, "taskTitle")
        due_text = payload.get("due")
        due = None
        if due_text is not None:
            if not isinstance(due_text, str):
                raise PanelError(HTTPStatus.BAD_REQUEST, "taskDate")
            try:
                due = absolute_deadline(due_text)
            except ReminderError:
                raise PanelError(HTTPStatus.BAD_REQUEST, "taskDate") from None
        now = datetime.now(UTC)
        with TaskStore.open(self.database, writable=True) as store:
            return _task_data(store.add(title, now, due=due), now)

    def complete_task(self, payload: dict) -> dict:
        task_id = payload.get("id")
        if not isinstance(task_id, str) or not _TASK_ID.fullmatch(task_id) or not self.database.is_file():
            raise PanelError(HTTPStatus.NOT_FOUND, "taskMissing")
        now = datetime.now(UTC)
        with TaskStore.open(self.database, writable=True) as store:
            return _task_data(store.complete(task_id, now), now)

    def _gmail_operation(self, operation: Callable[[], dict]) -> dict:
        if not self._gmail_lock.acquire(blocking=False):
            raise PanelError(HTTPStatus.CONFLICT, "gmailBusy")
        try:
            return operation()
        except GmailError:
            self._clear_gmail()
            raise PanelError(HTTPStatus.BAD_GATEWAY, "gmailUnavailable") from None
        except GmailSendError as error:
            code = str(error)
            status = {
                "gmailSendBody": HTTPStatus.BAD_REQUEST, "gmailSendConfirm": HTTPStatus.BAD_REQUEST,
                "gmailSendExpired": HTTPStatus.CONFLICT, "gmailSendUnknown": HTTPStatus.CONFLICT,
                "gmailSendAlready": HTTPStatus.CONFLICT, "gmailSendAccount": HTTPStatus.FORBIDDEN,
                "gmailSendPermission": HTTPStatus.FORBIDDEN, "gmailSendIneligible": HTTPStatus.UNPROCESSABLE_ENTITY,
            }.get(code, HTTPStatus.BAD_GATEWAY)
            raise PanelError(status, code) from None
        finally:
            self._gmail_lock.release()

    @contextmanager
    def _calendar_operation(self):
        if not self._calendar_lock.acquire(blocking=False):
            raise PanelError(HTTPStatus.CONFLICT, "calendarBusy")
        try:
            yield
        except CalendarError as error:
            code = str(error)
            if code == "calendarExpired":
                self._calendar = None
            status = {
                "calendarInvalid": HTTPStatus.BAD_REQUEST, "calendarAccess": HTTPStatus.FORBIDDEN,
                "calendarExpired": HTTPStatus.CONFLICT, "calendarLimited": HTTPStatus.TOO_MANY_REQUESTS,
            }.get(code, HTTPStatus.BAD_GATEWAY)
            raise PanelError(status, code) from None
        finally:
            self._calendar_lock.release()

    def calendar_status(self) -> dict:
        return {"connected": self._calendar is not None}

    def connect_calendar(self, payload: dict) -> dict:
        if payload:
            raise PanelError(HTTPStatus.BAD_REQUEST, "calendarInvalid")
        with self._calendar_operation():
            if self._calendar is None:
                if not self.client_config.is_file():
                    raise PanelError(HTTPStatus.CONFLICT, "calendarConfig")
                self._calendar = GoogleCalendar(authorize_calendar(self.client_config))
            return self.calendar_status()

    def disconnect_calendar(self, payload: dict) -> dict:
        if payload:
            raise PanelError(HTTPStatus.BAD_REQUEST, "calendarInvalid")
        with self._calendar_operation():
            self._calendar = None
            return self.calendar_status()

    def calendar_events(self, payload: dict) -> dict:
        with self._calendar_operation():
            window = CalendarWindow.from_request(payload)
            if self._calendar is None:
                raise PanelError(HTTPStatus.CONFLICT, "calendarDisconnected")
            events, incomplete = self._calendar.list_events(window)
            return {"events": [asdict(event) for event in events], "incomplete": incomplete}

    def _clear_gmail(self) -> dict:
        self._inbox = None
        self._messages = []
        self._review = None
        self._pending_send = None
        self._gmail_sender = None
        return self._gmail_status()

    def _gmail_status(self) -> dict:
        return {"connected": self._inbox is not None, "messages": self._messages}

    def gmail_status(self) -> dict:
        return self._gmail_operation(self._gmail_status)

    def _connect(self) -> dict:
        if self._inbox is None:
            if not self.client_config.is_file():
                raise PanelError(HTTPStatus.CONFLICT, "gmailConfig")
            token = authorize_gmail(self.client_config, scope=GMAIL_READ_SCOPE)
            self._inbox = GmailInbox(token)
        self._review = None
        self._pending_send = None
        self._messages = [
            {"id": entry.message_id, "sender": entry.sender, "subject": entry.subject,
             "received": entry.received_at.isoformat() if entry.received_at else None}
            for entry in self._inbox.list_recent(MAX_INBOX_RESULTS)
        ]
        return self._gmail_status()

    def connect(self, _: dict) -> dict:
        return self._gmail_operation(self._connect)

    def disconnect(self, _: dict) -> dict:
        return self._gmail_operation(self._clear_gmail)

    def _review_message(self, payload: dict) -> dict:
        self._review = None
        self._pending_send = None
        message_id = payload.get("id")
        if self._inbox is None or not any(entry["id"] == message_id for entry in self._messages):
            raise PanelError(HTTPStatus.NOT_FOUND, "gmailMessageMissing")
        content = self._inbox.read_message(message_id)
        preview = inspect_mime(content, f"Gmail message {message_id}", allow_html=True)
        subject = dict(preview.headers)["Subject"]
        summary = summarize_mail(subject, preview.body_lines)
        extracted = extract_mail_commitments(preview.body_lines).candidates
        candidates = extracted[:MAX_CANDIDATES]
        review = _PendingReview(token_urlsafe(24), message_id, sha256(content).digest(), candidates)
        self._review = review
        suggestions = []
        for candidate in candidates:
            due = suggested_deadline(candidate.deadline)
            suggestions.append({"title": gmail_task_title(candidate), "evidence": candidate.evidence,
                                "line": candidate.line, "owner": candidate.owner,
                                "deadline": candidate.deadline, "due": due.isoformat() if due else None})
        return {"id": message_id, "review": review.token, "subject": subject, "html": preview.body_from_html,
                "body_issue": bool(preview.body_issue), "summary": [asdict(excerpt) for excerpt in summary.excerpts],
                "review_lines": summary.review_lines, "suggestions": suggestions,
                "suggestion_limit": MAX_CANDIDATES if len(extracted) > MAX_CANDIDATES else None}

    def review_message(self, payload: dict) -> dict:
        return self._gmail_operation(lambda: self._review_message(payload))

    def _save_suggestion(self, payload: dict) -> dict:
        index = payload.get("index")
        review = self._review
        if review is None or payload.get("review") != review.token:
            raise PanelError(HTTPStatus.CONFLICT, "gmailReviewExpired")
        if payload.get("confirmed") is not True:
            raise PanelError(HTTPStatus.BAD_REQUEST, "gmailConfirmation")
        if type(index) is not int or not 0 <= index < len(review.candidates):
            raise PanelError(HTTPStatus.BAD_REQUEST, "gmailSuggestionMissing")
        task, created = save_gmail_task(self.database, review.candidates[index], message_id=review.message_id,
                                       content_digest=review.content_digest)
        return {"task": _task_data(task, datetime.now(UTC)), "created": created}

    def save_suggestion(self, payload: dict) -> dict:
        return self._gmail_operation(lambda: self._save_suggestion(payload))

    def _preview_send(self, payload: dict) -> dict:
        review = self._review
        if set(payload) != {"review", "body"} or review is None or payload.get("review") != review.token or self._inbox is None:
            raise GmailSendError("gmailSendExpired")
        self._pending_send = None
        body = reply_body(payload["body"])
        thread, headers = self._inbox.reply_metadata(review.message_id)
        account = self._inbox.account_email()
        reply = GmailReply.prepare(review.message_id, thread, headers, account, body)
        self._send_receipts.check(reply)
        if self._gmail_sender is None or self._gmail_sender.email.casefold() != reply.sender.casefold():
            self._gmail_sender = authorize_sender(self.client_config, reply.sender)
        pending = _PendingSend(token_urlsafe(24), review.token, monotonic() + _GMAIL_SEND_REVIEW_SECONDS, reply)
        self._pending_send = pending
        return {"confirmation": pending.token, "sender": reply.sender, "recipient": reply.recipient,
                "subject": reply.subject, "body": reply.body}

    def preview_send(self, payload: dict) -> dict:
        return self._gmail_operation(lambda: self._preview_send(payload))

    def _cancel_send(self, payload: dict) -> dict:
        pending = self._pending_send
        if set(payload) != {"confirmation"} or pending is None or payload.get("confirmation") != pending.token:
            raise GmailSendError("gmailSendExpired")
        self._pending_send = None
        return {"cancelled": True}

    def cancel_send(self, payload: dict) -> dict:
        return self._gmail_operation(lambda: self._cancel_send(payload))

    def _confirm_send(self, payload: dict) -> dict:
        if set(payload) != {"confirmation", "confirmed"} or payload.get("confirmed") is not True:
            raise GmailSendError("gmailSendConfirm")
        pending, review, sender = self._pending_send, self._review, self._gmail_sender
        if pending is None or review is None or sender is None or payload["confirmation"] != pending.token:
            raise GmailSendError("gmailSendExpired")
        self._pending_send = None
        if monotonic() >= pending.expires or pending.source_review != review.token:
            raise GmailSendError("gmailSendExpired")
        attempt = token_urlsafe(18)
        self._send_receipts.reserve(attempt, pending.reply)
        try:
            message_id = sender.send(pending.reply)
        except GmailSendError as error:
            code = str(error)
            if code == "gmailSendPermission":
                self._gmail_sender = None
            try:
                self._send_receipts.finish(attempt, "unknown" if code == "gmailSendUnknown" else "rejected")
            except sqlite3.Error:
                raise GmailSendError("gmailSendUnknown") from None
            raise
        try:
            self._send_receipts.finish(attempt, "sent", message_id)
        except sqlite3.Error:
            raise GmailSendError("gmailSendUnknown") from None
        return {"sent": True}

    def confirm_send(self, payload: dict) -> dict:
        return self._gmail_operation(lambda: self._confirm_send(payload))


class DashboardServer(ThreadingHTTPServer):
    def __init__(self, panel: Dashboard, port: int = 0) -> None:
        self.panel = panel
        self.session_key = token_urlsafe(32)
        super().__init__((LOOPBACK, port), _DashboardRequest)
        self.host_header = f"{LOOPBACK}:{self.server_port}"
        self.origin = f"http://{self.host_header}"

    @property
    def start_url(self) -> str:
        return f"{self.origin}/#{self.session_key}"


class _DashboardRequest(BaseHTTPRequestHandler):
    server: DashboardServer

    def setup(self) -> None:
        self.request.settimeout(15)
        super().setup()

    def log_message(self, *_: Any) -> None:
        pass

    def _begin_response(self, status: HTTPStatus, mime: str, length: int | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", mime)
        if length is not None:
            self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", _CONTENT_POLICY)
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "microphone=(self), display-capture=(self)")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()

    def _send(self, status: HTTPStatus, data: bytes, mime: str) -> None:
        self._begin_response(status, mime, len(data))
        self.wfile.write(data)

    def _write_event(self, event: dict) -> None:
        self.wfile.write((json.dumps(event, ensure_ascii=True) + "\n").encode("utf-8"))
        self.wfile.flush()

    def _begin_event_stream(self) -> None:
        self.close_connection = True
        self._begin_response(HTTPStatus.OK, "application/x-ndjson; charset=utf-8")
        self._write_event({"type": "started"})

    def _json(self, status: HTTPStatus, payload: dict) -> None:
        data = json.dumps(payload, ensure_ascii=True).encode("utf-8")
        self._send(status, data, "application/json; charset=utf-8")

    def _authorize_request(self) -> None:
        origins = self.headers.get_all("Origin") or []
        if (self.headers.get_all("Host") != [self.server.host_header]
                or (origins and origins != [self.server.origin])
                or self.headers.get("Sec-Fetch-Site") == "cross-site"):
            raise PanelError(HTTPStatus.FORBIDDEN, "origin")
        if self.path.startswith("/api/"):
            supplied = self.headers.get_all(_SESSION_HEADER) or []
            if len(supplied) != 1 or not supplied[0].isascii() or not compare_digest(supplied[0], self.server.session_key):
                raise PanelError(HTTPStatus.UNAUTHORIZED, "session")

    def _read_body(self, mime: str, limit: int) -> bytes:
        lengths = self.headers.get_all("Content-Length") or []
        if (self.headers.get_all("Transfer-Encoding") or len(lengths) != 1
                or not re.fullmatch(r"[0-9]{1,7}", lengths[0]) or not 0 < int(lengths[0]) <= limit
                or len(self.headers.get_all("Content-Type") or []) != 1 or self.headers.get_content_type() != mime):
            raise PanelError(HTTPStatus.BAD_REQUEST, "invalidRequest")
        length = int(lengths[0])
        data = self.rfile.read(length)
        if len(data) != length:
            raise PanelError(HTTPStatus.BAD_REQUEST, "invalidRequest")
        return data

    def _read_json(self, limit: int = _MAX_REQUEST_BYTES) -> dict:
        try:
            data = json.loads(self._read_body("application/json", limit).decode("utf-8"))
        except (UnicodeError, ValueError, RecursionError):
            raise PanelError(HTTPStatus.BAD_REQUEST, "invalidRequest") from None
        if not isinstance(data, dict):
            raise PanelError(HTTPStatus.BAD_REQUEST, "invalidRequest")
        return data

    def _ask_image(self) -> None:
        languages = self.headers.get_all(_IMAGE_LANGUAGE_HEADER) or []
        runs = self.headers.get_all(_IMAGE_RUN_HEADER) or []
        questions = self.headers.get_all(_IMAGE_QUESTION_HEADER) or []
        mime = self.headers.get_content_type()
        if (len(languages) != 1 or languages[0] not in OCR_LANGUAGES or mime not in OCR_FORMATS
                or len(runs) != 1 or not _RUN_ID.fullmatch(runs[0])):
            raise PanelError(HTTPStatus.BAD_REQUEST, "imageInvalid")
        if len(questions) != 1 or len(questions[0]) > MAX_QUESTION_CHARS * 12 or not questions[0].isascii():
            raise PanelError(HTTPStatus.BAD_REQUEST, "imageQuestionInvalid")
        try:
            question = unquote(questions[0], errors="strict").strip()
        except UnicodeError:
            raise PanelError(HTTPStatus.BAD_REQUEST, "imageQuestionInvalid") from None
        if not question or len(question) > MAX_QUESTION_CHARS:
            raise PanelError(HTTPStatus.BAD_REQUEST, "imageQuestionInvalid")
        answer = self.server.panel.ask_image(self._read_body(mime, MAX_IMAGE_BYTES), mime, question,
                                             languages[0], runs[0], self._begin_event_stream)
        self._write_event(answer)

    def _dispatch(self) -> None:
        self._authorize_request()
        panel = self.server.panel
        if self.command == "GET":
            path, _, query = self.path.partition("?")
            if path in {"/api/calls/history", "/api/calls/metrics"}:
                try:
                    filters = parse_history_query(query)
                except ValueError as exc:
                    raise PanelError(HTTPStatus.BAD_REQUEST, "invalidRequest") from exc
                if path == "/api/calls/metrics":
                    if filters.pop("before") is not None:
                        raise PanelError(HTTPStatus.BAD_REQUEST, "invalidRequest")
                    result = panel.calls.history.export_metrics(**filters)
                else:
                    result = panel.calls.history.list(**filters)
                self._json(HTTPStatus.OK, result)
                return
            asset = _ASSETS.get(self.path)
            if asset is not None:
                name, mime = asset
                self._send(HTTPStatus.OK, (_ASSET_ROOT / name).read_bytes(), mime)
                return
            route = {
                "/api/tasks": panel.list_tasks, "/api/gmail": panel.gmail_status, "/api/voice": panel.voice_status,
                "/api/calendar": panel.calendar_status,
                "/api/diagnostics": panel.engine_status,
            }.get(self.path)
            if route is not None:
                self._json(HTTPStatus.OK, route())
                return
        if self.command == "POST":
            reminder_action = {
                "/api/chat/reminders/preview": panel.reminder_actions.preview,
                "/api/chat/reminders/confirm": panel.reminder_actions.confirm,
                "/api/chat/reminders/cancel": panel.reminder_actions.cancel,
            }.get(self.path)
            if reminder_action is not None:
                self._json(HTTPStatus.OK, reminder_action(self._read_json(), self.server.session_key))
                return
            call_action = {
                "/api/calls/outbound/preview": panel.calls.preview, "/api/calls/outbound/confirm": panel.calls.confirm,
                "/api/calls/outbound/cancel": panel.calls.cancel,
                "/api/calls/inbound": panel.calls.inbound, "/api/calls/tasks/save": panel.calls.save_task,
            }.get(self.path)
            if call_action is not None:
                self._json(HTTPStatus.OK, call_action(self._read_json(), self.server.session_key))
                return
            if self.path == "/api/image/ocr":
                languages = self.headers.get_all(_IMAGE_LANGUAGE_HEADER) or []
                mime = self.headers.get_content_type()
                if len(languages) != 1 or languages[0] not in OCR_LANGUAGES or mime not in OCR_FORMATS:
                    raise PanelError(HTTPStatus.BAD_REQUEST, "imageInvalid")
                image = self._read_body(mime, MAX_IMAGE_BYTES)
                self._json(HTTPStatus.OK, panel.recognize_image(image, mime, languages[0]))
                return
            if self.path == "/api/image/ask":
                self._ask_image()
                return
            if self.path == "/api/image/cancel":
                self._json(HTTPStatus.OK, panel.cancel_image(self._read_json()))
                return
            if self.path == "/api/speech/synthesize":
                self._send(HTTPStatus.OK, panel.synthesize(self._read_json(MAX_SPEECH_REQUEST_BYTES)), "audio/wav")
                return
            if self.path == "/api/chat":
                self._json(HTTPStatus.OK, panel.chat(self._read_json(_MAX_CHAT_BYTES)))
                return
            if self.path == "/api/chat/stream":
                terminal = panel.stream_chat(self._read_json(_MAX_CHAT_BYTES), self._begin_event_stream, self._write_event)
                self._write_event(terminal)
                return
            if self.path == "/api/chat/cancel":
                self._json(HTTPStatus.OK, panel.cancel_chat(self._read_json()))
                return
            if self.path == "/api/voice/transcribe":
                languages = self.headers.get_all(_SPEECH_LANGUAGE_HEADER) or []
                if len(languages) != 1 or languages[0] not in LANGUAGES:
                    raise PanelError(HTTPStatus.BAD_REQUEST, "voiceAudio")
                audio = self._read_body("audio/wav", MAX_AUDIO_BYTES)
                self._json(HTTPStatus.OK, panel.transcribe(audio, languages[0]))
                return
            voice_action = {
                "/api/voice/live/partial": panel.live_voice.partial,
                "/api/voice/live/finish": panel.live_voice.finish,
            }.get(self.path)
            if voice_action is not None:
                runs = self.headers.get_all(_VOICE_RUN_HEADER) or []
                if len(runs) != 1:
                    raise PanelError(HTTPStatus.BAD_REQUEST, "invalidRequest")
                run_id = voice_run_id(runs[0])
                self._json(HTTPStatus.OK, voice_action(run_id, self._read_body("audio/wav", MAX_AUDIO_BYTES)))
                return
            if self.path == "/api/gmail/reply/preview":
                self._json(HTTPStatus.OK, panel.preview_send(self._read_json(_MAX_GMAIL_REPLY_BYTES)))
                return
            post = {
                "/api/voice/live/start": panel.live_voice.start, "/api/voice/live/cancel": panel.live_voice.cancel,
                "/api/diagnostics": panel.test_engines,
                "/api/chat/web": panel.read_web_link,
                "/api/chat/documents": panel.search_documents,
                "/api/tasks/add": panel.add_task, "/api/tasks/complete": panel.complete_task,
                "/api/calendar/connect": panel.connect_calendar, "/api/calendar/disconnect": panel.disconnect_calendar,
                "/api/calendar/events": panel.calendar_events,
                "/api/gmail/connect": panel.connect, "/api/gmail/disconnect": panel.disconnect,
                "/api/gmail/review": panel.review_message, "/api/gmail/save": panel.save_suggestion,
                "/api/gmail/reply/cancel": panel.cancel_send,
                "/api/gmail/reply/confirm": panel.confirm_send,
            }.get(self.path)
            if post is not None:
                self._json(HTTPStatus.OK, post(self._read_json()))
                return
        raise PanelError(HTTPStatus.NOT_FOUND, "notFound")

    def _handle(self) -> None:
        try:
            try:
                self._dispatch()
            except PanelError as error:
                self._json(error.status, {"error": error.code})
            except DashboardCallError as error:
                self._json(error.status, {"error": str(error)})
            except VoiceError as error:
                code = str(error)
                status = {
                    "voiceAudio": HTTPStatus.UNPROCESSABLE_ENTITY,
                    "voiceTooShort": HTTPStatus.UNPROCESSABLE_ENTITY,
                    "voiceNoSpeech": HTTPStatus.UNPROCESSABLE_ENTITY,
                    "voiceUnavailable": HTTPStatus.SERVICE_UNAVAILABLE,
                    "voiceTimeout": HTTPStatus.GATEWAY_TIMEOUT,
                    "voiceBusy": HTTPStatus.CONFLICT,
                    "voiceLiveClosed": HTTPStatus.CONFLICT,
                    "voiceCancelled": HTTPStatus.CONFLICT,
                }.get(code, HTTPStatus.INTERNAL_SERVER_ERROR)
                self._json(status, {"error": code})
            except ReminderActionError as error:
                code = str(error)
                status = (HTTPStatus.CONFLICT if code in {"reminderReviewExpired", "reminderAlreadySaved"}
                          else HTTPStatus.BAD_REQUEST)
                self._json(status, {"error": code})
            except TaskError:
                self._json(HTTPStatus.NOT_FOUND, {"error": "taskMissing"})
            except MailError:
                self._json(HTTPStatus.UNPROCESSABLE_ENTITY, {"error": "gmailBody"})
            except KnowledgeError:
                self._json(HTTPStatus.CONFLICT, {"error": "gmailConfig"})
            except (OSError, sqlite3.Error):
                self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "localError"})
        except (ConnectionError, TimeoutError):
            pass

    def do_GET(self) -> None:
        self._handle()

    def do_POST(self) -> None:
        self._handle()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Open the local assistant dashboard.")
    parser.add_argument("--reminder-db", type=Path, default=LOCAL_ROOT / "reminders.sqlite3")
    parser.add_argument("--client-config", type=Path, default=LOCAL_ROOT / "gmail-client.json")
    parser.add_argument("--knowledge-db", type=Path, default=_DEFAULT_KNOWLEDGE_DB)
    parser.add_argument("--port", type=int, default=8765, metavar="PORT")
    parser.add_argument("--no-browser", action="store_true", help="print the local link without opening a browser")
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("--port must be from 0 to 65535")
    try:
        panel = Dashboard(args.reminder_db, args.client_config, knowledge_db=args.knowledge_db)
        with DashboardServer(panel, args.port) as server:
            print("Panel local del asistente / Local assistant dashboard", flush=True)
            print(server.start_url, flush=True)
            if not args.no_browser:
                try:
                    webbrowser.open(server.start_url)
                except (OSError, webbrowser.Error):
                    pass
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except OSError:
        print("Could not start the local dashboard.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
