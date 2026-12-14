import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.evaluate_qwen_open_vision import CASES, Case, check_inputs


class QwenOpenVisionEvaluationTests(unittest.TestCase):
    def test_paired_charts_send_identical_prompts_without_references(self):
        center, north = (next(case for case in CASES if case.name == name)
                         for name in ("chart-center", "chart-north"))
        self.assertEqual(center.prompt, north.prompt)
        self.assertNotEqual(center.image, north.image)
        self.assertNotEqual(center.reference, north.reference)
        self.assertNotIn(center.reference, center.prompt)
        self.assertNotIn(north.reference, north.prompt)

    def test_selected_photo_must_match_its_published_digest(self):
        case = Case("photo", "photo.png", "¿Qué se ve?", "A visible object.")
        content = b"fixture bytes"
        digest = hashlib.sha256(content).hexdigest()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / case.image
            with patch.dict("scripts.evaluate_qwen_open_vision.PHOTO_HASHES", {case.image: digest}):
                with self.assertRaisesRegex(ValueError, "Missing evaluation image"):
                    check_inputs(root, (case,))
                path.write_bytes(content)
                check_inputs(root, (case,))
                path.write_bytes(b"changed fixture bytes")
                with self.assertRaisesRegex(ValueError, "Unexpected SHA-256"):
                    check_inputs(root, (case,))
