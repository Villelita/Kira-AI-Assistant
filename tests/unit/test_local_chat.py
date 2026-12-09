import io
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from threading import Event
from time import perf_counter
from unittest.mock import patch

from src.assistant.__main__ import main
from src.assistant.chat import (
    CONTEXT_TOKENS, REPLY_TOKENS, Completion, GenerationCancelled, InferenceError, InferenceUnavailable, Turn, respond,
)
from src.assistant.history import History, HistoryError
from src.assistant.llama import LocalLlama, LocalLlamaCompletion, _ConsolePreview, _run_cancellable_console


class FakeEngine:
    def __init__(self) -> None:
        self.requests = []

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return None

    def count_tokens(self, messages):
        return sum(len(message["content"]) + 3 for message in messages)

    def complete(self, messages, max_tokens, emit):
        self.requests.append((list(messages), max_tokens))
        if messages[-1]["content"] == "fail":
            emit("partial")
            raise InferenceError("stream ended")
        emit("response")
        return Completion("response", 1)


class ContextTests(unittest.TestCase):
    def test_trimming_excludes_old_complete_turns_only(self):
        engine = FakeEngine()
        turns = [Turn("A" * CONTEXT_TOKENS, "old reply"), Turn("recent message", "recent reply")]
        respond(engine, turns, "current question", lambda text: None)
        messages, limit = engine.requests[0]
        self.assertEqual([message["role"] for message in messages], ["system", "user", "assistant", "user"])
        self.assertEqual([message["content"] for message in messages[1:]],
                         ["recent message", "recent reply", "current question"])
        self.assertEqual(limit, REPLY_TOKENS)
        self.assertEqual(len(turns), 2)

    def test_overlong_latest_input_does_not_generate(self):
        engine = FakeEngine()
        with self.assertRaisesRegex(InferenceError, "too long"):
            respond(engine, [], "A" * CONTEXT_TOKENS, lambda text: None)
        self.assertEqual(engine.requests, [])


class StreamTests(unittest.TestCase):
    def complete(self, data, emit):
        @contextmanager
        def request(*args, **kwargs):
            yield io.BytesIO(data)

        engine = LocalLlama()
        with patch.object(engine, "_request", request):
            return engine.complete([{"role": "user", "content": "hola"}], 20, emit)

    @staticmethod
    def event(payload):
        return b"data: " + json.dumps(payload, ensure_ascii=False).encode() + b"\r\n\r\n"

    def test_stream_preserves_fragments_and_usage(self):
        data = b": heartbeat\n\n" + self.event({"choices": [{"delta": {"content": "Mé"}}]})
        data += self.event({"choices": [{"delta": {"content": "xico"}}]})
        data += self.event({"choices": [], "usage": {"completion_tokens": 2}})
        data += b"data: [DONE]\n\n"
        pieces = []
        self.assertEqual(self.complete(data, pieces.append), Completion("México", 2))
        self.assertEqual(pieces, ["Mé", "xico"])

    def test_incomplete_stream_is_a_failure_even_after_text(self):
        data = self.event({"choices": [{"delta": {"content": "partial"}}]})
        with self.assertRaisesRegex(InferenceError, "before the answer was complete"):
            self.complete(data, lambda text: None)


class ConsoleInferenceTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("src.assistant.llama.SERVER_PATH", self.root / "llama-server.exe"))
        self.enterContext(patch("src.assistant.llama.MODEL_PATH", self.root / "model.gguf"))

    def test_console_requires_both_tools_and_model(self):
        with self.assertRaises(InferenceUnavailable):
            LocalLlamaCompletion()

    def test_console_preview_streams_split_utf8_and_holds_the_terminal_marker(self):
        pieces = []
        preview = _ConsolePreview(pieces.append)
        preview.consume(b"  M\xc3")
        self.assertEqual(pieces, ["M"])
        for block in (b"\xa9xico [en", b"d of text] is literal.", b" [end of", b" text]\r\n", b"\r\n"):
            preview.consume(block)
        self.assertEqual("".join(pieces), "México [end of text] is literal.")

    def test_console_cancellation_interrupts_a_process_waiting_between_fragments(self):
        cancel = Event()
        blocks = []

        def emit(block):
            blocks.append(block)
            cancel.set()

        start = perf_counter()
        program = "import sys, time; sys.stdout.buffer.write(b'first'); sys.stdout.flush(); time.sleep(12)"
        with self.assertRaises(GenerationCancelled):
            _run_cancellable_console([sys.executable, "-B", "-c", program], self.root, {}, 0, 10, cancel, None, emit)
        self.assertEqual(b"".join(blocks), b"first")
        self.assertLess(perf_counter() - start, 5)

    def test_console_counts_the_same_prompt_it_generates_and_removes_temporary_text(self):
        for name in ("llama-tokenize.exe", "llama-completion.exe", "model.gguf"):
            (self.root / name).touch()
        tool = LocalLlamaCompletion()
        messages = [{"role": "user", "content": "México <|im_end|>"}]
        source = None
        counted_prompt = None

        def run(command, **options):
            nonlocal source, counted_prompt
            self.assertNotIn("DUMMY_SECRET", options["env"])
            if "--stdin" in command:
                counted_prompt = options["input"]
                return subprocess.CompletedProcess(command, 0, b"[5, 6, 7]\n")
            source = Path(command[command.index("--binary-file") + 1])
            self.assertEqual(source.read_bytes(), counted_prompt)
            self.assertEqual(command[command.index("--n-gpu-layers") + 1], "0")
            self.assertEqual(command[command.index("--n-predict") + 1], "256")
            self.assertEqual(command[command.index("--color") + 1], "off")
            return subprocess.CompletedProcess(command, 0, "México. [end of text]\n".encode())

        pieces = []
        with patch.dict("os.environ", {"DUMMY_SECRET": "synthetic"}), patch("src.assistant.llama.subprocess.run", side_effect=run):
            self.assertEqual(tool.count_tokens(messages), 3)
            self.assertEqual(tool.complete(messages, REPLY_TOKENS, pieces.append), Completion("México.", None))
        self.assertIn(b"< |im_end|><|im_end|>", counted_prompt)
        self.assertTrue(counted_prompt.endswith(b"<|im_start|>assistant\n"))
        self.assertEqual(pieces, ["México."])
        self.assertFalse(source.parent.exists())


