"""Run deterministic, synthetic calls through authorization and consent boundaries."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from .commitments import MAX_CANDIDATES, Candidate, extract_with_rules


DISCLOSURE = (
    "Soy Kira, un asistente de inteligencia artificial. ¿Aceptas que transcriba esta llamada "
    "y use el texto para preparar un resumen y sugerir tareas?"
)
_FIXTURE_CONTACT = "fixture-irene"
_AUTHORIZED_CONTACTS = frozenset({_FIXTURE_CONTACT})
_OUTBOUND_PURPOSE = "confirmar el envío del material del taller"
_OUTBOUND_DISCLOSURE = (
    f"Hola, habla Kira, un asistente de inteligencia artificial. Llamo para {_OUTBOUND_PURPOSE}. "
    "¿Aceptas que transcriba esta llamada para preparar un resumen y sugerir tareas?"
)
_MAX_TURNS = 24
_MAX_TURN_CHARS = 500


class CallState(StrEnum):
    IDLE = "idle"
    READY_TO_DIAL = "ready_to_dial"
    DIALING = "dialing"
    AWAITING_DISCLOSURE = "awaiting_disclosure"
    AWAITING_CONSENT = "awaiting_consent"
    CONSENTED = "consented"
    COMPLETED = "completed"
    UNAUTHORIZED = "unauthorized"
    DECLINED = "declined"
    WITHDRAWN = "withdrawn"
    DISCONNECTED = "disconnected"
    ENDED_WITHOUT_CONSENT = "ended_without_consent"
    CANCELLED_BEFORE_DIAL = "cancelled_before_dial"
    NO_ANSWER = "no_answer"


_TERMINAL = frozenset({CallState.COMPLETED, CallState.UNAUTHORIZED, CallState.DECLINED,
                       CallState.WITHDRAWN, CallState.DISCONNECTED, CallState.ENDED_WITHOUT_CONSENT,
                       CallState.CANCELLED_BEFORE_DIAL, CallState.NO_ANSWER})


@dataclass(frozen=True)
class CallEvent:
    sequence: int
    kind: str
    value: str = ""


@dataclass(frozen=True)
class AuditEntry:
    sequence: int
    event: str
    state: CallState
    outcome: str


@dataclass(frozen=True)
class CallExcerpt:
    line: int
    text: str


@dataclass(frozen=True)
class CallReport:
    state: CallState
    disclosure: str | None
    audit: tuple[AuditEntry, ...]
    transcript: tuple[str, ...] = ()
    summary: tuple[CallExcerpt, ...] = ()
    suggestions: tuple[Candidate, ...] = ()


@dataclass(frozen=True)
class OutboundPreview:
    scenario: str
    contact: str
    purpose: str


class CallMedia(Protocol):
    def disclose(self, text: str) -> None: ...

    def transcribe(self, fixture: str) -> str: ...

    def discard(self) -> None: ...


class _SimulatedCall:
    def __init__(self, media: CallMedia | None, *, outbound: bool = False) -> None:
        self._media = media
        self._outbound = outbound
        self._announcement = _OUTBOUND_DISCLOSURE if outbound else DISCLOSURE
        self._state = CallState.IDLE
        self._sequence = 0
        self._disclosed = False
        self._dialogue: list[str] = []
        self._audit: list[AuditEntry] = []

    def accept(self, event: CallEvent) -> None:
        if event.sequence <= self._sequence:
            outcome = "stale_or_duplicate"
        elif event.sequence != self._sequence + 1:
            outcome = "out_of_order"
        else:
            self._sequence = event.sequence
            outcome = self._transition(event)
        self._audit.append(AuditEntry(event.sequence, event.kind, self._state, outcome))

    def _transition(self, event: CallEvent) -> str:
        if self._state in _TERMINAL:
            return "call_closed"
        if self._outbound and self._state in {CallState.IDLE, CallState.READY_TO_DIAL, CallState.DIALING}:
            return self._outbound_transition(event)
        if event.kind == "incoming" and not self._outbound and self._state == CallState.IDLE:
            if event.value not in _AUTHORIZED_CONTACTS:
                return self._close(CallState.UNAUTHORIZED, "contact_denied")
            self._state = CallState.AWAITING_DISCLOSURE
            return "contact_authorized"
        if event.kind == "disclosure" and self._state == CallState.AWAITING_DISCLOSURE:
            if self._media is not None:
                self._media.disclose(self._announcement)
            self._disclosed = True
            self._state = CallState.AWAITING_CONSENT
            return "ai_disclosed"
        if event.kind == "consent_granted" and self._state == CallState.AWAITING_CONSENT:
            self._state = CallState.CONSENTED
            return "consent_granted"
        if event.kind == "consent_declined" and self._state == CallState.AWAITING_CONSENT:
            return self._close(CallState.DECLINED, "consent_declined")
        if event.kind == "consent_withdrawn" and self._state == CallState.CONSENTED:
            return self._close(CallState.WITHDRAWN, "dialogue_discarded")
        if event.kind == "dialogue":
            return self._accept_dialogue(event.value)
        if self._state != CallState.IDLE:
            if event.kind == "disconnect":
                return self._close(CallState.DISCONNECTED, "dialogue_discarded")
            if event.kind == "hangup":
                if self._state != CallState.CONSENTED:
                    return self._close(CallState.ENDED_WITHOUT_CONSENT, "no_consent")
                self._state = CallState.COMPLETED
                return "ready_for_review"
        return "invalid_transition"

    def _outbound_transition(self, event: CallEvent) -> str:
        if self._state == CallState.IDLE:
            if event.kind == "outbound_cancelled":
                return self._close(CallState.CANCELLED_BEFORE_DIAL, "owner_did_not_confirm")
            if event.kind == "outbound_denied":
                return self._close(CallState.UNAUTHORIZED, "preview_denied")
            if event.kind == "outbound_confirmed" and event.value == _FIXTURE_CONTACT:
                self._state = CallState.READY_TO_DIAL
                return "owner_confirmed"
        if self._state == CallState.READY_TO_DIAL and event.kind == "dial":
            self._state = CallState.DIALING
            return "simulated_dial_started"
        if self._state == CallState.DIALING:
            if event.kind == "answered":
                self._state = CallState.AWAITING_DISCLOSURE
                return "simulated_contact_answered"
            if event.kind == "no_answer":
                return self._close(CallState.NO_ANSWER, "simulated_contact_did_not_answer")
        return "invalid_transition"

    def _close(self, state: CallState, outcome: str) -> str:
        self._dialogue.clear()
        if self._media is not None:
            self._media.discard()
        self._state = state
        return outcome

    def _accept_dialogue(self, value: str) -> str:
        if self._state != CallState.CONSENTED:
            return "dialogue_ignored_without_consent"
        text = value.strip()
        if not text or len(text) > _MAX_TURN_CHARS or not text.isprintable() or len(self._dialogue) >= _MAX_TURNS:
            return "invalid_or_excess_dialogue"
        if self._media is not None:
            text = self._media.transcribe(text).strip()
            if not text or len(text) > _MAX_TURN_CHARS or not text.isprintable():
                return "invalid_transcript"
        self._dialogue.append(text)
        return "dialogue_accepted"

    def report(self) -> CallReport:
        disclosure = self._announcement if self._disclosed else None
        audit = tuple(self._audit)
        if self._state != CallState.COMPLETED:
            return CallReport(self._state, disclosure, audit)
        transcript = tuple(self._dialogue)
        suggestions = extract_with_rules(transcript).candidates[:MAX_CANDIDATES]
        # Prioritize evidence-backed commitments, then fill with distinct utterances.
        priority = {item.line for item in suggestions}
        lines = sorted(enumerate(transcript, start=1), key=lambda item: (item[0] not in priority, item[0]))
        selected: dict[str, CallExcerpt] = {}
        for number, text in lines:
            selected.setdefault(" ".join(text.casefold().split()), CallExcerpt(number, text))
            if len(selected) == 3:
                break
        summary = tuple(sorted(selected.values(), key=lambda item: item.line))
        return CallReport(self._state, disclosure, audit, transcript, summary, suggestions)


class SimulatedInboundCall(_SimulatedCall):
    def __init__(self, media: CallMedia | None = None) -> None:
        super().__init__(media)


_INCOMING = CallEvent(1, "incoming", _FIXTURE_CONTACT)
_DISCLOSED = CallEvent(2, "disclosure")
_GRANTED = CallEvent(3, "consent_granted")
_START = (_INCOMING, _DISCLOSED, _GRANTED)
_TOPIC = CallEvent(4, "dialogue", "El material del taller está listo para revisar.")
_COMMITMENT = CallEvent(5, "dialogue", "Irene enviará el material del taller mañana.")
_SCENARIOS = {
    "granted": (*_START, _TOPIC, _COMMITMENT, CallEvent(6, "hangup")),
    "declined": (_INCOMING, _DISCLOSED, CallEvent(3, "consent_declined"), _TOPIC, CallEvent(5, "hangup")),
    "withdrawn": (*_START, _TOPIC, _COMMITMENT, CallEvent(6, "consent_withdrawn"),
                  CallEvent(7, "dialogue", "Irene enviará otra copia el viernes."), CallEvent(8, "hangup")),
    "unauthorized": (CallEvent(1, "incoming", "fixture-unknown"), _DISCLOSED, _GRANTED, _TOPIC),
    "disconnected": (*_START, _TOPIC, CallEvent(5, "disconnect"),
                     CallEvent(6, "dialogue", "Irene enviará el material el viernes."), CallEvent(7, "hangup")),
    "duplicates": (*_START, _COMMITMENT, _TOPIC, _TOPIC, _COMMITMENT, CallEvent(6, "hangup"), CallEvent(6, "hangup")),
    "no-consent": (_INCOMING, _DISCLOSED, CallEvent(3, "dialogue", "Sí, acepto. Irene enviará el material mañana."),
                   CallEvent(4, "hangup")),
}
SCENARIOS = tuple(_SCENARIOS)

_ANSWERED = (CallEvent(3, "answered"), CallEvent(4, "disclosure"))
_OUTBOUND_SCENARIOS = {
    "answered": (*_ANSWERED, CallEvent(5, "consent_granted"),
                 CallEvent(6, "dialogue", "El material del taller ya está listo."),
                 CallEvent(7, "dialogue", "Irene confirmará el envío mañana."), CallEvent(8, "hangup")),
    "no-answer": (CallEvent(3, "no_answer"),),
    "declined": (*_ANSWERED, CallEvent(5, "consent_declined")),
}
OUTBOUND_SCENARIOS = tuple(_OUTBOUND_SCENARIOS)


def simulate_call(scenario: str, media: CallMedia | None = None) -> CallReport:
    call = SimulatedInboundCall(media)
    for event in _SCENARIOS[scenario]:
        call.accept(event)
    return call.report()


def preview_outbound_call(scenario: str) -> OutboundPreview:
    if scenario not in _OUTBOUND_SCENARIOS:
        raise ValueError("Unknown outbound call scenario.")
    return OutboundPreview(scenario, "Irene (contacto ficticio)", _OUTBOUND_PURPOSE.capitalize())


def simulate_outbound_call(preview: OutboundPreview, confirmed: bool, media: CallMedia | None = None) -> CallReport:
    call = _SimulatedCall(media, outbound=True)
    if confirmed is not True:
        call.accept(CallEvent(1, "outbound_cancelled"))
    elif preview.scenario not in _OUTBOUND_SCENARIOS or preview != preview_outbound_call(preview.scenario):
        call.accept(CallEvent(1, "outbound_denied"))
    else:
        for event in (CallEvent(1, "outbound_confirmed", _FIXTURE_CONTACT), CallEvent(2, "dial"),
                      *_OUTBOUND_SCENARIOS[preview.scenario]):
            call.accept(event)
    return call.report()
