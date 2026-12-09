"""Evaluate local speech transcription against four public FLEURS clips."""

import argparse
import csv
import json
import re
import unicodedata
import wave
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter

from src.assistant.dashboard import Dashboard, DashboardServer


CLIPS = {
    "es_419": ("10931675615482490825", "4963359825952343829", "5047945814639237534"),
    "en_us": ("3529855487992513201",),
}


def words(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFC", text).casefold().replace("’", "'")
    return re.findall(r"[^\W_]+(?:'[^\W_]+)*", normalized)


def word_edits(reference: list[str], transcript: list[str]) -> int:
    previous = list(range(len(transcript) + 1))
    for index, expected in enumerate(reference, 1):
        current = [index]
        for column, actual in enumerate(transcript, 1):
            current.append(min(current[-1] + 1, previous[column] + 1, previous[column - 1] + (expected != actual)))
        previous = current
    return previous[-1]


def evaluate(server: DashboardServer, directory: Path) -> None:
    for locale, ids in CLIPS.items():
        with (directory / f"{locale}.tsv").open(encoding="utf-8", newline="") as reference_file:
            references = {row[1]: row[2] for row in csv.reader(reference_file, delimiter="\t")}
        prefix = "fleurs_es_419_test" if locale == "es_419" else "fleurs_en_test"
        errors = total_words = 0
        for clip in ids:
            name = f"{clip}.wav"
            audio = directory / f"{prefix}_{name}"
            reference = words(references[name])
            with wave.open(str(audio), "rb") as recording:
                duration = recording.getnframes() / recording.getframerate()
            content = audio.read_bytes()
            connection = HTTPConnection(*server.server_address, timeout=50)
            try:
                started = perf_counter()
                connection.request("POST", "/api/voice/transcribe", content, {
                    "Content-Type": "audio/wav", "X-Assistant-Speech-Language": locale[:2],
                    "X-Assistant-Session": server.session_key,
                })
                response = connection.getresponse()
                result = json.loads(response.read())
                seconds = perf_counter() - started
                if response.status != 200:
                    raise RuntimeError(f"{audio.name}: HTTP {response.status} ({result.get('error')})")
            finally:
                connection.close()
            edits = word_edits(reference, words(result["text"]))
            print(f"{locale} {clip} | audio {duration:.2f}s | API {seconds:.2f}s | {edits}/{len(reference)} word edits")
            errors += edits
            total_words += len(reference)
        print(f"{locale} WER: {errors}/{total_words} = {errors / total_words:.1%}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="directory containing the four WAV files and two FLEURS TSV files")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="assistant-voice-eval-") as temp:
        root = Path(temp)
        with DashboardServer(Dashboard(root / "tasks.sqlite3", root / "gmail.json")) as server:
            worker = Thread(target=server.serve_forever)
            worker.start()
            try:
                evaluate(server, args.directory)
            finally:
                server.shutdown()
                worker.join()


if __name__ == "__main__":
    main()
