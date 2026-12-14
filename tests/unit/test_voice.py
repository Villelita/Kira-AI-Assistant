import io
import subprocess
import unittest
import wave
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch

from src.assistant.chat import GenerationCancelled
from src.assistant.voice import MAX_AUDIO_BYTES, SAMPLE_RATE, LocalWhisper, VoiceError, _audio_frames


def wav(*, frames=SAMPLE_RATE, value=b"\x00\x04", rate=SAMPLE_RATE, channels=1):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as recording:
        recording.setparams((channels, 2, rate, 0, "NONE", "not compressed"))
        recording.writeframes(value * frames * channels)
    return buffer.getvalue()


class VoiceTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.voice = LocalWhisper(root / "engine.exe", root / "model.bin")

    def test_wave_format_bounds_and_silence(self):
        self.assertEqual(len(_audio_frames(wav())), SAMPLE_RATE * 2)
        for content, code in (
            (b"not a wave file", "voiceAudio"), (wav()[:-2], "voiceAudio"),
            (wav(rate=8000), "voiceAudio"), (wav(channels=2), "voiceAudio"),
            (b"0" * (MAX_AUDIO_BYTES + 1), "voiceAudio"),
            (wav(frames=100), "voiceTooShort"), (wav(value=b"\x00\x00"), "voiceNoSpeech"),
        ):
            with self.subTest(code=code, length=len(content)), self.assertRaisesRegex(VoiceError, code):
                _audio_frames(content)

    def test_missing_assets_and_unsupported_language_do_not_launch_an_engine(self):
        with patch("src.assistant.voice.subprocess.run") as run:
            self.assertFalse(self.voice.ready())
            with self.assertRaisesRegex(VoiceError, "voiceUnavailable"):
                self.voice.transcribe(wav(), "es")
            with self.assertRaisesRegex(VoiceError, "voiceAudio"):
                self.voice.transcribe(wav(), "--model")
            run.assert_not_called()

    def test_cpu_engine_receives_normalized_audio_and_leaves_no_temp_files(self):
        self.voice.engine.touch()
        self.voice.model.touch()
        self.assertTrue(self.voice.ready())
        temporary = []

        def run(command, **options):
            source = Path(command[command.index("-f") + 1])
            temporary.append(source.parent)
            self.assertEqual(source.read_bytes(), wav())
            self.assertEqual(command[command.index("-l") + 1], "es")
            self.assertIn("--no-gpu", command)
            self.assertNotIn("DUMMY_SECRET", options["env"])
            self.assertEqual(options["timeout"], 45)
            Path(command[-1]).with_suffix(".txt").write_text("  Hola,\n mundo.  ", encoding="utf-8")
            return subprocess.CompletedProcess(command, 0)

        with patch.dict("os.environ", {"DUMMY_SECRET": "synthetic"}), patch("src.assistant.voice.subprocess.run", side_effect=run):
            self.assertEqual(self.voice.transcribe(wav(), "es"), "Hola, mundo.")
        self.assertFalse(temporary[0].exists())

    def test_timeout_and_native_failures_are_safe(self):
        self.voice.engine.touch()
        self.voice.model.touch()
        with patch("src.assistant.voice.subprocess.run", side_effect=subprocess.TimeoutExpired("test", 45)):
            with self.assertRaisesRegex(VoiceError, "voiceTimeout"):
                self.voice.transcribe(wav(), "en")
        with patch("src.assistant.voice.subprocess.run", return_value=subprocess.CompletedProcess([], 1)):
            with self.assertRaisesRegex(VoiceError, "voiceFailed"):
                self.voice.transcribe(wav(), "en")

    def test_live_cancellation_cleans_temporary_audio(self):
        self.voice.engine.touch()
        self.voice.model.touch()
        signal = Event()
        created = []

        def cancel_worker(command, _cwd, _environment, _flags, timeout, cancel, _input, _consumer):
            audio = Path(command[command.index("-f") + 1])
            self.assertEqual(audio.read_bytes(), wav())
            self.assertEqual(timeout, 8)
            self.assertIs(cancel, signal)
            created.append(audio.parent)
            cancel.set()
            raise GenerationCancelled

        with patch("src.assistant.voice._run_cancellable_console", side_effect=cancel_worker):
            with self.assertRaisesRegex(VoiceError, "voiceCancelled"):
                self.voice.transcribe(wav(), "es", timeout=8, cancel=signal)
        self.assertFalse(created[0].exists())
