"""Versioned Spanish intent examples and split validation."""

import csv
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path


DATASET_PATH = Path(__file__).resolve().parent / "data" / "intent_es_v1.csv"
KNOWN_INTENTS = ("general_chat", "document_question", "save_memory", "create_reminder")
UNKNOWN_INTENT = "unknown"
SPLITS = ("train", "validation", "test")
FIELDS = ("text", "intent", "family", "split")
WORD = re.compile(r"[^\W_]+")


@dataclass(frozen=True)
class Example:
    text: str
    intent: str
    family: str
    split: str


def normalize_text(text: str) -> str:
    """Fold case and accents while preserving Spanish ñ and word boundaries."""
    decomposed = unicodedata.normalize("NFD", text.casefold())
    folded = "".join(char for char in decomposed if not unicodedata.combining(char) or char == "\u0303")
    return " ".join(WORD.findall(unicodedata.normalize("NFC", folded)))


def load_dataset(path: Path = DATASET_PATH) -> list[Example]:
    examples = []
    normalized_texts: set[str] = set()
    families: dict[str, tuple[str, str]] = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream, strict=True)
        if rows.fieldnames != list(FIELDS):
            raise ValueError(f"Dataset columns must be {', '.join(FIELDS)}.")
        for row in rows:
            if None in row or any(not value for value in row.values()):
                raise ValueError(f"Incomplete dataset row at line {rows.line_num}.")
            example = Example(*(row[field].strip() for field in FIELDS))
            if (example.intent not in (*KNOWN_INTENTS, UNKNOWN_INTENT) or example.split not in SPLITS
                    or not example.family or (example.intent == UNKNOWN_INTENT and example.split == "train")):
                raise ValueError(f"Invalid label, family, or split at line {rows.line_num}.")

            normalized = normalize_text(example.text)
            if not normalized or normalized in normalized_texts:
                raise ValueError(f"Empty or duplicate normalized text at line {rows.line_num}.")
            normalized_texts.add(normalized)
            partition = (example.intent, example.split)
            if families.setdefault(example.family, partition) != partition:
                raise ValueError(f"Family {example.family} crosses intent labels or splits.")
            examples.append(example)
    if not examples:
        raise ValueError("The dataset contains no examples.")
    return examples
