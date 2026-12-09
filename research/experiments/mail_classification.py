"""Compare mail triage rules with an experimental TF-IDF classifier."""

import csv
import hashlib
import json
import statistics
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path
from time import perf_counter
from typing import cast

from sklearn.metrics import classification_report, confusion_matrix
from threadpoolctl import threadpool_limits

from research.intent_data import SPLITS, normalize_text
from research.models.text_classifier import SEED, build_text_classifier
from src.assistant.mail_classification import MailLabel, active_mail_lines, classify_mail


DATASET_PATH = Path(__file__).resolve().parents[1] / "data" / "mail_es_v1.csv"
KNOWN_LABELS = ("action_required", "informational")
LABEL_ORDER = (*KNOWN_LABELS, "review")
FIELDS = ("subject", "body", "label", "family", "split")


@dataclass(frozen=True)
class Example:
    subject: str
    body: str
    label: MailLabel
    family: str
    split: str

    @property
    def lines(self) -> tuple[str, ...]:
        return tuple(self.body.splitlines())

    @property
    def features(self) -> str:
        body = " ".join(line for _, line in active_mail_lines(self.lines))
        return f"{self.subject} {body}"


def load_dataset(path: Path = DATASET_PATH) -> list[Example]:
    examples = []
    seen = set()
    families: dict[str, tuple[str, str]] = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream, strict=True)
        if rows.fieldnames != list(FIELDS):
            raise ValueError(f"Expected dataset columns {', '.join(FIELDS)}.")
        for row in rows:
            if None in row or any(value is None or not value.strip() for value in row.values()):
                raise ValueError(f"Incomplete dataset row at line {rows.line_num}.")
            subject, body, label, family, split = (row[field].strip() for field in FIELDS)
            if label not in LABEL_ORDER or split not in SPLITS or (label == "review" and split == "train"):
                raise ValueError(f"Invalid label or split at line {rows.line_num}.")
            example = Example(subject, body, cast(MailLabel, label), family, split)
            key = normalize_text(example.features)
            if not key or key in seen:
                raise ValueError(f"Empty or duplicate normalized email at line {rows.line_num}.")
            seen.add(key)
            partition = (label, split)
            if families.setdefault(family, partition) != partition:
                raise ValueError(f"Family {family} crosses labels or splits.")
            examples.append(example)
    if not examples:
        raise ValueError("The dataset contains no examples.")
    return examples


@dataclass(frozen=True)
class Thresholds:
    informational: float
    action: float

    def classify(self, score: float) -> MailLabel:
        if score >= self.action:
            return "action_required"
        if score <= self.informational:
            return "informational"
        return "review"


def choose_thresholds(examples: Sequence[Example], action_scores: Sequence[float]) -> Thresholds:
    if {example.label for example in examples} != set(LABEL_ORDER) or any(
        example.split != "validation" for example in examples
    ):
        raise ValueError("Tune thresholds on validation examples covering all three labels.")
    pairs = list(zip(examples, action_scores, strict=True))
    scores = {0.0, 0.5, 1.0, *action_scores}
    choices = [
        Thresholds(lower, upper) for lower in sorted(scores) for upper in sorted(scores)
        if lower <= 0.5 <= upper and lower < upper
    ]

    def objective(thresholds: Thresholds) -> tuple[int, int, int, float, float]:
        missed = ambiguous = other = action_correct = 0
        for example, score in pairs:
            actual = example.label
            predicted = thresholds.classify(score)
            if actual == "action_required" and predicted == "informational":
                missed += 1
            elif actual == "review" and predicted != "review":
                ambiguous += 1
            elif actual != predicted:
                other += 1
            action_correct += actual == predicted == "action_required"
        return (5 * missed + 2 * ambiguous + other, missed, -action_correct,
                thresholds.informational - thresholds.action, thresholds.informational)

    return min(choices, key=objective)


def summarize(examples: Sequence[Example], predictions: Sequence[MailLabel]) -> dict:
    labels = [example.label for example in examples]
    paired = list(zip(examples, predictions, strict=True))
    report = classification_report(labels, predictions, labels=LABEL_ORDER, output_dict=True, zero_division=0)
    actions = Counter(predicted for example, predicted in paired if example.label == "action_required")
    return {
        "action_messages": {
            "total": sum(actions.values()),
            "detected": actions["action_required"],
            "sent_to_review": actions["review"],
            "misclassified_informational": actions["informational"],
        },
        "per_class": {label: report[label] for label in LABEL_ORDER},
        "macro_f1": report["macro avg"]["f1-score"],
        "confusion_matrix": confusion_matrix(labels, predictions, labels=LABEL_ORDER).tolist(),
        "mismatches": [
            {"family": example.family, "subject": example.subject, "actual": example.label, "predicted": predicted}
            for example, predicted in paired if predicted != example.label
        ],
    }


def evaluate(path: Path = DATASET_PATH) -> dict:
    examples = load_dataset(path)
    splits = {name: [example for example in examples if example.split == name] for name in SPLITS}
    train, validation, test = (splits[name] for name in SPLITS)
    if {example.label for example in train} != set(KNOWN_LABELS) or {
        example.label for example in test
    } != set(LABEL_ORDER):
        raise ValueError("Training and test splits must cover their expected labels.")

    started = perf_counter()
    rule_predictions = [classify_mail(example.subject, example.lines).label for example in test]
    rules_seconds = perf_counter() - started

    model = build_text_classifier(normalize_text)
    with threadpool_limits(limits=1):
        started = perf_counter()
        model.fit([example.features for example in train], [example.label for example in train])
        fit_seconds = perf_counter() - started
        action_index = list(model.classes_).index("action_required")
        validation_scores = model.predict_proba([example.features for example in validation])[:, action_index].tolist()
        thresholds = choose_thresholds(validation, validation_scores)
        started = perf_counter()
        test_scores = model.predict_proba([example.features for example in test])[:, action_index]
        model_predictions = [thresholds.classify(float(score)) for score in test_scores]
        model_seconds = perf_counter() - started

    return {
        "dataset_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "label_order": LABEL_ORDER,
        "environment": {package: metadata.version(package) for package in ("scikit-learn", "numpy", "scipy")},
        "seed": SEED,
        "dataset": {
            name: {
                "labels": dict(Counter(example.label for example in partition)),
                "families": len({example.family for example in partition}),
                "median_words": statistics.median(len(normalize_text(example.features).split())
                                                  for example in partition),
            } for name, partition in splits.items()
        },
        "thresholds": {"informational_max": thresholds.informational, "action_min": thresholds.action},
        "vocabulary_size": len(model.named_steps["tfidf"].vocabulary_),
        "timing": {"fit_ms": fit_seconds * 1000, "rules_test_batch_ms": rules_seconds * 1000,
                   "model_test_batch_ms": model_seconds * 1000},
        "rules": summarize(test, rule_predictions),
        "tfidf_logistic": summarize(test, model_predictions),
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), ensure_ascii=False, indent=2))
