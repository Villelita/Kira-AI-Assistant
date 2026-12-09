"""Suggest a triage label for the current text of a local email."""

import re
from dataclasses import dataclass
from typing import Literal


MailLabel = Literal["action_required", "informational", "review"]

_QUOTED_SECTION = re.compile(
    r"^\s*(?:-{2,}\s*(?:original message|mensaje original|forwarded message|mensaje reenviado)\s*-{2,}"
    r"|(?:inicio del mensaje reenviado|begin forwarded message):\s*$"
    r"|on .+ wrote:\s*$|el .+ escribi[oó]:\s*$)",
    re.IGNORECASE,
)
_ACTION = re.compile(
    r"^\s*(?:acci[oó]n requerida|respuesta requerida)\b"
    r"|\b(?:por favor|favor de)[,:\s]+\s*(?:env[ií]ar?|confirmar?|revisar?|responder?|firmar?|"
    r"completar?|aprobar?|compart(?:e|ir)|adjuntar?|actualizar?)\b"
    r"|\b(?<!no )(?:podr[ií]as|puedes|puede|podr[ií]a)\s+(?:enviarme|enviarnos|enviar|confirmar|revisar|"
    r"responder|firmar|completar|aprobar|compartir|adjuntar|actualizar)\b"
    r"|\b(?:te pido|necesito|necesitamos)\s+que\s+(?:env[ií]es|confirmes|revises|respondas|"
    r"firmes|completes|apruebes|compartas|adjuntes|actualices)\b",
    re.IGNORECASE,
)
_INFORMATION = re.compile(
    r"\b(?:s[oó]lo para (?:tu conocimiento|(?:tu )?informaci[oó]n)|sin acci[oó]n requerida"
    r"|no (?:se )?requiere (?:acci[oó]n|respuesta)|no hace falta (?:responder|hacer nada)"
    r"|no necesitas (?:responder|hacer nada))\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class MailClassification:
    label: MailLabel
    reason: str
    evidence: tuple[tuple[int | None, str], ...] = ()


def active_mail_lines(body_lines: tuple[str, ...]) -> tuple[tuple[int, str], ...]:
    """Keep current lines and their decoded line numbers for evidence."""
    active = []
    for number, line in enumerate(body_lines, 1):
        if _QUOTED_SECTION.match(line) or line == "-- ":
            break
        if line.strip() and not line.lstrip().startswith(">"):
            active.append((number, line))
    return tuple(active)


def has_action_signal(text: str) -> bool:
    return _ACTION.search(text) is not None


def classify_mail(subject: str, body_lines: tuple[str, ...]) -> MailClassification:
    active = active_mail_lines(body_lines)
    if not active:
        return MailClassification("review", "No current plain-text body to classify.")

    fields = ((None, subject), *active)
    action = next((item for item in fields if has_action_signal(item[1])), None)
    information = next((item for item in fields if _INFORMATION.search(item[1])), None)
    if action is not None and information is not None:
        evidence = (action,) if action == information else (action, information)
        return MailClassification("review", "The message has conflicting action and information signals.", evidence)
    if action is not None:
        return MailClassification("action_required", "The message includes an explicit request.", (action,))
    if information is not None:
        return MailClassification("informational", "The message explicitly signals information only.", (information,))
    return MailClassification("review", "The current text has no clear action or information signal.")
