"""Readiness checks and fixed synthetic probes for the local engines."""

import io
import re
import struct
import wave
from collections.abc import Callable
from pathlib import Path
from time import perf_counter

from .chat import InferenceError, InferenceUnavailable
from .image_ocr import ImageOcrError, LocalImageOcr
from .llama import ConsoleInferenceTimeout, LocalLlamaCompletion
from .speech import LocalSpeech, SpeechError
from .voice import LocalWhisper, VoiceError


_ASSETS = Path(__file__).with_name("diagnostic_assets")
_PHRASE = "Local test passed."
_WORDS = ["local", "test", "passed"]
_TIMEOUT = 12
_ENGINE_ERRORS = {
    "imageUnavailable": "unavailable", "speechUnavailable": "unavailable", "voiceUnavailable": "unavailable",
    "imageTimeout": "timeout", "speechTimeout": "timeout", "voiceTimeout": "timeout",
}


def _expected_text(text: str) -> bool:
    return re.findall(r"[^\W_]+", text.casefold()) == _WORDS


def _audible_wav(data: bytes) -> bool:
    try:
        with wave.open(io.BytesIO(data), "rb") as recording:
            rate = recording.getframerate()
            count = recording.getnframes()
            if (recording.getnchannels() != 1 or recording.getsampwidth() != 2
                    or rate <= 0 or not rate // 4 <= count <= rate * 6):
                return False
            frames = recording.readframes(count)
    except (wave.Error, EOFError):
        return False
    return len(frames) == count * 2 and any(abs(value) > 32 for (value,) in struct.iter_unpack("<h", frames))


def _engine_result(engine: str, ready: bool, probe: Callable[[], bool] | None) -> dict:
    if not ready:
        return {"engine": engine, "status": "unavailable", "elapsed_ms": None}
    if probe is None:
        return {"engine": engine, "status": "available", "elapsed_ms": None}

    started = perf_counter()
    try:
        status = "passed" if probe() else "failed"
    except InferenceUnavailable:
        status = "unavailable"
    except ConsoleInferenceTimeout:
        status = "timeout"
    except (VoiceError, SpeechError, ImageOcrError) as error:
        status = _ENGINE_ERRORS.get(str(error), "failed")
    except (InferenceError, OSError):
        status = "failed"
    return {"engine": engine, "status": status, "elapsed_ms": round((perf_counter() - started) * 1000)}


def diagnose(voice: LocalWhisper, speech: LocalSpeech, image: LocalImageOcr, *, run: bool) -> dict:
    try:
        chat = LocalLlamaCompletion()
    except InferenceUnavailable:
        chat = None

    def test_chat() -> bool:
        assert chat is not None
        messages = [{"role": "user", "content": f"Reply with these exact words and nothing else: {_PHRASE}"}]
        return _expected_text(chat.complete(messages, 16, lambda _: None, timeout=_TIMEOUT).text)

    def test_voice() -> bool:
        return _expected_text(voice.transcribe((_ASSETS / "speech.wav").read_bytes(), "en", timeout=_TIMEOUT))

    def test_speech() -> bool:
        return _audible_wav(speech.synthesize(_PHRASE, "en", timeout=_TIMEOUT))

    def test_image() -> bool:
        return _expected_text(image.recognize((_ASSETS / "notice.png").read_bytes(), "image/png", "en", timeout=_TIMEOUT))

    engines = (
        ("chat", chat is not None, test_chat),
        ("transcription", voice.ready(), test_voice),
        ("synthesis", speech.ready(), test_speech),
        ("ocr", image.ready(), test_image),
    )
    return {"engines": [_engine_result(name, ready, probe if run else None) for name, ready, probe in engines]}
