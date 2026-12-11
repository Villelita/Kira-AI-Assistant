"""Measure Windows OCR through the local dashboard on synthetic fixtures."""

import argparse
import json
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter
from unicodedata import normalize

from src.assistant.dashboard import Dashboard, DashboardServer
from src.assistant.image_ocr import TIMEOUT_SECONDS


def character_errors(reference: str, result: str) -> tuple[int, int]:
    expected = " ".join(normalize("NFC", reference).split())
    observed = " ".join(normalize("NFC", result).split())
    previous = list(range(len(observed) + 1))
    for index, character in enumerate(expected, 1):
        current = [index]
        for column, candidate in enumerate(observed, 1):
            current.append(min(previous[column] + 1, current[-1] + 1,
                               previous[column - 1] + (character != candidate)))
        previous = current
    return previous[-1], len(expected)


def evaluate(server: DashboardServer, directory: Path) -> None:
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8-sig"))
    for case in manifest:
        content = (directory / case["file"]).read_bytes()
        connection = HTTPConnection(*server.server_address, timeout=TIMEOUT_SECONDS + 5)
        try:
            start = perf_counter()
            connection.request("POST", "/api/image/ocr", body=content, headers={
                "X-Assistant-Session": server.session_key,
                "X-Assistant-Image-Language": case["language"],
                "Content-Type": case["mime"],
                "Origin": server.origin,
            })
            response = connection.getresponse()
            payload = json.loads(response.read())
            elapsed = perf_counter() - start
        finally:
            connection.close()

        error = payload.get("error")
        label = f"{case['file']} ({case['language']}) | HTTP {response.status} | {elapsed:.2f} s"
        if "error" in case:
            expected = 400 if case["error"] == "imageInvalid" else 422
            if (response.status, error) != (expected, case["error"]):
                raise RuntimeError(f"{label} | unexpected result {error}")
            print(f"{label} | {error}")
        else:
            if response.status == 200:
                text = payload["text"]
            elif response.status == 422 and case["file"] == "blurred.png" and error == "imageNoText":
                text = ""
            else:
                raise RuntimeError(f"{label} | extraction failed with {error}")
            edits, count = character_errors(case["text"], text)
            print(f"{label} | CER {edits}/{count} = {edits / count:.1%} | {text!r}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", default=Path(".local/ocr-eval"))
    args = parser.parse_args()
    with TemporaryDirectory(prefix="assistant-ocr-eval-") as temporary:
        directory = Path(temporary)
        dashboard = Dashboard(directory / "tasks.sqlite3", directory / "gmail.json")
        with DashboardServer(dashboard) as server:
            worker = Thread(target=server.serve_forever)
            worker.start()
            try:
                evaluate(server, args.directory)
            finally:
                server.shutdown()
                worker.join()


if __name__ == "__main__":
    main()
