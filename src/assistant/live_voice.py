"""Coordinate bounded partial and final transcriptions for one local recording."""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from threading import Event, Lock
from time import monotonic
from uuid import uuid4

from .voice import LANGUAGES, MAX_SECONDS, VoiceError


_RUN_ID = re.compile(r"[0-9a-f]{32}")
_PARTIAL_TIMEOUT = 8
_PARTIAL_STOP_WAIT = 3
_RECORDING_TIMEOUT = MAX_SECONDS + 15


def voice_run_id(value: object) -> str:
    if not isinstance(value, str) or not _RUN_ID.fullmatch(value):
        raise VoiceError("voiceAudio")
    return value


@dataclass
class _Partial:
    cancel: Event = field(default_factory=Event)
    done: Event = field(default_factory=Event)


@dataclass
class _Recording:
    id: str
    language: str
    expiry: float
    cancel: Event = field(default_factory=Event)
    partial: _Partial | None = None
    finishing: bool = False


class LiveVoice:
    def __init__(self, transcribe: Callable[..., dict]) -> None:
        self._transcribe = transcribe
        self._lock = Lock()
        self._recording: _Recording | None = None

    def _close(self, recording: _Recording) -> None:
        self._recording = None
        recording.cancel.set()
        if recording.partial:
            recording.partial.cancel.set()

    def _active(self) -> _Recording | None:
        recording = self._recording
        if recording and not recording.finishing and monotonic() >= recording.expiry:
            self._close(recording)
            return None
        return recording

    def _recording_for(self, run_id: str) -> _Recording:
        recording = self._active()
        if recording is None or recording.id != run_id or recording.finishing:
            raise VoiceError("voiceLiveClosed")
        return recording

    def start(self, payload: dict) -> dict:
        language = payload.get("language")
        if payload.keys() != {"language"} or not isinstance(language, str) or language not in LANGUAGES:
            raise VoiceError("voiceAudio")
        with self._lock:
            if self._active() is not None:
                raise VoiceError("voiceBusy")
            recording = _Recording(uuid4().hex, language, monotonic() + _RECORDING_TIMEOUT)
            self._recording = recording
            return {"id": recording.id}

    def cancel(self, payload: dict) -> dict:
        if payload.keys() != {"id"}:
            raise VoiceError("voiceAudio")
        run_id = voice_run_id(payload["id"])
        with self._lock:
            recording = self._active()
            if recording is None or recording.id != run_id:
                return {"cancelled": False}
            self._close(recording)
            return {"cancelled": True}

    def partial(self, run_id: str, content: bytes) -> dict:
        with self._lock:
            recording = self._recording_for(run_id)
            if recording.partial is not None:
                raise VoiceError("voiceBusy")
            partial = _Partial()
            recording.partial = partial
        try:
            return self._transcribe(content, recording.language, timeout=_PARTIAL_TIMEOUT, cancel=partial.cancel)
        finally:
            with self._lock:
                recording.partial = None
                partial.done.set()

    def finish(self, run_id: str, content: bytes) -> dict:
        with self._lock:
            recording = self._recording_for(run_id)
            recording.finishing = True
            partial = recording.partial
            if partial:
                partial.cancel.set()
        try:
            if partial and not partial.done.wait(_PARTIAL_STOP_WAIT):
                raise VoiceError("voiceTimeout")
            if recording.cancel.is_set():
                raise VoiceError("voiceCancelled")
            return self._transcribe(content, recording.language, cancel=recording.cancel)
        finally:
            with self._lock:
                if self._recording is recording:
                    self._close(recording)
