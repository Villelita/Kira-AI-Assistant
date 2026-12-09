"""Sparse Spanish intent model and validation-only abstention scoring."""

from collections.abc import Sequence
from dataclasses import dataclass

from sklearn.pipeline import Pipeline

from research.intent_data import KNOWN_INTENTS, UNKNOWN_INTENT, Example, normalize_text
from research.models.text_classifier import SEED, build_text_classifier


@dataclass(frozen=True)
class Prediction:
    intent: str
    confidence: float


def fit_classifier(examples: Sequence[Example]) -> Pipeline:
    labels = [example.intent for example in examples]
    if any(example.split != "train" for example in examples) or set(labels) != set(KNOWN_INTENTS):
        raise ValueError("Fit the classifier on training examples covering the four known intents.")
    return build_text_classifier(normalize_text).fit([example.text for example in examples], labels)


def predict(pipeline: Pipeline, examples: Sequence[Example]) -> list[Prediction]:
    features = [example.text for example in examples]
    probabilities = pipeline.predict_proba(features)
    return [
        Prediction(str(pipeline.classes_[winner]), float(row[winner]))
        for row, winner in zip(probabilities, probabilities.argmax(axis=1), strict=True)
    ]


def choose_threshold(examples: Sequence[Example], predictions: Sequence[Prediction]) -> float:
    if any(example.split != "validation" for example in examples):
        raise ValueError("Tune abstention on the validation split only.")
    paired = list(zip(examples, predictions, strict=True))
    known_count = sum(example.intent != UNKNOWN_INTENT for example in examples)
    unknown_count = len(examples) - known_count
    if not known_count or not unknown_count:
        raise ValueError("Validation requires both known and unknown requests.")

    scores = sorted({prediction.confidence for prediction in predictions})
    candidates = [0.0, 1.0, *((left + right) / 2 for left, right in zip(scores, scores[1:]))]

    def objective(threshold: float) -> tuple[int, int, float]:
        correct_known = sum(
            example.intent != UNKNOWN_INTENT and example.intent == prediction.intent and prediction.confidence >= threshold
            for example, prediction in paired
        )
        rejected_unknown = sum(
            example.intent == UNKNOWN_INTENT and prediction.confidence < threshold for example, prediction in paired
        )
        # Compare the balanced rates using exact integer arithmetic before breaking ties.
        return correct_known * unknown_count + rejected_unknown * known_count, correct_known, threshold

    return max(candidates, key=objective)
