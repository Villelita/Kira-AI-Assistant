"""Train the character Transformer and compare it with a smoothed bigram."""

import argparse
import math
import os
import platform
import sys
from dataclasses import dataclass
from hashlib import sha256
from time import perf_counter

import numpy as np

from research.models.tiny_transformer import Adam, TinyTransformer, TokenArray, TransformerConfig
from research.transformer_data import BOS, CORPUS_VERSION, EOS, PAD, SPLIT_SEED, UNK, CharacterTokenizer, corpus, windows


DEFAULT_STEPS = 500
DEFAULT_SEED = 42
BATCH_SIZE = 16
LEARNING_RATE = 0.003
BIGRAM_SMOOTHING = 0.5


@dataclass(frozen=True)
class Metrics:
    loss: float
    tokens: int

    @property
    def perplexity(self) -> float:
        return math.exp(self.loss)


class Bigram:
    def __init__(self, inputs: TokenArray, targets: TokenArray, vocabulary_size: int) -> None:
        observed = targets != PAD
        counts = np.full((vocabulary_size, vocabulary_size), BIGRAM_SMOOTHING, dtype=np.float64)
        np.add.at(counts, (inputs[observed], targets[observed]), 1)
        self.log_probability = np.log(counts / counts.sum(axis=-1, keepdims=True))

    def evaluate(self, inputs: TokenArray, targets: TokenArray) -> Metrics:
        observed = targets != PAD
        return Metrics(float(-self.log_probability[inputs[observed], targets[observed]].mean()), int(observed.sum()))


def evaluate(model: TinyTransformer, inputs: TokenArray, targets: TokenArray) -> Metrics:
    total = 0.0
    scored_tokens = 0
    for offset in range(0, len(inputs), 32):
        batch = slice(offset, offset + 32)
        tokens = int(np.count_nonzero(targets[batch] != PAD))
        total += tokens * model.loss(inputs[batch], targets[batch], pad=PAD)
        scored_tokens += tokens
    return Metrics(total / scored_tokens, scored_tokens)


def generate(
    model: TinyTransformer, tokenizer: CharacterTokenizer, prefix: str, *,
    limit: int, temperature: float, seed: int,
) -> str:
    history = tokenizer.encode(prefix, end=False)
    generator = np.random.default_rng(seed)
    for _ in range(limit):
        visible = np.array([history[-model.config.context:]], dtype=np.int64)
        scores = model.logits(visible)[0, -1].astype(np.float64)
        scores[[PAD, BOS, UNK]] = -np.inf
        if temperature == 0:
            chosen = int(scores.argmax())
        else:
            weights = np.exp((scores - scores.max()) / temperature)
            chosen = int(generator.choice(len(weights), p=weights / weights.sum()))
        if chosen == EOS:
            break
        history.append(chosen)
    return tokenizer.decode(history)


def _show_metrics(label: str, metrics: Metrics) -> None:
    print(f"{label}: loss {metrics.loss:.4f} nats/token | perplexity {metrics.perplexity:.3f} | {metrics.tokens:,} targets",
          flush=True)


def peak_working_set_mib() -> float | None:
    if sys.platform != "win32":
        return None

    import ctypes
    from ctypes import wintypes

    class ProcessMemoryCounters(ctypes.Structure):
        _fields_ = [
            ("size", wintypes.DWORD), ("page_faults", wintypes.DWORD),
            ("peak_working_set", ctypes.c_size_t), ("working_set", ctypes.c_size_t),
            ("peak_paged_pool", ctypes.c_size_t), ("paged_pool", ctypes.c_size_t),
            ("peak_nonpaged_pool", ctypes.c_size_t), ("nonpaged_pool", ctypes.c_size_t),
            ("pagefile", ctypes.c_size_t), ("peak_pagefile", ctypes.c_size_t),
        ]

    current_process = ctypes.WinDLL("kernel32").GetCurrentProcess
    current_process.restype = wintypes.HANDLE
    read_memory = ctypes.WinDLL("psapi").GetProcessMemoryInfo
    read_memory.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessMemoryCounters), wintypes.DWORD]
    read_memory.restype = wintypes.BOOL
    counters = ProcessMemoryCounters()
    counters.size = ctypes.sizeof(counters)
    if not read_memory(current_process(), ctypes.byref(counters), counters.size):
        return None
    return counters.peak_working_set / (1024 ** 2)


