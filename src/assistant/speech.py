"""Bounded, offline speech synthesis with the optional Supertonic model."""

import io
import json
import os
import subprocess
import sys
import wave
from array import array
from collections.abc import Sequence
from importlib.util import find_spec
from pathlib import Path
from threading import Event

from .llama import LOCAL_ROOT, PROJECT_ROOT, _run_cancellable_console
from .voice import LANGUAGES


MODEL_ROOT = LOCAL_ROOT / "models" / "sherpa-onnx-supertonic-3-tts-int8-2026-05-11"
MODEL_FILES = {
    "duration_predictor": "duration_predictor.int8.onnx",
    "text_encoder": "text_encoder.int8.onnx",
    "vector_estimator": "vector_estimator.int8.onnx",
    "vocoder": "vocoder.int8.onnx",
    "tts_json": "tts.json",
    "unicode_indexer": "unicode_indexer.bin",
    "voice_style": "voice.bin",
}
MAX_TEXT_CHARS = 4096
MAX_REQUEST_BYTES = 32 * 1024
MAX_AUDIO_SECONDS = 180
TIMEOUT_SECONDS = 60


class SpeechError(Exception):
    """A safe synthesis error code for the dashboard."""


def speech_input(text: object, language: object) -> tuple[str, str]:
    if (not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT_CHARS
            or not isinstance(language, str) or language not in LANGUAGES):
        raise SpeechError("speechInvalid")
    try:
        text.encode("utf-8")
    except UnicodeError:
        raise SpeechError("speechInvalid") from None
    return text.strip(), language


def _pcm_wav(samples: Sequence[float], sample_rate: int) -> bytes:
    if sample_rate <= 0 or not 0 < len(samples) <= sample_rate * MAX_AUDIO_SECONDS:
        raise SpeechError("speechFailed")
    pcm = array("h", (int(32767 * max(-1, min(sample, 1))) for sample in samples))
    if sys.byteorder == "big":
        pcm.byteswap()
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as recording:
        recording.setparams((1, 2, sample_rate, 0, "NONE", "not compressed"))
        recording.writeframes(pcm.tobytes())
    return buffer.getvalue()


def _generate(text: str, language: str, root: Path, speaker_id: int = 0) -> bytes:
    import sherpa_onnx

    model = sherpa_onnx.OfflineTtsSupertonicModelConfig(
        **{name: str(root / filename) for name, filename in MODEL_FILES.items()},
    )
    config = sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(
        supertonic=model, num_threads=2, provider="cpu", debug=False,
    ))
    engine = sherpa_onnx.OfflineTts(config)
    generation = sherpa_onnx.GenerationConfig()
    generation.extra = {"lang": language}
    generation.num_steps = 8
    generation.speed = 1.0
    generation.sid = speaker_id
    audio = engine.generate(text, generation)
    return _pcm_wav(audio.samples, audio.sample_rate)


class LocalSpeech:
    def ready(self) -> bool:
        return find_spec("sherpa_onnx") is not None and all(
            (MODEL_ROOT / filename).is_file() for filename in MODEL_FILES.values()
        )

    def synthesize(
        self, text: object, language: object, *, cancel: Event | None = None, timeout: float = TIMEOUT_SECONDS,
        speaker_id: int = 0,
    ) -> bytes:
        text, language = speech_input(text, language)
        if type(speaker_id) is not int or speaker_id not in (0, 1):
            raise SpeechError("speechInvalid")
        if not self.ready():
            raise SpeechError("speechUnavailable")
        request = {"text": text, "language": language}
        if speaker_id:
            request["speaker_id"] = speaker_id
        payload = json.dumps(request, ensure_ascii=False).encode("utf-8")
        system_variables = {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP"}
        environment = {key: value for key, value in os.environ.items() if key.upper() in system_variables}
        command = [sys.executable, "-B", "-X", "utf8", "-m", "src.assistant.speech"]
        creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        try:
            if cancel is None:
                result = subprocess.run(command, cwd=PROJECT_ROOT, env=environment, input=payload,
                                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout,
                                        creationflags=creation_flags)
            else:
                result = _run_cancellable_console(command, PROJECT_ROOT, environment, creation_flags,
                                                 timeout, cancel, payload, None)
        except subprocess.TimeoutExpired:
            raise SpeechError("speechTimeout") from None
        except OSError:
            raise SpeechError("speechFailed") from None
        if result.returncode or not result.stdout.startswith(b"RIFF") or result.stdout[8:12] != b"WAVE":
            raise SpeechError("speechFailed")
        return result.stdout


def main() -> int:
    payload = json.loads(sys.stdin.buffer.read(MAX_REQUEST_BYTES))
    text, language = speech_input(payload.get("text"), payload.get("language"))
    speaker = payload.get("speaker_id", 0)
    if type(speaker) is not int or speaker not in (0, 1):
        raise SpeechError("speechInvalid")
    sys.stdout.buffer.write(_generate(text, language, MODEL_ROOT, speaker))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
