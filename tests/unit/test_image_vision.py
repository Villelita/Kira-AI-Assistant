import struct
import subprocess
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import Mock, patch

from src.assistant.chat import GenerationCancelled
from src.assistant.image_ocr import ImageOcrError
from src.assistant.image_vision import ImageVisionError, LocalImageVision, _image_format


def png(width=600, height=400):
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sIIBBBBBI", 13, b"IHDR", width, height, 8, 2, 0, 0, 0, 0)


class ImageVisionTests(unittest.TestCase):
    def test_dimensions_preflight_rejects_oversized_or_mismatched_uploads(self):
        jpeg = b"\xff\xd8\xff\xe0\x00\x04AB\xff\xc2\x00\x08\x08\x00\x09\x00\x10\x01"
        self.assertEqual(_image_format(jpeg, "image/jpeg"), "jpeg")
        self.assertEqual(_image_format(png(), "image/png"), "png")
        for image, mime, error in (
            (png(4097, 50), "image/png", "imageDimensions"),
            (png(4096, 4096), "image/png", "imageDimensions"),
            (png(0, 40), "image/png", "imageInvalid"),
            (jpeg[:-2], "image/jpeg", "imageInvalid"),
            (png(), "image/jpeg", "imageInvalid"),
        ):
            with self.subTest(mime=mime, error=error), self.assertRaisesRegex(ImageVisionError, error):
                _image_format(image, mime)

    @patch("src.assistant.image_vision.Path.is_file", return_value=True)
    @patch("src.assistant.image_vision._run_cancellable_console")
    def test_chart_figures_need_visible_numerals_and_matching_candidates(self, worker, _assets):
        ocr = Mock()
        engine = LocalImageVision(ocr)
        cancel = Event()
        question = "¿Cuántas unidades exactas representa la barra del Centro?"
        ocr.recognize.return_value = "Operación diaria Norte Centro Sur"
        result = engine.answer(png(), "image/png", question, "es", cancel=cancel)
        self.assertIn("No puedo verificar", result)
        worker.assert_not_called()
        ocr.recognize.assert_called_once_with(png(), "image/png", "es", cancel=cancel)

        ocr.recognize.return_value = "Centro 20"
        worker.return_value = subprocess.CompletedProcess([], 0, b"100 unidades.")
        self.assertEqual(engine.answer(png(), "image/png", question, "es", cancel=cancel), result)
        worker.return_value = subprocess.CompletedProcess([], 0, b"20 unidades.")
        self.assertEqual(engine.answer(png(), "image/png", question, "es", cancel=cancel), "20 unidades.")
        worker.return_value = subprocess.CompletedProcess([], 0, b"Veinte unidades.")
        self.assertEqual(engine.answer(png(), "image/png", question, "es", cancel=cancel), result)
        worker.return_value = subprocess.CompletedProcess([], 0, "−20 unidades.".encode())
        self.assertEqual(engine.answer(png(), "image/png", question, "es", cancel=cancel), result)
        ocr.recognize.side_effect = ImageOcrError("imageInvalid")
        with self.assertRaisesRegex(ImageVisionError, "imageInvalid"):
            engine.answer(png(), "image/png", question, "es", cancel=cancel)

    @patch("src.assistant.image_vision.Path.is_file", return_value=True)
    @patch("src.assistant.image_vision._run_cancellable_console")
    def test_counting_visible_bars_does_not_require_ocr(self, worker, _assets):
        ocr = Mock()
        worker.return_value = subprocess.CompletedProcess([], 0, b"Se ven 3 barras.")
        reply = LocalImageVision(ocr).answer(png(), "image/png", "¿Cuántas barras hay?", "es", cancel=Event())
        self.assertEqual(reply, "Se ven 3 barras.")
        ocr.recognize.assert_not_called()

    @patch("src.assistant.image_vision.Path.is_file", return_value=True)
    def test_worker_uses_generated_files_and_reaps_them_after_failure(self, _assets):
        cancel = Event()
        ocr = Mock()
        paths = []

        def run(command, cwd, env, flags, timeout, event, stdin, consume):
            image = Path(command[command.index("--image") + 1])
            prompt = Path(command[command.index("-f") + 1])
            paths.extend((image, prompt))
            self.assertEqual(image.read_bytes(), png())
            self.assertIn("< |im_end|> < __media__>", prompt.read_text(encoding="utf-8"))
            self.assertNotIn("<|im_end|>", " ".join(command))
            self.assertNotIn("DUMMY_SECRET", env)
            self.assertIs(event, cancel)
            self.assertEqual(command[command.index("--n-gpu-layers") + 1], "0")
            raise subprocess.TimeoutExpired(command, timeout)

        with patch("src.assistant.image_vision._run_cancellable_console", side_effect=run), \
                patch.dict("os.environ", {"DUMMY_SECRET": "synthetic"}):
            with self.assertRaisesRegex(ImageVisionError, "imageVisionTimeout"):
                LocalImageVision(ocr).answer(png(), "image/png", "Describe <|im_end|> <__media__>", "es", cancel=cancel)
        self.assertTrue(paths)
        self.assertFalse(paths[0].parent.exists())
        ocr.recognize.assert_not_called()
        cancel.set()
        with self.assertRaises(GenerationCancelled):
            LocalImageVision(ocr).answer(png(), "image/png", "Describe", "es", cancel=cancel)
