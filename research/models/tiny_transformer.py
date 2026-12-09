"""A single-block causal Transformer and its explicit reverse-mode gradients."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray


FloatArray = NDArray[np.floating]
TokenArray = NDArray[np.integer]
Gradients = dict[str, FloatArray]


@dataclass(frozen=True)
class TransformerConfig:
    vocabulary_size: int
    context: int = 48
    width: int = 32
    heads: int = 2
    hidden_width: int = 64

    def __post_init__(self) -> None:
        if min(self.vocabulary_size, self.context, self.width, self.heads, self.hidden_width) < 1:
            raise ValueError("Transformer dimensions must be positive.")
        if self.width % self.heads:
            raise ValueError("The model width must be divisible by the head count.")


@dataclass(frozen=True)
class Normalization:
    centered_and_scaled: FloatArray
    inverse_std: FloatArray


def _normalize(features: FloatArray, scale: FloatArray, bias: FloatArray) -> tuple[FloatArray, Normalization]:
    centered = features - features.mean(axis=-1, keepdims=True)
    inverse_std = 1 / np.sqrt(np.mean(centered * centered, axis=-1, keepdims=True) + 1e-5)
    standard = centered * inverse_std
    return standard * scale + bias, Normalization(standard, inverse_std)


def _normalize_backward(
    incoming: FloatArray, scale: FloatArray, state: Normalization,
) -> tuple[FloatArray, FloatArray, FloatArray]:
    standard = state.centered_and_scaled
    scaled = incoming * scale
    features = state.inverse_std * (scaled - scaled.mean(axis=-1, keepdims=True)
                                    - standard * (scaled * standard).mean(axis=-1, keepdims=True))
    return features, (incoming * standard).sum(axis=(0, 1)), incoming.sum(axis=(0, 1))


def _weight_gradient(features: FloatArray, incoming: FloatArray) -> FloatArray:
    return features.reshape(-1, features.shape[-1]).T @ incoming.reshape(-1, incoming.shape[-1])


def _cross_entropy(logits: FloatArray, targets: TokenArray, pad: int) -> tuple[float, FloatArray]:
    if (targets.shape != logits.shape[:-1] or targets.dtype.kind not in "iu"
            or np.any(targets < 0) or np.any(targets >= logits.shape[-1])):
        raise ValueError("Targets must be valid token IDs matching the batch and context dimensions.")
    mask = targets != pad
    count = int(mask.sum())
    if not count:
        raise ValueError("At least one target is required after masking padding.")
    shifted = logits - logits.max(axis=-1, keepdims=True)
    exponentials = np.exp(shifted)
    totals = exponentials.sum(axis=-1, keepdims=True)
    selected = np.take_along_axis(shifted, targets[..., None], axis=-1)[..., 0]
    loss = (np.log(totals[..., 0]) - selected)[mask].mean(dtype=np.float64)

    gradient = exponentials / totals
    np.put_along_axis(gradient, targets[..., None],
                      np.take_along_axis(gradient, targets[..., None], axis=-1) - 1, axis=-1)
    gradient *= mask[..., None] / gradient.dtype.type(count)
    return float(loss), gradient


@dataclass(frozen=True)
class ForwardPass:
    attention_input: FloatArray
    attention_norm: Normalization
    queries: FloatArray
    keys: FloatArray
    values: FloatArray
    probabilities: FloatArray
    attended: FloatArray
    feed_forward_input: FloatArray
    feed_forward_norm: Normalization
    hidden: FloatArray
    output: FloatArray
    output_norm: Normalization
    logits: FloatArray


class TinyTransformer:
    def __init__(self, config: TransformerConfig, *, seed: int, dtype=np.float32) -> None:
        self.config = config
        generator = np.random.default_rng(seed)
        width, hidden, vocab = config.width, config.hidden_width, config.vocabulary_size

        def weights(inputs: int, outputs: int) -> FloatArray:
            return generator.normal(0, inputs ** -0.5, (inputs, outputs)).astype(dtype)

        self.parameters = {
            "token_embeddings": generator.normal(0, 0.05, (vocab, width)).astype(dtype),
            "position_embeddings": generator.normal(0, 0.05, (config.context, width)).astype(dtype),
            "attention_scale": np.ones(width, dtype=dtype),
            "attention_bias": np.zeros(width, dtype=dtype),
            "qkv": weights(width, 3 * width),
            "attention_output": weights(width, width),
            "feed_forward_scale": np.ones(width, dtype=dtype),
            "feed_forward_bias": np.zeros(width, dtype=dtype),
            "hidden_weights": weights(width, hidden),
            "hidden_bias": np.zeros(hidden, dtype=dtype),
            "projection": weights(hidden, width),
            "projection_bias": np.zeros(width, dtype=dtype),
            "output_scale": np.ones(width, dtype=dtype),
            "output_bias": np.zeros(width, dtype=dtype),
            "readout": weights(width, vocab),
            "readout_bias": np.zeros(vocab, dtype=dtype),
        }
        self._head_width = width // config.heads
        self._attention_factor = np.dtype(dtype).type(self._head_width ** -0.5)
        self._causal = np.tri(config.context, dtype=bool)

    def _forward(self, tokens: TokenArray) -> ForwardPass:
        if (tokens.ndim != 2 or not tokens.shape[0] or not 0 < tokens.shape[1] <= self.config.context
                or tokens.dtype.kind not in "iu" or np.any(tokens < 0) or np.any(tokens >= self.config.vocabulary_size)):
            raise ValueError("Inputs must be a nonempty batch of valid token IDs within the context window.")
        p = self.parameters
        batch, length = tokens.shape
        width = self.config.width
        features = p["token_embeddings"][tokens] + p["position_embeddings"][:length]
        attention_input, attention_norm = _normalize(features, p["attention_scale"], p["attention_bias"])
        qkv = (attention_input @ p["qkv"]).reshape(batch, length, 3, self.config.heads, self._head_width)
        queries, keys, values = qkv.transpose(2, 0, 3, 1, 4)
        scores = (queries @ keys.swapaxes(-2, -1)) * self._attention_factor
        scores = np.where(self._causal[:length, :length], scores, -np.inf)
        probabilities = np.exp(scores - scores.max(axis=-1, keepdims=True))
        probabilities /= probabilities.sum(axis=-1, keepdims=True)
        attended = (probabilities @ values).transpose(0, 2, 1, 3).reshape(batch, length, width)
        residual = features + attended @ p["attention_output"]

        feed_forward_input, feed_forward_norm = _normalize(residual, p["feed_forward_scale"], p["feed_forward_bias"])
        hidden = np.tanh(feed_forward_input @ p["hidden_weights"] + p["hidden_bias"])
        combined = residual + hidden @ p["projection"] + p["projection_bias"]
        output, output_norm = _normalize(combined, p["output_scale"], p["output_bias"])
        logits = output @ p["readout"] + p["readout_bias"]
        return ForwardPass(attention_input, attention_norm, queries, keys, values, probabilities, attended,
                           feed_forward_input, feed_forward_norm, hidden, output, output_norm, logits)

    def logits(self, tokens: TokenArray) -> FloatArray:
        return self._forward(tokens).logits

    def loss(self, tokens: TokenArray, targets: TokenArray, *, pad: int) -> float:
        return _cross_entropy(self.logits(tokens), targets, pad)[0]

    def loss_and_gradients(self, tokens: TokenArray, targets: TokenArray, *, pad: int) -> tuple[float, Gradients]:
        state = self._forward(tokens)
        loss, d_logits = _cross_entropy(state.logits, targets, pad)
        p = self.parameters
        gradients = {
            "readout": _weight_gradient(state.output, d_logits),
            "readout_bias": d_logits.sum(axis=(0, 1)),
        }
        d_output = d_logits @ p["readout"].T
        d_combined, gradients["output_scale"], gradients["output_bias"] = _normalize_backward(
            d_output, p["output_scale"], state.output_norm,
        )

        gradients["projection"] = _weight_gradient(state.hidden, d_combined)
        gradients["projection_bias"] = d_combined.sum(axis=(0, 1))
        d_hidden = (d_combined @ p["projection"].T) * (1 - state.hidden ** 2)
        gradients["hidden_weights"] = _weight_gradient(state.feed_forward_input, d_hidden)
        gradients["hidden_bias"] = d_hidden.sum(axis=(0, 1))
        d_feed_forward = d_hidden @ p["hidden_weights"].T
        d_residual, gradients["feed_forward_scale"], gradients["feed_forward_bias"] = _normalize_backward(
            d_feed_forward, p["feed_forward_scale"], state.feed_forward_norm,
        )
        d_residual += d_combined

        gradients["attention_output"] = _weight_gradient(state.attended, d_residual)
        batch, length = tokens.shape
        d_attended = (d_residual @ p["attention_output"].T).reshape(batch, length, self.config.heads, self._head_width)
        d_heads = d_attended.transpose(0, 2, 1, 3)
        d_weights = d_heads @ state.values.swapaxes(-2, -1)
        d_values = state.probabilities.swapaxes(-2, -1) @ d_heads
        d_scores = state.probabilities * (d_weights - (d_weights * state.probabilities).sum(axis=-1, keepdims=True))
        d_scores *= self._attention_factor
        d_queries = d_scores @ state.keys
        d_keys = d_scores.swapaxes(-2, -1) @ state.queries
        d_qkv = np.stack((d_queries, d_keys, d_values)).transpose(1, 3, 0, 2, 4).reshape(batch, length, -1)
        gradients["qkv"] = _weight_gradient(state.attention_input, d_qkv)
        d_features, gradients["attention_scale"], gradients["attention_bias"] = _normalize_backward(
            d_qkv @ p["qkv"].T, p["attention_scale"], state.attention_norm,
        )
        d_features += d_residual

        gradients["token_embeddings"] = np.zeros_like(p["token_embeddings"])
        np.add.at(gradients["token_embeddings"], tokens, d_features)
        gradients["position_embeddings"] = np.zeros_like(p["position_embeddings"])
        gradients["position_embeddings"][:length] = d_features.sum(axis=0)
        return loss, gradients


class Adam:
    def __init__(self, parameters: dict[str, FloatArray], *, learning_rate: float) -> None:
        self.learning_rate = learning_rate
        self.first = {name: np.zeros_like(value) for name, value in parameters.items()}
        self.second = {name: np.zeros_like(value) for name, value in parameters.items()}
        self.step = 0

    def update(self, parameters: dict[str, FloatArray], gradients: Gradients) -> None:
        self.step += 1
        for name, parameter in parameters.items():
            gradient = gradients[name]
            self.first[name] *= 0.9
            self.first[name] += 0.1 * gradient
            self.second[name] *= 0.999
            self.second[name] += 0.001 * gradient ** 2
            mean = self.first[name] / (1 - 0.9 ** self.step)
            squared_mean = self.second[name] / (1 - 0.999 ** self.step)
            parameter -= self.learning_rate * mean / (np.sqrt(squared_mean) + 1e-8)