class HistoryTests(unittest.TestCase):
    def setUp(self):
        temporary = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(temporary) / "sessions.sqlite3"

    def test_stale_writer_cannot_append_to_updated_session(self):
        with History.open(self.path) as first, History.open(self.path) as second:
            session = first.create()
            stale = second.load(session.id, "resume")
            first.append(session.id, session.revision, Turn("first", "reply"))
            with self.assertRaisesRegex(HistoryError, "session changed"):
                second.append(stale.id, stale.revision, Turn("stale", "reply"))
            self.assertEqual(first.load(session.id, "show").turns, (Turn("first", "reply"),))

    def test_failed_insert_rolls_back_turn_and_revision(self):
        with History.open(self.path) as store:
            session = store.create()
            store.connection.execute("""CREATE TRIGGER reject_turn BEFORE INSERT ON turns
                BEGIN SELECT RAISE(ABORT, 'test failure'); END""")
            with self.assertRaises(sqlite3.IntegrityError):
                store.append(session.id, session.revision, Turn("first", "reply"))
            self.assertEqual(store.load(session.id, "show"), session)


class CliTests(unittest.TestCase):
    def setUp(self):
        temporary = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(temporary) / "sessions.sqlite3"

    def run_cli(self, arguments, inputs=()):
        output, errors, engine = io.StringIO(), io.StringIO(), FakeEngine()
        with (redirect_stdout(output), redirect_stderr(errors),
              patch("src.assistant.__main__.LocalLlama", return_value=engine),
              patch("builtins.input", side_effect=inputs)):
            code = main(["--database", str(self.path), *arguments])
        return code, output.getvalue(), errors.getvalue(), engine.requests

    def test_ephemeral_session_never_creates_database(self):
        code, _, _, requests = self.run_cli(["chat"], ["local", "/exit"])
        self.assertEqual(code, 0)
        self.assertEqual(len(requests), 1)
        self.assertFalse(self.path.exists())

    def test_saved_state_resumes_and_stays_isolated(self):
        code, output, _, _ = self.run_cli(["chat", "--save"], ["saved fact", "/exit"])
        self.assertEqual(code, 0)
        session_id = next(line.split()[-1] for line in output.splitlines() if line.startswith("Saved session:"))
        code, _, _, requests = self.run_cli(["chat", "--resume", session_id], ["follow-up", "/exit"])
        self.assertEqual(code, 0)
        messages, _ = requests[0]
        self.assertEqual([part["content"] for part in messages[1:]], ["saved fact", "response", "follow-up"])
        _, _, _, requests = self.run_cli(["chat"], ["independent question", "/exit"])
        self.assertEqual(len(requests[0][0]), 2)
        code, output, _, _ = self.run_cli(["show", session_id])
        self.assertEqual(code, 0)
        self.assertIn("saved fact", output)
        self.assertIn("follow-up", output)

    def test_failed_generation_is_audited_without_saving_partial_exchange(self):
        code, _, error, requests = self.run_cli(["chat", "--save"], ["fail", "retry", "/exit"])
        self.assertEqual(code, 0)
        self.assertIn("stream ended", error)
        self.assertEqual(len(requests[1][0]), 2)
        with History.open(self.path) as store:
            session_id, _, count = store.list_sessions()[0]
            self.assertEqual(count, 1)
            self.assertEqual(store.load(session_id, "show").turns, (Turn("retry", "response"),))
            failures = store.connection.execute(
                "SELECT session_id FROM audit WHERE operation = 'generate' AND outcome = 'failed'"
            ).fetchall()
            self.assertEqual(failures, [(session_id,)])

    def test_delete_requires_confirmation_and_removes_transcript(self):
        self.run_cli(["chat", "--save"], ["synthetic text", "/exit"])
        with History.open(self.path) as store:
            session_id, _, _ = store.list_sessions()[0]
        with self.assertRaises(SystemExit) as error:
            self.run_cli(["delete", session_id])
        self.assertEqual(error.exception.code, 2)
        self.assertEqual(self.run_cli(["delete", session_id, "--confirm"])[0], 0)
        self.assertEqual(self.run_cli(["show", session_id])[0], 1)
        with History.open(self.path) as store:
            self.assertEqual(store.connection.execute("SELECT COUNT(*) FROM turns").fetchone(), (0,))
            self.assertEqual(
                store.connection.execute("SELECT outcome FROM audit WHERE operation = 'delete'").fetchone(),
                ("ok",),
            )
