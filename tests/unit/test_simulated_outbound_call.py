import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from src.assistant.__main__ import main
from src.assistant.simulated_call_audio import _wave_bytes, simulate_outbound_audio_call
from src.assistant.simulated_calls import CallEvent, CallState, _SimulatedCall, preview_outbound_call, simulate_outbound_call


class OutboundCallTests(unittest.TestCase):
    def setUp(self):
        self.preview = preview_outbound_call("answered")
        self.directory = Path(self.enterContext(TemporaryDirectory()))

    def test_preview_requires_confirmation_and_cannot_be_modified(self):
        media = Mock()
        for preview, confirmed, state in (
            (self.preview, False, CallState.CANCELLED_BEFORE_DIAL),
            (self.preview, "yes", CallState.CANCELLED_BEFORE_DIAL),
            (replace(self.preview, contact="Another contact"), True, CallState.UNAUTHORIZED),
            (replace(self.preview, purpose="A different purpose"), True, CallState.UNAUTHORIZED),
        ):
            with self.subTest(preview=preview, confirmed=confirmed):
                report = simulate_outbound_call(preview, confirmed, media)
                self.assertEqual(report.state, state)
                self.assertNotIn("dial", [item.event for item in report.audit])
                self.assertEqual((report.transcript, report.summary, report.suggestions), ((), (), ()))
        media.disclose.assert_not_called()
        media.transcribe.assert_not_called()

    def test_dial_and_answer_cannot_skip_confirmation(self):
        media = Mock()
        session = _SimulatedCall(media, outbound=True)
        events = [CallEvent(1, "dial"), CallEvent(2, "answered"), CallEvent(3, "disclosure"),
                  CallEvent(4, "outbound_confirmed", "fixture-unknown"), CallEvent(5, "consent_granted")]
        for event in events:
            session.accept(event)
        report = session.report()
        self.assertEqual(report.state, CallState.IDLE)
        self.assertEqual([item.outcome for item in report.audit], ["invalid_transition"] * len(events))
        self.assertEqual(media.mock_calls, [])

    def test_answered_simulation_dials_once_and_keeps_callee_consent_separate(self):
        report = simulate_outbound_call(self.preview, True)
        self.assertEqual(report.state, CallState.COMPLETED)
        self.assertEqual([item.event for item in report.audit], [
            "outbound_confirmed", "dial", "answered", "disclosure", "consent_granted", "dialogue", "dialogue", "hangup",
        ])
        self.assertIn("confirmar el envío del material", report.disclosure)
        self.assertEqual([(task.owner, task.deadline) for task in report.suggestions], [("Irene", "mañana")])

    def test_declined_consent_after_dial_leaves_only_disclosure(self):
        speech, whisper = Mock(), Mock()
        clip = _wave_bytes(b"\x00\x08" * 8000)
        speech.synthesize.return_value = clip
        path = self.directory / "declined.wav"
        report, metrics = simulate_outbound_audio_call(preview_outbound_call("declined"), True, path,
                                                       speech=speech, whisper=whisper)
        self.assertEqual(report.state, CallState.DECLINED)
        self.assertEqual((report.transcript, report.summary, report.suggestions), ((), (), ()))
        self.assertEqual(path.read_bytes(), clip)
        self.assertEqual((metrics.synthesis_calls, metrics.transcription_calls), (1, 0))
        whisper.transcribe.assert_not_called()

    def test_no_answer_uses_no_audio_and_cancel_does_not_touch_existing_output(self):
        speech, whisper = Mock(), Mock()
        existing = self.directory / "existing.wav"
        existing.write_bytes(b"existing bytes")
        cancelled, metrics = simulate_outbound_audio_call(self.preview, False, existing, speech=speech, whisper=whisper)
        self.assertEqual(cancelled.state, CallState.CANCELLED_BEFORE_DIAL)
        self.assertEqual(metrics.audio_seconds, 0)
        self.assertEqual(existing.read_bytes(), b"existing bytes")
        path = self.directory / "no-answer.wav"
        report, metrics = simulate_outbound_audio_call(preview_outbound_call("no-answer"), True, path,
                                                       speech=speech, whisper=whisper)
        self.assertEqual(report.state, CallState.NO_ANSWER)
        self.assertEqual(metrics.audio_seconds, 0)
        self.assertFalse(path.exists())
        self.assertEqual(speech.mock_calls, [])
        self.assertEqual(whisper.mock_calls, [])

    def test_cli_shows_contact_and_purpose_before_a_single_confirmation(self):
        args = ["call", "simulate-outbound", "--scenario", "no-answer", "--json"]
        stderr = io.StringIO()

        def approve():
            self.assertIn(self.preview.contact, stderr.getvalue())
            self.assertIn(self.preview.purpose, stderr.getvalue())
            return "MARCAR"

        with (patch("builtins.input", side_effect=approve) as confirm,
              redirect_stderr(stderr), redirect_stdout(io.StringIO()) as output):
            self.assertEqual(main(args), 0)
        confirm.assert_called_once_with()
        report = json.loads(output.getvalue())
        self.assertEqual(report["state"], "no_answer")
        self.assertEqual([event["event"] for event in report["audit"]], ["outbound_confirmed", "dial", "no_answer"])

    def test_cli_rejects_blank_confirmation_wrong_input_and_eof(self):
        path = self.directory / "must-not-exist.wav"
        for response in ("", "sí", "No MARCAR", EOFError()):
            behavior = {"side_effect": response} if isinstance(response, Exception) else {"return_value": response}
            with (self.subTest(response=response), patch("builtins.input", **behavior), redirect_stderr(io.StringIO()),
                  redirect_stdout(io.StringIO()) as output):
                self.assertEqual(main(["call", "simulate-outbound", "--wav", str(path), "--json"]), 0)
            report = json.loads(output.getvalue())
            self.assertEqual(report["state"], "cancelled_before_dial")
            self.assertEqual([event["event"] for event in report["audit"]], ["outbound_cancelled"])
            self.assertFalse(path.exists())
