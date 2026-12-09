"""Binary classifiers with explicit gradients for the XOR experiment."""

import numpy as np
from numpy.typing import NDArray


FloatArray = NDArray[np.float64]
Parameters = dict[str, FloatArray]


def sigmoid(logits: FloatArray) -> FloatArray:
    return np.exp(-np.logaddexp(0.0, -logits))


def binary_cross_entropy(logits: FloatArray, labels: FloatArray) -> float:
    """Return the mean loss from logits and binary labels of the same shape."""
    wrong_class_logits = np.where(labels == 1.0, -logits, logits)
    return float(np.logaddexp(0.0, wrong_class_logits).mean())


def _loss_gradient(logits: FloatArray, labels: FloatArray) -> FloatArray:
    # For a positive label, -sigmoid(-logit) avoids subtracting nearly equal values.
    return np.where(labels == 1.0, -sigmoid(-logits), sigmoid(logits)) / labels.size


def _glorot_weights(
    rng: np.random.Generator, fan_in: int, fan_out: int
) -> FloatArray:
    limit = np.sqrt(6.0 / (fan_in + fan_out))
    return rng.uniform(-limit, limit, size=(fan_in, fan_out))


class LogisticRegression:
    """Two input features mapped directly to one output logit."""

    def __init__(self, rng: np.random.Generator) -> None:
        self.parameters = {
            "weights": _glorot_weights(rng, fan_in=2, fan_out=1),
            "bias": np.zeros(1),
        }

    def logits(self, features: FloatArray) -> FloatArray:
        return features @ self.parameters["weights"] + self.parameters["bias"]

    def gradients(self, features: FloatArray, labels: FloatArray) -> Parameters:
        output_gradient = _loss_gradient(self.logits(features), labels)
        return {
            "weights": features.T @ output_gradient,
            "bias": output_gradient.sum(axis=0),
        }


class XorNetwork:
    """A 2 → 4 → 1 multilayer perceptron with a tanh hidden layer."""

    def __init__(self, rng: np.random.Generator) -> None:
        self.parameters = {
            "hidden_weights": _glorot_weights(rng, fan_in=2, fan_out=4),
            "hidden_bias": np.zeros(4),
            "output_weights": _glorot_weights(rng, fan_in=4, fan_out=1),
            "output_bias": np.zeros(1),
        }

    def _forward(self, features: FloatArray) -> tuple[FloatArray, FloatArray]:
        parameters = self.parameters
        hidden_input = features @ parameters["hidden_weights"] + parameters["hidden_bias"]
        hidden = np.tanh(hidden_input)
        logits = hidden @ parameters["output_weights"] + parameters["output_bias"]
        return hidden, logits

    def logits(self, features: FloatArray) -> FloatArray:
        _, logits = self._forward(features)
        return logits

    def gradients(self, features: FloatArray, labels: FloatArray) -> Parameters:
        hidden, logits = self._forward(features)
        output_gradient = _loss_gradient(logits, labels)
        hidden_gradient = output_gradient @ self.parameters["output_weights"].T
        hidden_input_gradient = hidden_gradient * (1.0 - hidden**2)
        return {
            "hidden_weights": features.T @ hidden_input_gradient,
            "hidden_bias": hidden_input_gradient.sum(axis=0),
            "output_weights": hidden.T @ output_gradient,
            "output_bias": output_gradient.sum(axis=0),
        }
