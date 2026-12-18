import io
import json
import struct
import subprocess
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from src.assistant.speech import MAX_TEXT_CHARS, TIMEOUT_SECONDS, LocalSpeech, SpeechError, _generate, _pcm_wav, speech_input


class SpeechTests(unittest.TestCase):
    def test_wave_encoding_is_bounded_mono_and_clips_out_of_range_samples(self):
        with wave.open(io.BytesIO(_pcm_wav([-3.0, 0.5, 2.0], 44100)), "rb") as audio:
            self.assertEqual((audio.getnchannels(), audio.getsampwidth(), audio.getframerate()), (1, 2, 44100))
            self.assertEqual(struct.unpack("<hhh", audio.readframes(3)), (-32767, 16383, 32767))
        for samples, rate in (([], 44100), ([1.0], 0), ([0.0] * 181, 1)):
            with self.assertRaisesRegex(SpeechError, "speechFailed"):
                _pcm_wav(samples, rate)

    def test_rejects_unsupported_input_and_reuses_no_model_when_unavailable(self):
        with patch("src.assistant.speech.subprocess.run") as run, patch.object(LocalSpeech, "ready", return_value=False):
            for text, language in ((None, "en"), (" ", "en"), ("Hello", []), ("Hola", "fr"),
                                   ("x" * (MAX_TEXT_CHARS + 1), "es"), ("\ud800", "es")):
                with self.assertRaisesRegex(SpeechError, "speechInvalid"):
                    LocalSpeech().synthesize(text, language)
            with self.assertRaisesRegex(SpeechError, "speechUnavailable"):
                LocalSpeech().synthesize("Hola", "es")
            run.assert_not_called()
        self.assertEqual(speech_input("  México  ", "es"), ("México", "es"))

    def test_generation_sets_language_on_the_native_config(self):
        class GenerationConfig:
            def __init__(self):
                self.mapping = {}

            @property
            def extra(self):
                return dict(self.mapping)

            @extra.setter
            def extra(self, mapping):
                self.mapping = mapping

        engine = Mock()
        engine.generate.return_value = SimpleNamespace(samples=[0.5], sample_rate=44100)
        sherpa = SimpleNamespace(
            OfflineTtsSupertonicModelConfig=Mock(), OfflineTtsModelConfig=Mock(), OfflineTtsConfig=Mock(),
            OfflineTts=Mock(return_value=engine), GenerationConfig=GenerationConfig,
        )
        with patch.dict("sys.modules", {"sherpa_onnx": sherpa}):
            _generate("Hola", "es", Path("models"))
        text, config = engine.generate.call_args.args
        self.assertEqual((text, config.extra), ("Hola", {"lang": "es"}))
        self.assertEqual(config.sid, 0)
        with patch.dict("sys.modules", {"sherpa_onnx": sherpa}):
            _generate("Hola", "es", Path("models"), 1)
        self.assertEqual(engine.generate.call_args.args[1].sid, 1)
        self.assertEqual(sherpa.OfflineTtsModelConfig.call_args.kwargs["provider"], "cpu")

    def test_worker_passes_text_only_through_stdin_and_checks_wave_and_timeout(self):
        wav = _pcm_wav([0.0, 0.5], 44100)
        with patch.object(LocalSpeech, "ready", return_value=True), patch.dict("os.environ", {"DUMMY_SECRET": "test"}), \
                patch("src.assistant.speech.subprocess.run", return_value=subprocess.CompletedProcess([], 0, wav)) as run:
            self.assertEqual(LocalSpeech().synthesize("Mañana a las nueve", "es"), wav)
            self.assertNotIn("Mañana", " ".join(run.call_args.args[0]))
            self.assertEqual(json.loads(run.call_args.kwargs["input"]), {"text": "Mañana a las nueve", "language": "es"})
            self.assertEqual(LocalSpeech().synthesize("Hola", "es", speaker_id=1), wav)
            self.assertEqual(json.loads(run.call_args.kwargs["input"])["speaker_id"], 1)
            self.assertNotIn("DUMMY_SECRET", run.call_args.kwargs["env"])
            self.assertEqual(run.call_args.kwargs["timeout"], TIMEOUT_SECONDS)
            run.return_value = subprocess.CompletedProcess([], 0, b"not wav")
            with self.assertRaisesRegex(SpeechError, "speechFailed"):
                LocalSpeech().synthesize("Hello", "en")
            run.side_effect = subprocess.TimeoutExpired("test", TIMEOUT_SECONDS)
            with self.assertRaisesRegex(SpeechError, "speechTimeout"):
                LocalSpeech().synthesize("Hello", "en")
