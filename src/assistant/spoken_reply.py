"""Synthesize ordered phrases while a local text reply is still running."""

import re
from base64 import b64encode
from collections.abc import Callable
from threading import Condition, Event, Thread

from .chat import GenerationCancelled
from .speech import LocalSpeech, SpeechError


_SENTENCE_END = re.compile(r"[.!?…]+[\"'’”»)\]]*(?=\s)")
_LAST_WORD = re.compile(r"\w+$")
_ABBREVIATIONS = frozenset({"sr", "sra", "srta", "dr", "dra", "mr", "mrs", "ms", "st", "prof", "etc", "vs", "ej"})
_CHUNK_CHARS = 360


def _word_boundary(text: str) -> int:
    """Prefer a word boundary within the synthesis chunk limit."""
    return text.rfind(" ", 0, _CHUNK_CHARS + 1) + 1 or _CHUNK_CHARS


def _phrase_end(text: str) -> int:
    for match in _SENTENCE_END.finditer(text, 0, _CHUNK_CHARS + 1):
        if match.group().startswith("."):
            word = _LAST_WORD.search(text, 0, match.start())
            if word:
                token = word.group()
                current_line = text[:word.start()].rsplit("\n", 1)[-1].strip()
                if (len(token) == 1 and token.isalpha() or token.casefold() in _ABBREVIATIONS
                        or token.isdigit() and not current_line):
                    continue
        if text[:match.start()].strip():
            return match.end()
    return _word_boundary(text) if len(text) > _CHUNK_CHARS else 0


class SpokenReply:
    """Own one synthesis worker and a single coalesced backlog for a chat turn."""

    def __init__(self, engine: LocalSpeech, language: str, cancel: Event, emit: Callable[[dict], None]) -> None:
        self.engine = engine
        self.language = language
        self.cancel = cancel
        self.emit = emit
        self._condition = Condition()
        self._unsegmented = ""
        self._consumed = 0
        self._queued = ""
        self._closed = False
        self._failed = False
        self._thread = Thread(target=self._work)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, exc_type, _exc, _traceback) -> None:
        if exc_type is not None:
            self.cancel.set()
        with self._condition:
            self._closed = True
            self._condition.notify()
        self._thread.join()

    def add(self, fragment: str) -> None:
        self._unsegmented += fragment
        while end := _phrase_end(self._unsegmented):
            phrase, self._unsegmented = self._unsegmented[:end], self._unsegmented[end:]
            self._consumed += end
            self._enqueue(phrase)

    def finish(self, final_text: str) -> None:
        self._enqueue(final_text[self._consumed:])

    def _enqueue(self, phrase: str) -> None:
        phrase = phrase.strip()
        if not phrase:
            return
        with self._condition:
            if not self._failed:
                self._queued = f"{self._queued} {phrase}".strip()
                self._condition.notify()

    def _next(self) -> str:
        with self._condition:
            while not (self.cancel.is_set() or self._queued or self._closed):
                self._condition.wait(0.05)
            if self.cancel.is_set() or not self._queued:
                return ""
            end = len(self._queued)
            if end > _CHUNK_CHARS:
                end = _phrase_end(self._queued) or _word_boundary(self._queued)
            text, self._queued = self._queued[:end].strip(), self._queued[end:].lstrip()
            return text

    def _work(self) -> None:
        try:
            while text := self._next():
                audio = self.engine.synthesize(text, self.language, cancel=self.cancel)
                if not self.cancel.is_set():
                    self.emit({"type": "audio", "wav": b64encode(audio).decode("ascii")})
        except GenerationCancelled:
            pass
        except SpeechError as error:
            with self._condition:
                self._failed = True
                self._queued = ""
            try:
                if not self.cancel.is_set():
                    self.emit({"type": "speech_error", "error": str(error)})
            except OSError:
                self.cancel.set()
        except OSError:
            self.cancel.set()
