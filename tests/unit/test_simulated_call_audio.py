import io
import json
import struct
import unittest
import wave
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, call, patch

from src.assistant.__main__ import main
from src.assistant.simulated_call_audio import SimulatedAudioError, _pcm_at_whisper_rate, simulate_audio_call
from src.assistant.simulated_calls import DISCLOSURE, CallState
from src.assistant.voice import SAMPLE_RATE, VoiceError, _audio_frames


def wav_fixture(rate=44100, frames=None):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as recording:
        recording.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        recording.writeframes(frames if frames is not None else b"\x00\x08" * (rate // 2))
    return buffer.getvalue()


class SimulatedCallAudioTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.speech, self.whisper = Mock(), Mock()
        self.speech.synthesize.return_value = wav_fixture()
        self.whisper.ready.return_value = True
        self.whisper.transcribe.side_effect = lambda pcm, lang: self.decode(pcm, lang)
        self.decoded = iter(["La transcripción cambió el tema.", "Irene enviará el informe el jueves."])

    def decode(self, pcm, lang):
        self.assertEqual(len(_audio_frames(pcm)), SAMPLE_RATE)
        self.assertEqual(lang, "es")
        return next(self.decoded)

    def test_pcm_normalization_averages_intervals_and_checks_wave_format(self):
        frames = struct.pack("<6h", 3, 6, 9, -3, -6, -9)
        self.assertEqual(struct.unpack("<2h", _pcm_at_whisper_rate(wav_fixture(48000, frames))), (6, -6))
        self.assertEqual(_pcm_at_whisper_rate(wav_fixture(16000, frames)), frames)
        for wave_bytes in (b"bad file", wav_fixture(8000), wav_fixture(44100)[:-1]):
            with self.subTest(size=len(wave_bytes)), self.assertRaises(SimulatedAudioError):
                _pcm_at_whisper_rate(wave_bytes)

    def test_complete_audio_uses_whisper_results_and_keeps_speaker_roles(self):
        output = self.root / "call.wav"
        report, metrics = simulate_audio_call("granted", output, speech=self.speech, whisper=self.whisper)
        self.assertEqual(report.state, CallState.COMPLETED)
        self.assertEqual(report.transcript, ("La transcripción cambió el tema.", "Irene enviará el informe el jueves."))
        self.assertEqual([(item.owner, item.deadline) for item in report.suggestions], [("Irene", "el jueves")])
        calls = self.speech.synthesize.call_args_list
        self.assertEqual(calls[0], call(DISCLOSURE, "es", speaker_id=0))
        self.assertEqual([item.kwargs["speaker_id"] for item in calls], [0, 1, 1, 0])
        self.assertEqual((metrics.synthesis_calls, metrics.transcription_calls, metrics.released_caller_turns), (4, 2, 2))
        with wave.open(str(output), "rb") as audio:
            self.assertEqual((audio.getframerate(), audio.getnchannels(), audio.getsampwidth()), (16000, 1, 2))
            self.assertEqual(audio.getnframes() / audio.getframerate(), metrics.audio_seconds)
            self.assertEqual(metrics.audio_seconds, 2.75)

    def test_denial_and_no_consent_never_start_recognition(self):
        for scenario, syntheses in (("declined", 1), ("no-consent", 1), ("unauthorized", 0)):
            output = self.root / f"{scenario}.wav"
            report, metrics = simulate_audio_call(scenario, output, speech=self.speech, whisper=self.whisper)
            self.assertEqual((report.transcript, report.summary, report.suggestions), ((), (), ()))
            self.assertEqual((metrics.synthesis_calls, metrics.transcription_calls, metrics.released_caller_turns),
                             (syntheses, 0, 0))
            self.assertEqual(output.exists(), bool(syntheses))
        self.whisper.ready.assert_not_called()
        self.whisper.transcribe.assert_not_called()

    def test_withdrawal_clears_processed_caller_audio_and_text(self):
        output = self.root / "withdrawn.wav"
        report, metrics = simulate_audio_call("withdrawn", output, speech=self.speech, whisper=self.whisper)
        self.assertEqual(report.state, CallState.WITHDRAWN)
        self.assertEqual((report.transcript, report.summary, report.suggestions), ((), (), ()))
        self.assertEqual((metrics.synthesis_calls, metrics.transcription_calls, metrics.released_caller_turns), (3, 2, 0))
        self.assertEqual(_audio_frames(output.read_bytes()), _pcm_at_whisper_rate(wav_fixture()))

    def test_replayed_events_do_not_repeat_audio_work(self):
        report, metrics = simulate_audio_call("duplicates", speech=self.speech, whisper=self.whisper)
        self.assertEqual(report.state, CallState.COMPLETED)
        self.assertEqual(metrics.transcription_calls, 2)
        self.assertEqual(metrics.synthesis_calls, 4)

    def test_recognition_failure_leaves_no_wav_and_existing_file_is_preserved(self):
        output = self.root / "preserve.wav"
        self.whisper.transcribe.side_effect = VoiceError("voiceTimeout")
        with self.assertRaisesRegex(SimulatedAudioError, "voiceTimeout"):
            simulate_audio_call("granted", output, speech=self.speech, whisper=self.whisper)
        self.assertFalse(output.exists())
        output.write_bytes(b"original")
        with self.assertRaisesRegex(SimulatedAudioError, "already exists"):
            simulate_audio_call("granted", output, speech=self.speech, whisper=self.whisper)
        self.assertEqual(output.read_bytes(), b"original")

    def test_cli_requires_audio_flag_to_export_and_returns_metrics(self):
        output = self.root / "test.wav"
        with redirect_stderr(io.StringIO()), patch("src.assistant.__main__.simulate_audio_call") as run:
            self.assertEqual(main(["call", "simulate", "--wav", str(output)]), 1)
            run.assert_not_called()
        fixture = simulate_audio_call("granted", speech=self.speech, whisper=self.whisper)
        with patch("src.assistant.__main__.simulate_audio_call", return_value=fixture) as run, redirect_stdout(io.StringIO()) as stdout:
            self.assertEqual(main(["call", "simulate", "--audio", "--json"]), 0)
        run.assert_called_once_with("granted", None)
        result = json.loads(stdout.getvalue())
        self.assertEqual(result["audio"]["transcription_calls"], 2)
        self.assertEqual(result["transcript"], list(fixture[0].transcript))
