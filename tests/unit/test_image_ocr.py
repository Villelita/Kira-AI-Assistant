import json
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.evaluate_image_ocr import character_errors
from src.assistant.image_ocr import MAX_IMAGE_BYTES, MAX_IMAGE_PIXELS, MAX_IMAGE_SIDE, TIMEOUT_SECONDS, ImageOcrError, LocalImageOcr


PNG = b"\x89PNG\r\n\x1a\nfixture"
JPEG = b"\xff\xd8\xfffixture"


class ImageOcrTests(unittest.TestCase):
    def test_invalid_format_language_and_size_never_launch_a_process(self):
        with patch("src.assistant.image_ocr.subprocess.run") as run:
            for content, mime, lang in ((PNG, "image/jpeg", "es"), (JPEG, "image/jpeg", "fr"),
                                        (b"text", "image/png", "es"), (b"0" * (MAX_IMAGE_BYTES + 1), "image/png", "es")):
                with self.assertRaisesRegex(ImageOcrError, "imageInvalid"):
                    LocalImageOcr().recognize(content, mime, lang)
            run.assert_not_called()

    def test_upload_uses_a_fixed_command_and_removes_the_temporary_file(self):
        stored_files = []

        def run(command, **options):
            data = json.loads(options["input"])
            image = Path(data["path"])
            stored_files.append(image)
            self.assertEqual(data["language"], "es-MX")
            self.assertEqual(data["format"], "png")
            self.assertEqual((data["max_side"], data["max_pixels"]), (MAX_IMAGE_SIDE, MAX_IMAGE_PIXELS))
            self.assertEqual(image.read_bytes(), PNG)
            self.assertNotIn(str(image), command)
            self.assertNotIn("DUMMY_SECRET", options["env"])
            self.assertEqual(options["timeout"], TIMEOUT_SECONDS)
            return subprocess.CompletedProcess(command, 0, '{"text":"Primera línea\\nSegunda línea"}'.encode())

        with patch.dict("os.environ", {"SystemRoot": "C:/Windows", "DUMMY_SECRET": "synthetic"}), \
                patch("src.assistant.image_ocr.Path.is_file", return_value=True), \
                patch("src.assistant.image_ocr.subprocess.run", side_effect=run):
            self.assertEqual(LocalImageOcr().recognize(PNG, "image/png", "es"), "Primera línea\nSegunda línea")
        self.assertFalse(stored_files[0].parent.exists())

    def test_worker_failures_use_safe_error_codes_and_check_its_output(self):
        with patch.dict("os.environ", {"SystemRoot": "C:/Windows"}), \
                patch("src.assistant.image_ocr.Path.is_file", return_value=True), \
                patch("src.assistant.image_ocr.subprocess.run") as run:
            for status, output, code in ((2, b"private", "imageInvalid"), (3, b"private", "imageUnavailable"),
                                         (4, b"private", "imageDimensions"), (5, b"private", "imageFailed"),
                                         (0, b"bad output", "imageFailed"), (0, b'{"text":" "}', "imageNoText")):
                with self.subTest(code=code), self.assertRaisesRegex(ImageOcrError, code):
                    run.return_value = subprocess.CompletedProcess([], status, output)
                    LocalImageOcr().recognize(JPEG, "image/jpeg", "en")
            run.side_effect = subprocess.TimeoutExpired("worker", TIMEOUT_SECONDS)
            with self.assertRaisesRegex(ImageOcrError, "imageTimeout"):
                LocalImageOcr().recognize(JPEG, "image/jpeg", "en")

    def test_character_metric_normalizes_spaces_and_unicode_without_ignoring_accents(self):
        self.assertEqual(character_errors("Día\n 17", "Di\u0301a 17"), (0, 6))
        self.assertEqual(character_errors("Día", "Dia"), (1, 3))
        self.assertEqual(character_errors("Hola", "ola!"), (2, 4))
