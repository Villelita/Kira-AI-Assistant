"""Session-bound dashboard actions for local call simulations."""

import json
import re
from base64 import b64encode
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from functools import partial
from hashlib import sha256
from http import HTTPStatus
from pathlib import Path
from secrets import token_urlsafe
from threading import Lock
from time import monotonic, monotonic_ns
from unicodedata import normalize

from .call_history import CallHistory
from .commitments import Candidate
from .simulated_call_audio import SimulatedAudioError, render_call_audio
from .simulated_calls import OUTBOUND_SCENARIOS, SCENARIOS, CallState, OutboundPreview, preview_outbound_call
from .speech import LocalSpeech
from .tasks import TaskStore
from .voice import LocalWhisper


_REVIEW_SECONDS = 300


class DashboardCallError(Exception):
    def __init__(self, status: HTTPStatus, code: str) -> None:
        super().__init__(code)
        self.status = status


@dataclass(frozen=True)
class _Review:
    token: str
    session: str
    preview: OutboundPreview
    expires: float


@dataclass(frozen=True)
class _TaskReview:
    token: str
    session: str
    call_id: int
    candidates: tuple[Candidate, ...]


def _task_title(candidate: Candidate) -> str:
    return " · ".join(part for part in (candidate.action, candidate.owner, candidate.deadline) if part)


def _task_fingerprint(candidate: Candidate) -> str:
    fields = (candidate.action, candidate.owner, candidate.deadline)
    words = [re.findall(r"[^\W_]+", normalize("NFKC", field or "").casefold()) for field in fields]
    source = "simulated-call:" + json.dumps(words, ensure_ascii=False)
    return sha256(source.encode("utf-8")).hexdigest()


def _scenario(payload: dict, allowed: tuple[str, ...]) -> str:
    if set(payload) != {"scenario"} or payload["scenario"] not in allowed:
        raise DashboardCallError(HTTPStatus.BAD_REQUEST, "callInvalid")
    return payload["scenario"]


class DashboardCalls:
    def __init__(self, speech: LocalSpeech, voice: LocalWhisper, inference_lock: Lock, database: Path) -> None:
        self._speech = speech
        self._voice = voice
        self._inference_lock = inference_lock
        self._review_lock = Lock()
        self._pending: _Review | None = None
        self._task_review: _TaskReview | None = None
        self._database = database
        self.history = CallHistory(database)

    def preview(self, payload: dict, session: str) -> dict:
        preview = preview_outbound_call(_scenario(payload, OUTBOUND_SCENARIOS))
        with self._review_lock:
            token = token_urlsafe(24)
            self._pending = _Review(token, session, preview, monotonic() + _REVIEW_SECONDS)
        return {"review": token, **asdict(preview)}

    def _require_review(self, token: object, session: str) -> _Review:
        review = self._pending
        if review is None or review.session != session or review.token != token or monotonic() >= review.expires:
            raise DashboardCallError(HTTPStatus.CONFLICT, "callReviewExpired")
        return review

    def cancel(self, payload: dict, session: str) -> dict:
        if set(payload) != {"review"}:
            raise DashboardCallError(HTTPStatus.BAD_REQUEST, "callInvalid")
        with self._review_lock:
            self._require_review(payload["review"], session)
            self._pending = None
        return {"cancelled": True}

    def _acquire_engine(self) -> None:
        if not self._inference_lock.acquire(blocking=False):
            raise DashboardCallError(HTTPStatus.CONFLICT, "callEngineBusy")

    def _run(self, scenario: str | OutboundPreview, session: str, *, confirmed: bool = False) -> dict:
        started = datetime.now(UTC)
        try:
            with self._review_lock:
                self._task_review = None
            render_started = monotonic_ns()
            result = render_call_audio(scenario, confirmed=confirmed, speech=self._speech, whisper=self._voice)
            render_ms = (monotonic_ns() - render_started) // 1_000_000 if result.wav else None
            call_id = self.history.record(scenario, started, result.report, render_ms=render_ms)
            report = asdict(result.report)
            if result.report.state == CallState.COMPLETED and result.report.suggestions:
                review = _TaskReview(token_urlsafe(24), session, call_id, result.report.suggestions)
                with self._review_lock:
                    self._task_review = review
                report["task_review"] = review.token
                report["suggestions"] = [{**asdict(item), "title": _task_title(item)} for item in review.candidates]
            return {
                **report, "audio": asdict(result.metrics),
                "wav": b64encode(result.wav).decode("ascii") if result.wav else None,
            }
        except SimulatedAudioError:
            self.history.record(scenario, started, None)
            raise DashboardCallError(HTTPStatus.BAD_GATEWAY, "callAudioFailed") from None
        finally:
            self._inference_lock.release()

    def inbound(self, payload: dict, session: str) -> dict:
        scenario = _scenario(payload, SCENARIOS)
        self._acquire_engine()
        return self._run(scenario, session)

    def confirm(self, payload: dict, session: str) -> dict:
        if set(payload) != {"review", "confirmed"} or payload["confirmed"] is not True:
            raise DashboardCallError(HTTPStatus.BAD_REQUEST, "callConfirmation")
        with self._review_lock:
            review = self._require_review(payload["review"], session)
            self._acquire_engine()
            self._pending = None
        return self._run(review.preview, session, confirmed=True)

    def save_task(self, payload: dict, session: str) -> dict:
        if set(payload) != {"review", "index", "confirmed"} or payload["confirmed"] is not True:
            raise DashboardCallError(HTTPStatus.BAD_REQUEST, "callTaskConfirmation")
        index = payload["index"]
        with self._review_lock:
            review = self._task_review
            if review is None or review.session != session or payload["review"] != review.token:
                raise DashboardCallError(HTTPStatus.CONFLICT, "callTaskReviewExpired")
            if type(index) is not int or not 0 <= index < len(review.candidates):
                raise DashboardCallError(HTTPStatus.BAD_REQUEST, "callTaskMissing")
            candidate = review.candidates[index]
        with TaskStore.open(self._database, writable=True) as store:
            task, created = store.add_from_source(_task_title(candidate), datetime.now(UTC),
                                                  fingerprint=_task_fingerprint(candidate),
                                                  on_saved=partial(self.history.link_task, store.connection, review.call_id))
        return {"task_id": task.id, "created": created}
