"""Train and compare logistic regression and a small neural network on XOR."""

import argparse
import math
from dataclasses import dataclass
from time import perf_counter

import numpy as np

from research.models.xor import FloatArray, LogisticRegression, XorNetwork, binary_cross_entropy


DEFAULT_SEEDS = (0, 1, 2)
DEFAULT_STEPS = 4_000
DEFAULT_LEARNING_RATE = 0.5


@dataclass(frozen=True)
class TrainingResult:
    initial_loss: float
    final_loss: float
    predictions: tuple[int, ...]
    correct: int
    training_seconds: float


def xor_examples() -> tuple[FloatArray, FloatArray]:
    features = np.array(((0, 0), (0, 1), (1, 0), (1, 1)), dtype=np.float64)
    labels = np.logical_xor(features[:, 0], features[:, 1]).astype(np.float64)
    return features, labels.reshape(-1, 1)


def train(
    model: LogisticRegression | XorNetwork,
    features: FloatArray,
    labels: FloatArray,
    *,
    steps: int,
    learning_rate: float,
) -> TrainingResult:
    initial_loss = binary_cross_entropy(model.logits(features), labels)
    start = perf_counter()
    for _ in range(steps):
        gradients = model.gradients(features, labels)
        for name, gradient in gradients.items():
            model.parameters[name] -= learning_rate * gradient
    training_seconds = perf_counter() - start

    logits = model.logits(features)
    predictions = logits >= 0.0
    return TrainingResult(
        initial_loss=initial_loss,
        final_loss=binary_cross_entropy(logits, labels),
        predictions=tuple(int(value) for value in predictions.ravel()),
        correct=int(np.count_nonzero(predictions == labels)),
        training_seconds=training_seconds,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, nargs="+", default=DEFAULT_SEEDS)
    parser.add_argument("--steps", type=int, default=DEFAULT_STEPS)
    parser.add_argument("--learning-rate", type=float, default=DEFAULT_LEARNING_RATE)
    args = parser.parse_args()
    if any(seed < 0 for seed in args.seeds):
        parser.error("seeds must be nonnegative integers")
    if args.steps <= 0:
        parser.error("steps must be positive")
    if not math.isfinite(args.learning_rate) or args.learning_rate <= 0:
        parser.error("learning rate must be positive and finite")

    features, labels = xor_examples()
    print(f"XOR on CPU | {args.steps:,} steps | learning rate {args.learning_rate:g}")
    print("Examples (0,0), (0,1), (1,0), (1,1) | labels 0110")
    print(
        f"{'Seed':>4}  {'Model':<12}  {'Initial BCE':>11}  {'Final BCE':>10}  "
        f"{'Correct':>7}  {'Predictions':>11}  {'Train (s)':>9}"
    )
    for seed in args.seeds:
        for name, model_type in (("logistic", LogisticRegression), ("MLP", XorNetwork)):
            result = train(
                model_type(np.random.default_rng(seed)),
                features,
                labels,
                steps=args.steps,
                learning_rate=args.learning_rate,
            )
            predictions = "".join(str(value) for value in result.predictions)
            correct = f"{result.correct}/{labels.size}"
            print(
                f"{seed:4d}  {name:<12}  {result.initial_loss:11.6f}  "
                f"{result.final_loss:10.6f}  {correct:>7}  {predictions:>11}  "
                f"{result.training_seconds:9.4f}"
            )


if __name__ == "__main__":
    main()
