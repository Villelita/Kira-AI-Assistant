import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from scripts.evaluate_qwen_vision import BLUE, RED, SIDES, WIDTH, make_fixtures, parse_answer, summarize


class QwenVisionEvaluationTests(unittest.TestCase):
    def test_answer_parser_checks_the_letter_and_rejects_a_conflicting_label(self):
        self.assertEqual(parse_answer("A", SIDES), "A")
        self.assertEqual(parse_answer("Respuesta: B. A la derecha.", SIDES), "B")
        self.assertEqual(parse_answer("C) No se puede determinar", SIDES), "C")
        self.assertIsNone(parse_answer("A. A la derecha", SIDES))
        self.assertIsNone(parse_answer("A o B", SIDES))
        self.assertIsNone(parse_answer("", SIDES))

    def test_swapped_fixture_places_opposite_colors_at_the_same_positions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            make_fixtures(root)

            def pixel(name, x, y):
                png = (root / name).read_bytes()
                self.assertEqual(png[37:41], b"IDAT")
                length = struct.unpack(">I", png[33:37])[0]
                pixels = zlib.decompress(png[41:41 + length])
                offset = y * (WIDTH * 3 + 1) + 1 + x * 3
                return pixels[offset:offset + 3]

            self.assertEqual(pixel("shapes-left.png", 119, 167), RED)
            self.assertEqual(pixel("shapes-left.png", 329, 167), BLUE)
            self.assertEqual(pixel("shapes-right.png", 119, 167), BLUE)
            self.assertEqual(pixel("shapes-right.png", 329, 167), RED)

    def test_summary_counts_unsupported_guesses_apart_from_format_errors(self):
        cases = [
            {"expected": "A", "answer": "A", "seconds": 2.0, "peak_working_set_mib": 300.0},
            {"expected": "B", "answer": None, "seconds": 3.0, "peak_working_set_mib": None},
            {"expected": "C", "answer": "C", "seconds": 4.0, "peak_working_set_mib": 350.0},
            {"expected": "C", "answer": "A", "seconds": 5.0, "peak_working_set_mib": 150.0},
        ]
        self.assertEqual(summarize(cases), {
            "visual_correct": 1, "visual_total": 2, "hidden_abstained": 1, "hidden_total": 2,
            "hidden_guessed": 1, "invalid_answers": 1, "median_seconds": 3.5, "min_seconds": 2.0,
            "max_seconds": 5.0, "peak_working_set_mib": 350.0,
        })
