"""Select brief, traceable excerpts from a decoded email body."""

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from itertools import combinations

from .knowledge import STOP_WORDS, WORD
from .mail_classification import active_mail_lines, has_action_signal


MAX_EXCERPTS = 3
MAX_SUMMARY_CHARS = 650
_CHANGE_HEADING = r"(?:correcci[oó]n|rectificaci[oó]n|actualizaci[oó]n|fe de erratas)\s*:"
_NEW_BLOCK = re.compile(rf"^\s*(?:[-*•]\s+|\d+[.)]\s+|{_CHANGE_HEADING})", re.IGNORECASE)
_CHANGE = re.compile(
    rf"^\s*{_CHANGE_HEADING}"
    r"|\b(?:se cancel[óoa]|queda cancelad[oa]s?|se pospone|se reprogram[óa]|se aplaza"
    r"|ya no (?:habr[aá]|ser[aá]|se realizar[aá]))\b",
    re.IGNORECASE | re.MULTILINE,
)
_DECISION = re.compile(
    r"\b(?:acordamos|se acord[óo]|aprobamos|se aprob[óo]|se autoriz[óo]|queda confirmad[oa]"
    r"|ha sido aprobad[oa])\b",
    re.IGNORECASE,
)
_DATE = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})?)?"
    r"|\d{1,2}:\d{2}|hoy|mañana|lunes|martes|miércoles|jueves"
    r"|viernes|sábado|domingo)\b",
    re.IGNORECASE,
)
_COURTESY = re.compile(
    r"\s*(?:hola(?:[ ,]+(?:equipo|a todos))?|buen d[ií]a|buenos d[ií]as|buenas tardes"
    r"|gracias(?: de antemano)?|saludos(?: cordiales)?|atentamente)\s*[,!.¡]*\s*",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Excerpt:
    first_line: int
    last_line: int
    text: str


@dataclass(frozen=True)
class MailSummary:
    excerpts: tuple[Excerpt, ...]
    review_lines: tuple[int, ...]


def _make_excerpt(block: list[tuple[int, str]]) -> Excerpt:
    return Excerpt(block[0][0], block[-1][0], "\n".join(text for _, text in block))


def _body_excerpts(body_lines: tuple[str, ...]) -> Iterator[Excerpt]:
    block: list[tuple[int, str]] = []
    for number, line in active_mail_lines(body_lines):
        if _COURTESY.fullmatch(line):
            continue
        if block and (number != block[-1][0] + 1 or _NEW_BLOCK.match(line)):
            yield _make_excerpt(block)
            block = []
        block.append((number, line))
    if block:
        yield _make_excerpt(block)


def _terms(text: str) -> set[str]:
    return {word for word in WORD.findall(_DATE.sub(" ", text).casefold())
            if len(word) >= 4 and word.isalpha() and word not in STOP_WORDS}


@dataclass(frozen=True)
class _Candidate:
    excerpt: Excerpt
    terms: set[str]
    dates: frozenset[str]
    change: bool
    decision: bool
    request: bool

    def rank(self, subject_terms: set[str]) -> tuple[bool, int]:
        score = min(3, len(subject_terms & self.terms))
        score += 3 * self.request + 2 * self.decision + 2 * bool(self.dates)
        return self.change, score


def _candidate(excerpt: Excerpt) -> _Candidate:
    return _Candidate(
        excerpt, _terms(excerpt.text), frozenset(date.casefold() for date in _DATE.findall(excerpt.text)),
        bool(_CHANGE.search(excerpt.text)), bool(_DECISION.search(excerpt.text)),
        has_action_signal(excerpt.text),
    )


def _select(candidates: Sequence[_Candidate]) -> list[_Candidate]:
    selected = []
    seen = set()
    remaining = MAX_SUMMARY_CHARS
    for candidate in candidates:
        text = candidate.excerpt.text
        key = " ".join(text.casefold().split())
        if key in seen or len(text) > remaining:
            continue
        seen.add(key)
        selected.append(candidate)
        remaining -= len(text)
        if len(selected) == MAX_EXCERPTS:
            break
    return selected


def _review_lines(candidates: Sequence[_Candidate]) -> tuple[int, ...]:
    lines = set()
    ordered = sorted(candidates, key=lambda item: item.excerpt.first_line)
    for earlier, later in combinations(ordered, 2):
        shared_topic = bool(earlier.terms & later.terms)
        different_dates = bool(earlier.dates - later.dates and later.dates - earlier.dates)
        prior_detail = bool(earlier.dates or earlier.decision or earlier.request or earlier.change)
        revised = later.change and prior_detail and (shared_topic or different_dates)
        if revised or (different_dates and shared_topic):
            lines.update((earlier.excerpt.first_line, later.excerpt.first_line))
    return tuple(sorted(lines))


def summarize_mail(subject: str, body_lines: tuple[str, ...], *, ranked: bool = True) -> MailSummary:
    candidates = [_candidate(excerpt) for excerpt in _body_excerpts(body_lines)
                  if len(excerpt.text) <= MAX_SUMMARY_CHARS]
    if ranked:
        subject_terms = _terms(subject)
        # Python's stable sort keeps the original order when ranks match.
        candidates.sort(key=lambda item: item.rank(subject_terms), reverse=True)
    selected = _select(candidates)
    if ranked:
        selected.sort(key=lambda item: (not item.change, item.excerpt.first_line))
    return MailSummary(tuple(item.excerpt for item in selected), _review_lines(selected) if ranked else ())
