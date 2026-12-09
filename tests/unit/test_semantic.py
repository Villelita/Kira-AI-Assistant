import io
import json
import math
import tempfile
import unittest
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from src.assistant.__main__ import main
from src.assistant.chat import Completion, InferenceError
from src.assistant.document_answers import SELECTION_MESSAGE
from src.assistant.embeddings import DIMENSIONS, MODEL_KEY, VECTOR, LocalEmbeddings, encode_vector
from src.assistant.knowledge import KnowledgeIndex
from src.assistant.semantic import build_embeddings, rank_passages


def axis(position):
    values = [0.0] * DIMENSIONS
    values[position] = 1.0
    return VECTOR.pack(*values)


class FakeEmbeddings:
    def __init__(self):
        self.inputs = []
        self.running = False

    def __enter__(self):
        self.running = True
        return self

    def __exit__(self, *args):
        self.running = False

    def embed(self, texts):
        self.inputs.extend(texts)
        return [axis(0 if "seguridad" in text else 1) for text in texts]

    def query(self, question):
        return axis(0)


class EmbeddingResponseTests(unittest.TestCase):
    def test_float32_codec_normalizes_and_rejects_bad_vectors(self):
        values = [3.0, 4.0] + [0.0] * (DIMENSIONS - 2)
        stored = VECTOR.unpack(encode_vector(values))
        self.assertAlmostEqual(math.sumprod(stored, stored), 1.0, places=6)
        for bad in ([0.0] * DIMENSIONS, values[:-1], [float("nan"), *values[1:]], [True, *values[1:]]):
            with self.subTest(kind=bad[0], length=len(bad)), self.assertRaises(InferenceError):
                encode_vector(bad)

    def test_response_indexes_control_batch_order(self):
        engine = LocalEmbeddings()
        first = list(VECTOR.unpack(axis(0)))
        second = list(VECTOR.unpack(axis(1)))

        @contextmanager
        def response(path, body):
            self.assertEqual(path, "/v1/embeddings")
            self.assertEqual(body["input"], ["primero", "segundo"])
            data = [{"index": 1, "embedding": second}, {"index": 0, "embedding": first}]
            yield io.BytesIO(json.dumps({"data": data}).encode())

        with patch.object(engine, "_request", response):
            self.assertEqual(engine.embed(["primero", "segundo"]), [axis(0), axis(1)])

    def test_malformed_batch_is_rejected(self):
        engine = LocalEmbeddings()

        @contextmanager
        def response(*args):
            vector = list(VECTOR.unpack(axis(0)))
            data = [{"index": 0, "embedding": vector}, {"index": 0, "embedding": vector}]
            yield io.BytesIO(json.dumps({"data": data}).encode())

        with patch.object(engine, "_request", response), self.assertRaises(InferenceError):
            engine.embed(["primero", "segundo"])

    def test_unexpected_weight_cannot_use_the_pinned_model_key(self):
        with tempfile.TemporaryDirectory() as temporary:
            model = Path(temporary) / "other.gguf"
            model.write_bytes(b"different weights")
            with patch("src.assistant.embeddings.EMBEDDING_PATH", model):
                with self.assertRaisesRegex(InferenceError, "SHA-256"), LocalEmbeddings():
                    self.fail("Unexpected weights were accepted")


class SemanticIndexTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.database = self.root / "knowledge.sqlite3"
        self.index = self.enterContext(KnowledgeIndex.open(self.database))

    def source(self, name, text):
        path = self.root / name
        path.write_text(text, encoding="utf-8")
        self.index.add(path)
        return path

    def test_vectors_persist_with_original_citation_and_rank_by_cosine(self):
        self.source("agenda.md", "El taller será el jueves.")
        note = self.source("copia.md", "# Archivos\n\nHaga una copia de seguridad el viernes.")
        with KnowledgeIndex.open(self.database) as reopened:
            self.assertEqual(reopened.embedding_coverage(MODEL_KEY), (0, 3))
            self.assertEqual(build_embeddings(reopened, FakeEmbeddings()), 3)
        with KnowledgeIndex.open(self.database) as reopened:
            ranked = rank_passages(reopened, axis(0))
            self.assertEqual((ranked[0].source, ranked[0].first_line), (note, 3))
            self.assertEqual(ranked[1].source.name, "agenda.md")
            self.assertEqual(reopened.search("respaldo"), [])

    def test_refresh_and_remove_invalidate_vectors_and_an_unchanged_add_does_not(self):
        backup = self.source("copia.md", "Haga una copia de seguridad el viernes.")
        calendar = self.source("agenda.md", "El taller será el jueves.")
        self.assertEqual(build_embeddings(self.index, FakeEmbeddings()), 2)
        self.index.add(backup)
        self.assertEqual(self.index.embedding_coverage(MODEL_KEY), (2, 2))
        with KnowledgeIndex.open(self.database) as writer:
            backup.write_text("La copia de seguridad pasa al lunes.", encoding="utf-8")
            writer.add(backup)
        self.assertEqual(self.index.embedding_coverage(MODEL_KEY), (1, 2))
        self.assertEqual([p.source for p in rank_passages(self.index, axis(0))], [calendar])
        self.index.remove(calendar)
        self.assertEqual(self.index.embedding_coverage(MODEL_KEY), (0, 1))
        self.assertEqual(self.index.connection.execute("SELECT COUNT(*) FROM passage_embeddings").fetchone(), (0,))
        self.assertTrue(calendar.is_file())
        self.assertEqual(build_embeddings(self.index, FakeEmbeddings()), 1)
        self.assertEqual(rank_passages(self.index, axis(0))[0].text, "La copia de seguridad pasa al lunes.")

    def test_changed_or_removed_snapshot_cannot_receive_a_previous_vector(self):
        path = self.source("copia.md", "Copia de seguridad el viernes.")
        batch = self.index.pending_embeddings(MODEL_KEY, after=0, limit=8)
        with KnowledgeIndex.open(self.database) as writer:
            writer.remove(path)
            path.write_text("Copia de seguridad el lunes.", encoding="utf-8")
            writer.add(path)
        self.assertEqual(self.index.store_embeddings(MODEL_KEY, batch, [axis(0)]), 0)
        self.assertEqual(self.index.embedding_coverage(MODEL_KEY), (0, 1))

    def test_incompatible_version_is_rebuilt_and_retry_skips_finished_vectors(self):
        self.source("copia.md", "Copia de seguridad el viernes.")
        batch = self.index.pending_embeddings(MODEL_KEY, after=0, limit=8)
        self.index.store_embeddings("old-model", batch, [axis(1)])
        self.assertEqual(self.index.embedding_coverage(MODEL_KEY), (0, 1))
        encoder = FakeEmbeddings()
        self.assertEqual(build_embeddings(self.index, encoder), 1)
        self.assertEqual(build_embeddings(self.index, encoder), 0)
        self.assertEqual(encoder.inputs, ["copia\nCopia de seguridad el viernes."])

    def test_batch_length_mismatch_cannot_commit_partial_results(self):
        self.source("copia.md", "Copia de seguridad el viernes.\n\nEl taller será el jueves.")
        batch = self.index.pending_embeddings(MODEL_KEY, after=0, limit=8)
        with self.assertRaises(ValueError):
            self.index.store_embeddings(MODEL_KEY, batch, [axis(0)])
        self.assertEqual(self.index.embedding_coverage(MODEL_KEY), (0, 2))

    def test_retry_resumes_after_later_batch_failure(self):
        self.source("notas.md", "\n\n".join(f"Nota {number}." for number in range(10)))

        class FailingEncoder(FakeEmbeddings):
            def embed(self, texts):
                if self.inputs:
                    raise InferenceError("second batch failed")
                return super().embed(texts)

        with self.assertRaisesRegex(InferenceError, "second batch failed"):
            build_embeddings(self.index, FailingEncoder())
        self.assertEqual(self.index.embedding_coverage(MODEL_KEY), (8, 10))
        encoder = FakeEmbeddings()
        self.assertEqual(build_embeddings(self.index, encoder), 2)
        self.assertEqual(encoder.inputs, ["notas\nNota 8.", "notas\nNota 9."])

    def test_previous_lexical_database_can_be_opened_and_extended(self):
        self.source("copia.md", "Copia de seguridad el viernes.")
        self.index.connection.execute("DROP TABLE passage_embeddings")
        with KnowledgeIndex.open(self.database) as migrated:
            self.assertEqual(len(migrated.search("viernes")), 1)
            self.assertEqual(build_embeddings(migrated, FakeEmbeddings()), 1)
            self.assertEqual(migrated.embedding_coverage(MODEL_KEY), (1, 1))


class SemanticCliTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.database = self.root / "knowledge.sqlite3"
        self.source = self.root / "copia.md"
        self.source.write_text("Copia de seguridad el viernes.", encoding="utf-8")
        self.encoder = FakeEmbeddings()
        self.run_cli("index", "add", str(self.source))

    def run_cli(self, *arguments):
        output, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            status = main(["--knowledge-db", str(self.database), *arguments])
        return status, output.getvalue(), errors.getvalue()

    def test_missing_and_partial_coverage_are_explicit(self):
        with patch("src.assistant.__main__.LocalEmbeddings", return_value=self.encoder) as factory:
            code, _, error = self.run_cli("search", "--mode", "semantic", "respaldo")
            self.assertEqual(code, 1)
            self.assertIn("index embed", error)
            factory.assert_not_called()
            self.assertIn("1/1", self.run_cli("index", "embed")[1])
            self.assertIn("Embedded 0", self.run_cli("index", "embed")[1])
            factory.assert_called_once()

        another = self.root / "taller.md"
        another.write_text("Taller el jueves.", encoding="utf-8")
        self.run_cli("index", "add", str(another))
        with patch("src.assistant.__main__.LocalEmbeddings", return_value=self.encoder):
            code, lines, error = self.run_cli("search", "respaldo", "--mode", "semantic")
        self.assertEqual(code, 0)
        self.assertIn("copia.md:1-1", lines)
        self.assertNotIn("taller.md", lines)
        self.assertIn("1/2", error)

    def test_semantic_ask_closes_encoder_before_answering_and_uses_original_source(self):
        encoder = self.encoder
        test = self

        class AnswerEngine:
            def __enter__(self):
                test.assertFalse(encoder.running)
                return self

            def __exit__(self, *args):
                return None

            def count_tokens(self, messages):
                return 20

            def complete(self, messages, max_tokens, emit):
                text = "[1]" if messages[0]["content"] == SELECTION_MESSAGE else "El viernes."
                return Completion(text, 3)

        with (patch("src.assistant.__main__.LocalEmbeddings", return_value=encoder),
              patch("src.assistant.__main__.LocalLlama", return_value=AnswerEngine())):
            self.run_cli("index", "embed")
            code, output, _ = self.run_cli("ask", "--mode", "semantic", "¿Cuándo es el respaldo?")
        self.assertEqual(code, 0)
        self.assertIn("El viernes. [1]", output)
        self.assertIn("copia.md:1-1", output)
