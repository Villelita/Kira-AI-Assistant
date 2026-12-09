"""Versioned synthetic Spanish text for next-character prediction."""

from dataclasses import dataclass
from unicodedata import normalize

import numpy as np

from research.models.tiny_transformer import TokenArray


PAD, BOS, EOS, UNK = range(4)
CORPUS_VERSION = "assistant-es-v1"
SPLIT_SEED = 1729

_ACTIONS = ("revisar", "preparar", "enviar", "ordenar", "guardar", "actualizar", "leer", "resumir", "imprimir",
            "compartir", "corregir", "archivar")
_ITEMS = ("el informe", "la agenda", "el borrador", "la presentación", "el presupuesto", "la minuta", "el calendario",
          "la lista", "el correo", "la propuesta", "el inventario", "la factura", "el plan", "la nota", "el contrato",
          "la carpeta")
_DAYS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
_TIMES = ("8:00", "9:30", "11:15", "14:00", "16:45", "18:30")
_TEMPLATES = (
    "recuérdame {action} {item} el {day}.",
    "el {day} a las {time} debo {action} {item}.",
    "anota que necesito {action} {item}.",
    "después de la reunión quiero {action} {item}.",
    "antes de las {time}, necesito {action} {item}.",
    "kira, ayúdame a {action} {item} el {day}.",
    "mis pendientes del {day} incluyen {action} {item}.",
)


@dataclass(frozen=True)
class Record:
    group: tuple[str, str]
    text: str


def corpus() -> dict[str, tuple[Record, ...]]:
    """Keep every record for one action and item pair in the same split."""
    groups = [(action, item) for action in _ACTIONS for item in _ITEMS]
    order = np.random.default_rng(SPLIT_SEED).permutation(len(groups))
    train_end = int(0.8 * len(groups))
    validation_end = int(0.9 * len(groups))
    partitions = {"train": order[:train_end], "validation": order[train_end:validation_end], "test": order[validation_end:]}

    splits = {}
    for partition, indices in partitions.items():
        records = []
        for index in indices:
            action, item = groups[index]
            for variant, template in enumerate(_TEMPLATES):
                sentence = template.format(action=action, item=item, day=_DAYS[(index + 2 * variant) % len(_DAYS)],
                                           time=_TIMES[(index + variant) % len(_TIMES)])
                records.append(Record((action, item), sentence))
        splits[partition] = tuple(records)
    return splits


class CharacterTokenizer:
    def __init__(self, training_text: tuple[str, ...]) -> None:
        self.characters = tuple(sorted({character for text in training_text for character in normalize("NFC", text)}))
        if not self.characters:
            raise ValueError("The tokenizer requires at least one training character.")
        self._token_ids = {character: index for index, character in enumerate(self.characters, start=4)}

    @property
    def vocabulary_size(self) -> int:
        return len(self.characters) + 4

    def encode(self, text: str, *, end: bool = True) -> list[int]:
        tokens = [BOS, *(self._token_ids.get(character, UNK) for character in normalize("NFC", text))]
        if end:
            tokens.append(EOS)
        return tokens

    def decode(self, tokens: list[int]) -> str:
        result = []
        for token in tokens:
            if token == EOS:
                break
            if token == UNK:
                result.append("\ufffd")
            elif 4 <= token < self.vocabulary_size:
                result.append(self.characters[token - 4])
            elif token not in (PAD, BOS):
                raise ValueError("Unknown token ID.")
        return "".join(result)


def windows(records: tuple[Record, ...], tokenizer: CharacterTokenizer, context: int) -> tuple[TokenArray, TokenArray]:
    """Return aligned input and target windows, with each target scored once."""
    if context < 1:
        raise ValueError("The context window must be positive.")
    inputs = []
    targets = []
    for record in records:
        tokens = tokenizer.encode(record.text)
        for offset in range(0, len(tokens) - 1, context):
            visible = tokens[offset:offset + context + 1]
            padding = [PAD] * (context + 1 - len(visible))
            inputs.append(visible[:-1] + padding)
            targets.append(visible[1:] + padding)
    return np.asarray(inputs, dtype=np.int64).reshape(-1, context), np.asarray(targets, dtype=np.int64).reshape(-1, context)
