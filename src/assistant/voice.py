"""Bounded, offline speech transcription through the portable CPU engine."""

import io
import os
import struct
import subprocess
import wave
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

from .chat import GenerationCancelled
from .llama import LOCAL_ROOT, _run_cancellable_console


ENGINE = LOCAL_ROOT / "whisper.cpp" / "b5907" / "Release" / "whisper-cli.exe"
MODEL = LOCAL_ROOT / "models" / "ggml-base.bin"
SAMPLE_RATE = 16000
MAX_SECONDS = 20
MAX_AUDIO_BYTES = 44 + SAMPLE_RATE * MAX_SECONDS * 2
TIMEOUT_SECONDS = 45
LANGUAGES = frozenset({"es", "en"})


class VoiceError(Exception):
    """A safe voice error code for the local client."""


def _audio_frames(content: bytes) -> bytes:
    if len(content) > MAX_AUDIO_BYTES:
        raise VoiceError("voiceAudio")
    try:
        with wave.open(io.BytesIO(content), "rb") as recording:
            if (recording.getnchannels(), recording.getsampwidth(), recording.getframerate()) != (1, 2, SAMPLE_RATE):
                raise VoiceError("voiceAudio")
            count = recording.getnframes()
            if count > SAMPLE_RATE * MAX_SECONDS:
                raise VoiceError("voiceAudio")
            frames = recording.readframes(count)
    except (wave.Error, EOFError, struct.error):
        raise VoiceError("voiceAudio") from None
    if len(frames) != count * 2:
        raise VoiceError("voiceAudio")
    if count < SAMPLE_RATE // 3:
        raise VoiceError("voiceTooShort")
    if not any(abs(sample) > 32 for (sample,) in struct.iter_unpack("<h", frames)):
        raise VoiceError("voiceNoSpeech")
    return frames


class LocalWhisper:
    def __init__(self, engine: Path = ENGINE, model: Path = MODEL) -> None:
        self.engine = engine
        self.model = model

    def ready(self) -> bool:
        return self.engine.is_file() and self.model.is_file()

    def transcribe(
        self, content: bytes, language: str, *, timeout: int = TIMEOUT_SECONDS, cancel: Event | None = None,
    ) -> str:
        if language not in LANGUAGES:
            raise VoiceError("voiceAudio")
        frames = _audio_frames(content)
        if not self.ready():
            raise VoiceError("voiceUnavailable")

        with TemporaryDirectory(prefix="assistant-voice-") as temporary:
            directory = Path(temporary)
            source = directory / "input.wav"
            output = directory / "transcript"
            with wave.open(str(source), "wb") as normalized:
                normalized.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
                normalized.writeframes(frames)

            system_variables = {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP"}
            environment = {key: value for key, value in os.environ.items() if key.upper() in system_variables}
            command = [
                str(self.engine), "-m", str(self.model), "-f", str(source), "-l", language,
                "--no-gpu", "--threads", "6", "--no-timestamps", "--output-txt", "--output-file", str(output),
            ]
            flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            try:
                if cancel is None:
                    process = subprocess.run(
                        command, cwd=self.engine.parent, env=environment, stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=timeout, creationflags=flags,
                    )
                else:
                    process = _run_cancellable_console(command, self.engine.parent, environment, flags,
                                                       timeout, cancel, None, None)
                if process.returncode:
                    raise VoiceError("voiceFailed")
                transcript = " ".join(output.with_suffix(".txt").read_text(encoding="utf-8-sig").split())
            except GenerationCancelled:
                raise VoiceError("voiceCancelled") from None
            except subprocess.TimeoutExpired:
                raise VoiceError("voiceTimeout") from None
            except (OSError, UnicodeError):
                raise VoiceError("voiceFailed") from None
        if not any(character.isalnum() for character in transcript) or transcript.casefold() == "[blank_audio]":
            raise VoiceError("voiceNoSpeech")
        return transcript
