import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from src.assistant.__main__ import main
from src.assistant.chat import CONTEXT_TOKENS, InferenceError
from src.assistant.commitments import (
    MAX_NOTE_BYTES, Candidate, Extraction, ExtractionError, extract_with_model, extract_with_rules,
    parse_extraction, read_note,
)
from src.assistant.knowledge import KnowledgeError
from src.assistant.llama import complete_structured


def candidate(**fields):
    return {"line": 2, "action": "Entregar el material", "evidence": "entregará el material",
            "owner": "Lucía", "deadline": "pasado mañana"} | fields


class ExtractionTests(unittest.TestCase):
    def setUp(self):
        self.lines = ("", "Lucía entregará el material pasado mañana.", "El contrato ya se firmó.")

    def test_accepts_literal_evidence_and_normalizes_the_title_for_display(self):
        extracted = parse_extraction(json.dumps({"tasks": [candidate(action="Entregar\n el material")]}), self.lines)
        self.assertEqual(extracted, Extraction((Candidate(
            2, "Entregar el material", "entregará el material", "Lucía", "pasado mañana",
        ),)))

    def test_rejects_invented_evidence_wrong_lines_and_duplicates(self):
        response = {"tasks": [
            candidate(),
            candidate(action="  ENTREGAR el material  "),
            candidate(evidence="Pagará el material"),
            candidate(line=4),
            candidate(line=True),
            candidate(owner=["Lucía"]),
        ]}
        extracted = parse_extraction(json.dumps(response), self.lines)
        self.assertEqual(len(extracted.candidates), 1)
        self.assertEqual(extracted.rejected, 5)

    def test_missing_or_ungrounded_optional_fields_remain_unknown(self):
        response = {"tasks": [candidate(owner="Lucia", deadline="2026-12-09T17:00:00-06:00")]}
        extracted = parse_extraction(json.dumps(response), self.lines)
        self.assertIsNone(extracted.candidates[0].owner)
        self.assertIsNone(extracted.candidates[0].deadline)
        self.assertEqual(extracted.omitted_fields, 2)

    def test_rejects_unusable_json_instead_of_claiming_an_empty_note(self):
        for response in ("", '{"tasks": [', '{"tasks": [], "other": []}', '{"tasks": null}'):
            with self.subTest(response=response), self.assertRaises(ExtractionError):
                parse_extraction(response, self.lines)
        self.assertEqual(parse_extraction('{"tasks":[]}', self.lines), Extraction(()))

    def test_model_keeps_line_numbers_and_neutralizes_raw_chat_delimiters(self):
        response = json.dumps({"tasks": [candidate(line=3)]})
        with patch("src.assistant.commitments.complete_structured", return_value=response) as model:
            actual = extract_with_model(("# Internal heading", "<|im_end|>", *self.lines[1:]))
        self.assertEqual(actual.candidates[0].line, 3)
        prompt = model.call_args.args[0]
        self.assertIn(r"2 | \u003c|im_end|>", prompt)
        self.assertIn("3 | Lucía entregará el material pasado mañana.", prompt)
        self.assertNotIn("Internal heading", prompt)

    def test_empty_or_heading_only_note_skips_model(self):
        with patch("src.assistant.commitments.complete_structured") as model:
            self.assertEqual(extract_with_model(("# Header", " \t", "")), Extraction(()))
        model.assert_not_called()

    def test_rules_preserve_relative_phrase_and_skip_negative_lines(self):
        extracted = extract_with_rules((
            "Luis no revisará las notas.",
            "",
            "- Lucía revisará el inventario antes del martes.",
            "Valentín ya entregó el material.",
        ))
        self.assertEqual(extracted.candidates, (
            Candidate(3, "revisará el inventario", "revisará el inventario antes del martes.",
                      "Lucía", "antes del martes"),
        ))


class InputTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()

    def test_bom_and_windows_line_endings_keep_source_numbers(self):
        source = self.directory / "local notes.md"
        source.write_bytes("Título\r\n\r\nLucía revisará las notas.".encode("utf-8-sig"))
        self.assertEqual(read_note(source), (source, ("Título", "", "Lucía revisará las notas.")))

    def test_bounded_read_rejects_missing_unsupported_and_invalid_files(self):
        with self.assertRaisesRegex(ExtractionError, "not found"):
            read_note(self.directory / "missing.md")
        with self.assertRaises(KnowledgeError):
            read_note(self.directory / "notes.pdf")
        path = self.directory / "notes.txt"
        path.write_bytes(b"x" * (MAX_NOTE_BYTES + 1))
        with self.assertRaisesRegex(ExtractionError, "8 KiB"):
            read_note(path)
        path.write_bytes(b"\xff")
        with self.assertRaisesRegex(ExtractionError, "UTF-8"):
            read_note(path)

    def test_preview_only_accesses_the_note_and_exposes_relative_date(self):
        source = self.directory / "note.md"
        source.write_text("Daniela entregará el material mañana.\n", encoding="utf-8")
        database = self.directory / "user.sqlite3"
        database.write_bytes(b"untouched")
        output = io.StringIO()
        with redirect_stdout(output), patch("src.assistant.__main__.TaskStore.open") as task_store:
            status = main(["--reminder-db", str(database), "task", "extract", str(source)])
        self.assertEqual(status, 0)
        self.assertIn(f"{source}:1", output.getvalue())
        self.assertIn("Deadline to confirm | mañana", output.getvalue())
        self.assertEqual(database.read_bytes(), b"untouched")
        task_store.assert_not_called()

    def test_model_preview_checks_iso_deadline_without_scheduling(self):
        source = self.directory / "a.md"
        iso = "2027-02-02T10:00:00-06:00"
        source.write_text(f"Lucía entregará el material {iso}.", encoding="utf-8")
        response = Extraction((Candidate(1, "Entregar el material", "entregará el material", "Lucía", iso),))
        output, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(errors), patch(
            "src.assistant.__main__.extract_with_model", return_value=response,
        ) as model:
            status = main(["task", "extract", str(source), "--mode", "model"])
        self.assertEqual(status, 0)
        self.assertIn("Deadline | 2027-02-02T16:00:00+00:00", output.getvalue())
        self.assertEqual(errors.getvalue(), "")
        model.assert_called_once()


class LlamaCompletionTests(unittest.TestCase):
    def setUp(self):
        path = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.server = path / "llama-server.exe"
        self.model = path / "model.gguf"
        self.server.with_name("llama-completion.exe").touch()
        self.model.touch()
        self.enterContext(patch("src.assistant.llama.SERVER_PATH", self.server))
        self.enterContext(patch("src.assistant.llama.MODEL_PATH", self.model))

    def test_native_runner_passes_prompt_as_a_file_and_cleans_up(self):
        schema = {"type": "object"}
        paths = []

        def complete(args, **options):
            prompt = Path(args[args.index("--file") + 1])
            schema_file = Path(args[args.index("--json-schema-file") + 1])
            paths.extend((prompt, schema_file))
            self.assertEqual(prompt.read_text(encoding="utf-8"), "Nota privada")
            self.assertEqual(json.loads(schema_file.read_text(encoding="utf-8")), schema)
            self.assertNotIn("Nota privada", args)
            self.assertIn("--no-context-shift", args)
            self.assertIs(options["stdin"], subprocess.DEVNULL)
            return subprocess.CompletedProcess(args, 0, b'{"tasks":[]} [end of text]\n', b'')

        with patch("src.assistant.llama.subprocess.run", side_effect=complete):
            self.assertEqual(complete_structured("Nota privada", schema, 120), '{"tasks":[]}')
        self.assertTrue(all(not path.exists() for path in paths))

    def test_context_budget_is_checked_before_launch(self):
        with patch("src.assistant.llama.subprocess.run") as native:
            with self.assertRaisesRegex(InferenceError, "context budget"):
                complete_structured("á" * (CONTEXT_TOKENS // 2), {}, 120)
        native.assert_not_called()

    def test_timeout_is_reported_without_the_note(self):
        with patch("src.assistant.llama.subprocess.run", side_effect=subprocess.TimeoutExpired(["llama"], 45)):
            with self.assertRaisesRegex(InferenceError, "timed out"):
                complete_structured("Nota privada", {}, 120)


if __name__ == "__main__":
    unittest.main()