def run(*, steps: int, seed: int, prefix: str, new_characters: int, temperature: float) -> None:
    splits = corpus()
    tokenizer = CharacterTokenizer(tuple(record.text for record in splits["train"]))
    config = TransformerConfig(tokenizer.vocabulary_size)
    encoded = {name: windows(records, tokenizer, config.context) for name, records in splits.items()}
    digest = sha256("\n".join(f"{name}\t{record.text}" for name, records in splits.items() for record in records)
                    .encode("utf-8")).hexdigest()

    print(f"Python {platform.python_version()} | NumPy {np.__version__} | {platform.system()} {platform.machine()}")
    print(f"OpenBLAS threads: {os.environ.get('OPENBLAS_NUM_THREADS', 'default')}")
    print(f"Corpus {CORPUS_VERSION} | split seed {SPLIT_SEED} | SHA-256 {digest}")
    print(f"Vocabulary {config.vocabulary_size} | context {config.context} | width {config.width} | "
          f"heads {config.heads} | feed-forward width {config.hidden_width}")
    for name, records in splits.items():
        inputs, targets = encoded[name]
        print(f"{name}: {len({record.group for record in records})} groups | {len(records)} records | "
              f"{len(inputs)} windows | {int((targets != PAD).sum())} targets | {int((targets == UNK).sum())} unknown")

    model = TinyTransformer(config, seed=seed)
    optimizer = Adam(model.parameters, learning_rate=LEARNING_RATE)
    minibatches = np.random.default_rng(seed + 1)
    train_inputs, train_targets = encoded["train"]
    bigram_start = perf_counter()
    bigram = Bigram(train_inputs, train_targets, config.vocabulary_size)
    bigram_seconds = perf_counter() - bigram_start
    validation = encoded["validation"]
    print(f"Model parameters: {sum(value.size for value in model.parameters.values()):,} | seed {seed} | "
          f"Adam learning rate {LEARNING_RATE:g} | batch size {BATCH_SIZE}")
    _show_metrics("Bigram validation", bigram.evaluate(*validation))
    _show_metrics("Transformer validation at step 0", evaluate(model, *validation))
    update_seconds = 0.0
    checkpoints = {max(1, steps // 5), max(1, steps // 2), steps}
    checkpoint_start = perf_counter()
    for step in range(1, steps + 1):
        indices = minibatches.integers(len(train_inputs), size=BATCH_SIZE)
        _, gradients = model.loss_and_gradients(train_inputs[indices], train_targets[indices], pad=PAD)
        optimizer.update(model.parameters, gradients)
        if step in checkpoints:
            update_seconds += perf_counter() - checkpoint_start
            _show_metrics(f"Transformer validation at step {step}", evaluate(model, *validation))
            checkpoint_start = perf_counter()

    _show_metrics("Bigram test", bigram.evaluate(*encoded["test"]))
    _show_metrics("Transformer test", evaluate(model, *encoded["test"]))
    print(f"Fit time: bigram {bigram_seconds:.3f} s | Transformer {update_seconds:.3f} s")
    sample = generate(model, tokenizer, prefix, limit=new_characters, temperature=temperature, seed=seed + 2)
    print(f"Example (prefix {prefix!r}, temperature {temperature:g}): {sample}")
    peak = peak_working_set_mib()
    if peak is not None:
        print(f"Peak process working set: {peak:.1f} MiB")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--steps", type=int, default=DEFAULT_STEPS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--prefix", default="recuérdame ")
    parser.add_argument("--new-characters", type=int, default=64)
    parser.add_argument("--temperature", type=float, default=0.7)
    args = parser.parse_args()
    if args.steps < 1 or args.seed < 0 or args.new_characters < 0:
        parser.error("steps must be positive, and seed and new character count must be nonnegative")
    if not math.isfinite(args.temperature) or args.temperature < 0:
        parser.error("temperature must be finite and nonnegative")
    run(steps=args.steps, seed=args.seed, prefix=args.prefix, new_characters=args.new_characters,
        temperature=args.temperature)


if __name__ == "__main__":
    main()
