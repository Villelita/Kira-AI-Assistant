"""Session-bound dashboard actions for local call simulations."""

from base64 import b64encode
from dataclasses import asdict, dataclass
from http import HTTPStatus
from secrets import token_urlsafe
from threading import Lock
from time import monotonic

from .simulated_call_audio import SimulatedAudioError, render_call_audio
from .simulated_calls import OUTBOUND_SCENARIOS, SCENARIOS, OutboundPreview, preview_outbound_call
from .speech import LocalSpeech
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


def _scenario(payload: dict, allowed: tuple[str, ...]) -> str:
    if set(payload) != {"scenario"} or payload["scenario"] not in allowed:
        raise DashboardCallError(HTTPStatus.BAD_REQUEST, "callInvalid")
    return payload["scenario"]


class DashboardCalls:
    def __init__(self, speech: LocalSpeech, voice: LocalWhisper, inference_lock: Lock) -> None:
        self._speech = speech
        self._voice = voice
        self._inference_lock = inference_lock
        self._review_lock = Lock()
        self._pending: _Review | None = None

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

    def _run(self, scenario: str | OutboundPreview, *, confirmed: bool = False) -> dict:
        try:
            result = render_call_audio(scenario, confirmed=confirmed, speech=self._speech, whisper=self._voice)
            return {
                **asdict(result.report), "audio": asdict(result.metrics),
                "wav": b64encode(result.wav).decode("ascii") if result.wav else None,
            }
        except SimulatedAudioError:
            raise DashboardCallError(HTTPStatus.BAD_GATEWAY, "callAudioFailed") from None
        finally:
            self._inference_lock.release()

    def inbound(self, payload: dict) -> dict:
        scenario = _scenario(payload, SCENARIOS)
        self._acquire_engine()
        return self._run(scenario)

    def confirm(self, payload: dict, session: str) -> dict:
        if set(payload) != {"review", "confirmed"} or payload["confirmed"] is not True:
            raise DashboardCallError(HTTPStatus.BAD_REQUEST, "callConfirmation")
        with self._review_lock:
            review = self._require_review(payload["review"], session)
            self._acquire_engine()
            self._pending = None
        return self._run(review.preview, confirmed=True)
