"""Bounded image text extraction with the local Windows OCR engine."""

import base64
import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event

from .llama import _run_cancellable_console


MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGE_SIDE = 4096
MAX_IMAGE_PIXELS = 12_000_000
MAX_TEXT_CHARS = 12_000
TIMEOUT_SECONDS = 20
OCR_LANGUAGES = {"es": "es-MX", "en": "en-US"}
OCR_FORMATS = {"image/png": ("png", b"\x89PNG\r\n\x1a\n"), "image/jpeg": ("jpeg", b"\xff\xd8\xff")}
_WORKER = Path(__file__).with_name("ocr_windows.ps1")


class ImageOcrError(Exception):
    """A safe OCR error code for the local dashboard."""


class LocalImageOcr:
    @staticmethod
    def _windows_shell() -> Path | None:
        system_root = os.environ.get("SystemRoot")
        if not system_root:
            return None
        shell = Path(system_root) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        return shell if shell.is_file() else None

    def ready(self) -> bool:
        return self._windows_shell() is not None and _WORKER.is_file()

    def recognize(
        self, content: bytes, mime: str, language: str, *, timeout: float = TIMEOUT_SECONDS, cancel: Event | None = None,
    ) -> str:
        if mime not in OCR_FORMATS or language not in OCR_LANGUAGES or len(content) > MAX_IMAGE_BYTES:
            raise ImageOcrError("imageInvalid")
        image_format, signature = OCR_FORMATS[mime]
        if not content.startswith(signature):
            raise ImageOcrError("imageInvalid")
        windows_shell = self._windows_shell()
        if windows_shell is None or not _WORKER.is_file():
            raise ImageOcrError("imageUnavailable")

        # Keep the interpreter command fixed. The file reference and language enter through stdin.
        script = base64.b64encode(_WORKER.read_text(encoding="utf-8").encode("utf-16-le")).decode("ascii")
        system_variables = {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP", "PSMODULEPATH"}
        environment = {key: value for key, value in os.environ.items() if key.upper() in system_variables}
        try:
            with TemporaryDirectory(prefix="assistant-image-") as directory:
                image = Path(directory) / f"input.{image_format}"
                image.write_bytes(content)
                request = json.dumps({"path": str(image), "language": OCR_LANGUAGES[language], "format": image_format,
                                      "max_side": MAX_IMAGE_SIDE, "max_pixels": MAX_IMAGE_PIXELS}).encode("utf-8")
                command = [str(windows_shell), "-NoProfile", "-NonInteractive", "-EncodedCommand", script]
                flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
                if cancel is None:
                    result = subprocess.run(command, env=environment, input=request, stdout=subprocess.PIPE,
                                            stderr=subprocess.DEVNULL, timeout=timeout, creationflags=flags)
                else:
                    result = _run_cancellable_console(command, windows_shell.parent, environment, flags,
                                                      timeout, cancel, request, None)
        except subprocess.TimeoutExpired:
            raise ImageOcrError("imageTimeout") from None
        except OSError:
            raise ImageOcrError("imageFailed") from None
        if result.returncode:
            code = {2: "imageInvalid", 3: "imageUnavailable", 4: "imageDimensions"}.get(result.returncode, "imageFailed")
            raise ImageOcrError(code)
        try:
            payload = json.loads(result.stdout.decode("utf-8-sig"))
        except (UnicodeError, ValueError):
            raise ImageOcrError("imageFailed") from None
        text = payload.get("text") if isinstance(payload, dict) else None
        if not isinstance(text, str):
            raise ImageOcrError("imageFailed")
        if not text.strip():
            raise ImageOcrError("imageNoText")
        if len(text) > MAX_TEXT_CHARS:
            raise ImageOcrError("imageTextLimit")
        return text.strip()
