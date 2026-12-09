import unittest
from base64 import b64decode
from threading import Event
from unittest.mock import Mock

from src.assistant.chat import GenerationCancelled
from src.assistant.speech import SpeechError
from src.assistant.spoken_reply import SpokenReply, _phrase_end


class SpokenReplyTests(unittest.TestCase):
    def test_phrase_boundaries_keep_abbreviations_and_decimals_with_the_sentence(self):
        text = "1. La Dra. Ruiz verificó 3.14. Después revisó los datos. "
        self.assertEqual(text[:_phrase_end(text)], "1. La Dra. Ruiz verificó 3.14.")
        self.assertEqual(_phrase_end("La Dra. "), 0)
        text = 'La nota dice «Correcto». La segunda frase.'
        self.assertEqual(text[:_phrase_end(text)], 'La nota dice «Correcto».')
        self.assertLessEqual(_phrase_end("palabras " * 60), 360)

    def test_audio_starts_after_a_sentence_and_final_remainder_is_spoken_once(self):
        cancel = Event()
        heard = Event()
        events = []
        engine = Mock()
        engine.synthesize.side_effect = lambda text, _language, **_options: text.encode("utf-8")

        def emit(event):
            events.append(event)
            heard.set()

        with SpokenReply(engine, "es", cancel, emit) as reply:
            reply.add("Mañana será martes.")
            engine.synthesize.assert_not_called()
            reply.add(" Trae tu libreta")
            self.assertTrue(heard.wait(2))
            reply.finish("Mañana será martes. Trae tu libreta.")

        self.assertEqual([b64decode(event["wav"]).decode("utf-8") for event in events], [
            "Mañana será martes.", "Trae tu libreta.",
        ])
        self.assertFalse(cancel.is_set())

    def test_cancel_reaches_synthesis_without_emitting_late_audio(self):
        cancel = Event()
        entered = Event()
        engine = Mock()

        def synthesize(_text, _language, *, cancel):
            entered.set()
            if cancel.wait(2):
                raise GenerationCancelled
            raise AssertionError("Synthesis did not receive cancellation")

        engine.synthesize.side_effect = synthesize
        emit = Mock()
        with SpokenReply(engine, "en", cancel, emit) as reply:
            reply.add("This is the first sentence. ")
            self.assertTrue(entered.wait(2))
            cancel.set()
            reply.finish("This is the first sentence. The next is cancelled.")
        emit.assert_not_called()

    def test_failed_synthesis_emits_an_error_and_discards_the_audio_backlog(self):
        engine = Mock()
        engine.synthesize.side_effect = SpeechError("speechUnavailable")
        emit = Mock()
        with SpokenReply(engine, "en", Event(), emit) as reply:
            reply.add("A spoken response. ")
            reply.finish("A spoken response. This should also remain in the text.")
        emit.assert_called_once_with({"type": "speech_error", "error": "speechUnavailable"})
