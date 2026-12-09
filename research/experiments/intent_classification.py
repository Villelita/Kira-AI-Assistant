"""Train and evaluate the fixed Spanish intent-classification experiment."""

import hashlib
import json
import statistics
from collections import Counter
from collections.abc import Sequence
from importlib import metadata
from pathlib import Path
from time import perf_counter

from sklearn.dummy import DummyClassifier
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from threadpoolctl import threadpool_limits

from research.intent_data import (
    DATASET_PATH, KNOWN_INTENTS, SPLITS, UNKNOWN_INTENT, Example, load_dataset, normalize_text,
)
from research.models.intent import SEED, Prediction, choose_threshold, fit_classifier, predict


def profile(examples: Sequence[Example]) -> dict:
    distribution = {}
    for split in SPLITS:
        group = [example for example in examples if example.split == split]
        lengths = [len(normalize_text(example.text).split()) for example in group]
        distribution[split] = {
            "count": len(group),
            "families": len({example.family for example in group}),
            "labels": dict(Counter(example.intent for example in group)),
            "words_per_phrase": [min(lengths), statistics.median(lengths), max(lengths)],
        }
    return distribution


def closed_set_metrics(actual: list[str], predicted: list[str]) -> dict:
    details = classification_report(actual, predicted, labels=KNOWN_INTENTS, output_dict=True, zero_division=0)
    return {
        "macro_f1": float(f1_score(actual, predicted, labels=KNOWN_INTENTS, average="macro", zero_division=0)),
        "per_class": {intent: details[intent] for intent in KNOWN_INTENTS},
        "confusion_matrix": confusion_matrix(actual, predicted, labels=KNOWN_INTENTS).tolist(),
    }


def selective_metrics(examples: Sequence[Example], predictions: Sequence[Prediction], threshold: float) -> dict:
    known = unknown = known_accepted = known_correct = unknown_accepted = 0
    for example, prediction in zip(examples, predictions, strict=True):
        accepted = prediction.confidence >= threshold
        if example.intent == UNKNOWN_INTENT:
            unknown += 1
            unknown_accepted += accepted
        else:
            known += 1
            known_accepted += accepted
            known_correct += accepted and example.intent == prediction.intent
    return {
        "known_coverage": {"accepted": known_accepted, "total": known, "rate": known_accepted / known},
        "known_correct_and_accepted": {"correct": known_correct, "total": known, "rate": known_correct / known},
        "known_accuracy_when_accepted": known_correct / known_accepted if known_accepted else None,
        "unknown_false_acceptance": {"accepted": unknown_accepted, "total": unknown, "rate": unknown_accepted / unknown},
    }


def describe_errors(examples: Sequence[Example], predictions: Sequence[Prediction], threshold: float) -> list[dict]:
    cases = []
    for example, prediction in zip(examples, predictions, strict=True):
        decision = prediction.intent if prediction.confidence >= threshold else UNKNOWN_INTENT
        wrong_known_prediction = example.intent != UNKNOWN_INTENT and prediction.intent != example.intent
        if decision != example.intent or wrong_known_prediction:
            cases.append({
                "text": example.text, "family": example.family, "expected": example.intent,
                "top_intent": prediction.intent, "top_score": round(prediction.confidence, 5),
                "decision": decision,
            })
    return cases


def evaluate(path: Path = DATASET_PATH) -> dict:
    examples = load_dataset(path)
    train, validation, test = ([example for example in examples if example.split == split] for split in SPLITS)
    for name, partition in (("validation", validation), ("test", test)):
        if set(example.intent for example in partition) != {*KNOWN_INTENTS, UNKNOWN_INTENT}:
            raise ValueError(f"The {name} split must cover the four known intents and unknown requests.")

    known_test = [example for example in test if example.intent != UNKNOWN_INTENT]
    actual = [example.intent for example in known_test]

    with threadpool_limits(limits=1):
        baseline = DummyClassifier(strategy="most_frequent").fit([[0]] * len(train), [example.intent for example in train])
        baseline_predictions = baseline.predict([[0]] * len(known_test)).tolist()

        started = perf_counter()
        model = fit_classifier(train)
        fit_seconds = perf_counter() - started

        validation_predictions = predict(model, validation)
        threshold = choose_threshold(validation, validation_predictions)

        started = perf_counter()
        test_predictions = predict(model, test)
        test_batch_ms = (perf_counter() - started) * 1000

    known_predictions = [prediction.intent for example, prediction in zip(test, test_predictions, strict=True)
                         if example.intent != UNKNOWN_INTENT]
    vectorizer = model.named_steps["tfidf"]
    vocabulary = vectorizer.vocabulary_
    analyzer = vectorizer.build_analyzer()
    with path.open("rb") as file:
        dataset_hash = hashlib.file_digest(file, "sha256").hexdigest()

    return {
        "dataset": {"file": path.name, "sha256": dataset_hash, "total": len(examples), "profile": profile(examples)},
        "versions": {package: metadata.version(package) for package in ("scikit-learn", "numpy", "scipy", "threadpoolctl")},
        "seed": SEED,
        "labels": KNOWN_INTENTS,
        "features": {
            "vocabulary_size": len(vocabulary),
            "known_test_without_features": sum(not any(term in vocabulary for term in analyzer(example.text))
                                                for example in known_test),
        },
        "baseline_test_known": closed_set_metrics(actual, baseline_predictions),
        "logistic_test_known": closed_set_metrics(actual, known_predictions),
        "abstention": {
            "threshold": threshold,
            "validation": selective_metrics(validation, validation_predictions, threshold),
            "test": selective_metrics(test, test_predictions, threshold),
        },
        "test_errors": describe_errors(test, test_predictions, threshold),
        "cpu": {"thread_limit": 1, "fit_seconds": round(fit_seconds, 6), "test_batch_ms": round(test_batch_ms, 4)},
    }


def main() -> None:
    print(json.dumps(evaluate(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
