"""Offline speech transport for synthetic call scenarios."""

import io
import struct
import sys
import wave
from array import array
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

from .knowledge import resolve_source_path
from .simulated_calls import CallReport, CallState, OutboundPreview, simulate_call, simulate_outbound_call
from .speech import LocalSpeech, SpeechError
from .voice import MAX_SECONDS, SAMPLE_RATE, LocalWhisper, VoiceError


_LANGUAGE = "es"
_CALLER_SPEAKER = 1
_CLOSING = "Gracias por la llamada. Ya puedes revisar el resumen y las tareas sugeridas."
_PAUSE = b"\x00\x00" * (SAMPLE_RATE // 4)


class SimulatedAudioError(Exception):
    """A local audio simulation failed before it could release its result."""


@dataclass(frozen=True)
class AudioMetrics:
    synthesis_calls: int
    transcription_calls: int
    synthesis_seconds: float
    transcription_seconds: float
    released_caller_turns: int
    audio_seconds: float


@dataclass(frozen=True)
class RenderedCall:
    report: CallReport
    metrics: AudioMetrics
    wav: bytes = b""


def _wave_bytes(frames: bytes) -> bytes:
    output = io.BytesIO()
    with wave.open(output, "wb") as recording:
        recording.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        recording.writeframes(frames)
    return output.getvalue()


def _pcm_at_whisper_rate(encoded: bytes) -> bytes:
    try:
        with wave.open(io.BytesIO(encoded), "rb") as recording:
            rate = recording.getframerate()
            count = recording.getnframes()
            if ((recording.getnchannels(), recording.getsampwidth()) != (1, 2)
                    or not SAMPLE_RATE <= rate <= 96_000 or not 0 < count <= rate * MAX_SECONDS):
                raise SimulatedAudioError("Expected a bounded mono PCM clip for the call simulation.")
            raw = recording.readframes(count)
    except (wave.Error, EOFError, struct.error):
        raise SimulatedAudioError("The local voice returned an invalid WAV clip.") from None
    if len(raw) != count * 2:
        raise SimulatedAudioError("The local voice returned an incomplete WAV clip.")
    if rate == SAMPLE_RATE:
        return raw

    source = array("h")
    source.frombytes(raw)
    if sys.byteorder == "big":
        source.byteswap()
    # Average the source samples over each output interval before decimation.
    output = array("h")
    for left in range(0, count * SAMPLE_RATE - rate + 1, rate):
        right = left + rate
        first = left // SAMPLE_RATE
        last = (right - 1) // SAMPLE_RATE
        total = 0
        for index in range(first, last + 1):
            overlap = min(right, (index + 1) * SAMPLE_RATE) - max(left, index * SAMPLE_RATE)
            total += source[index] * overlap
        output.append(round(total / rate))
    if sys.byteorder == "big":
        output.byteswap()
    return output.tobytes()


class _LocalCallAudio:
    def __init__(self, speech: LocalSpeech, whisper: LocalWhisper) -> None:
        self.speech = speech
        self.whisper = whisper
        self.disclosure = b""
        self.caller_turns: list[bytes] = []
        self.synthesis_calls = self.transcription_calls = 0
        self.synthesis_seconds = self.transcription_seconds = 0.0

    def _synthesize(self, text: str, speaker_id: int = 0) -> bytes:
        started = perf_counter()
        try:
            wave_clip = self.speech.synthesize(text, _LANGUAGE, speaker_id=speaker_id)
        except SpeechError as error:
            raise SimulatedAudioError(f"Local speech synthesis failed ({error}).") from None
        self.synthesis_calls += 1
        self.synthesis_seconds += perf_counter() - started
        return _pcm_at_whisper_rate(wave_clip)

    def disclose(self, text: str) -> None:
        self.disclosure = self._synthesize(text)

    def transcribe(self, fixture: str) -> str:
        if not self.whisper.ready():
            raise SimulatedAudioError("The local Whisper engine and model are required for this scenario.")
        frames = self._synthesize(fixture, _CALLER_SPEAKER)
        started = perf_counter()
        try:
            text = self.whisper.transcribe(_wave_bytes(frames), _LANGUAGE)
        except VoiceError as error:
            raise SimulatedAudioError(f"Local speech transcription failed ({error}).") from None
        self.transcription_calls += 1
        self.transcription_seconds += perf_counter() - started
        self.caller_turns.append(frames)
        return text

    def discard(self) -> None:
        self.caller_turns.clear()

    def render(self, state: CallState) -> bytes:
        segments = [self.disclosure] if self.disclosure else []
        if state == CallState.COMPLETED:
            segments.extend(self.caller_turns)
            segments.append(self._synthesize(_CLOSING))
        return _PAUSE.join(segments)


def render_call_audio(
    scenario: str | OutboundPreview, *, confirmed: bool = False,
    speech: LocalSpeech | None = None, whisper: LocalWhisper | None = None,
) -> RenderedCall:
    outbound = isinstance(scenario, OutboundPreview)
    if outbound and confirmed is not True:
        return RenderedCall(simulate_outbound_call(scenario, False), AudioMetrics(0, 0, 0.0, 0.0, 0, 0.0))

    media = _LocalCallAudio(speech if speech is not None else LocalSpeech(), whisper if whisper is not None else LocalWhisper())
    report = simulate_outbound_call(scenario, True, media) if outbound else simulate_call(scenario, media)
    frames = media.render(report.state)
    metrics = AudioMetrics(media.synthesis_calls, media.transcription_calls, media.synthesis_seconds,
                           media.transcription_seconds, len(media.caller_turns), len(frames) / (2 * SAMPLE_RATE))
    return RenderedCall(report, metrics, _wave_bytes(frames) if frames else b"")


def _run_audio(
    scenario: str | OutboundPreview, destination: Path | None, confirmed: bool,
    speech: LocalSpeech | None, whisper: LocalWhisper | None,
) -> tuple[CallReport, AudioMetrics]:
    if destination is not None:
        destination = resolve_source_path(destination, extensions=(".wav",))
        if destination.exists():
            raise SimulatedAudioError("The WAV output already exists. Choose a new filename.")
        if not destination.parent.is_dir():
            raise SimulatedAudioError("The WAV output folder does not exist.")
    result = render_call_audio(scenario, confirmed=confirmed, speech=speech, whisper=whisper)
    if destination is not None and result.wav:
        with destination.open("xb") as output:
            output.write(result.wav)
    return result.report, result.metrics


def simulate_audio_call(
    scenario: str, destination: Path | None = None, *, speech: LocalSpeech | None = None, whisper: LocalWhisper | None = None,
) -> tuple[CallReport, AudioMetrics]:
    return _run_audio(scenario, destination, False, speech, whisper)


def simulate_outbound_audio_call(
    preview: OutboundPreview, confirmed: bool, destination: Path | None = None, *,
    speech: LocalSpeech | None = None, whisper: LocalWhisper | None = None,
) -> tuple[CallReport, AudioMetrics]:
    if confirmed is not True:
        destination = None
    return _run_audio(preview, destination, confirmed, speech, whisper)
