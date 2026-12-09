# Tiny character Transformer experiment

## Question

Can a small causal Transformer learn useful character patterns in synthetic Spanish assistant prompts, and do its manual gradients agree with numerical differences? This independently runnable experiment uses randomly initialized weights. Its generated text is a research result alongside the production assistant's existing models.

## Data and baseline

The versioned generator `assistant-es-v1` combines 12 actions, 16 objects, and seven Spanish templates. It assigns days and times deterministically. Split seed `1729` shuffles the 192 action–object pairs before allocating them to training, validation, and test. All seven sentences for a pair stay together. Exact records and pairs are disjoint. Vocabulary and template structure are shared among the splits, which makes this a controlled test of new combinations within the same synthetic domain.

| Split | Action–object pairs | Records | Windows | Scored targets |
| --- | ---: | ---: | ---: | ---: |
| Training | 153 | 1,071 | 1,539 | 50,912 |
| Validation | 19 | 133 | 204 | 6,454 |
| Test | 20 | 140 | 209 | 6,769 |

The corpus SHA-256 printed by the runner is `63c0402110885b8be95984f90ff23d0b19956105cc0041cf606023473b6fc644`. The tokenizer uses NFC Unicode normalization and learns 40 distinct characters from the training split. Four special tokens represent padding, starting, ending, and unknown text. Character targets are shifted by one position. Windows stay within each record. Scoring includes end tokens and masks padding. The validation and test splits had zero unknown targets. Attention context resets at the boundary of each scoring window. Sampling uses a rolling window of up to 48 tokens.

The bigram baseline counts the same training transitions and adds `0.5` to each vocabulary choice per input character. It predicts the next character from the immediately preceding character. Both models use the same held-out targets. Cross-entropy is the mean negative natural logarithm of the probability assigned to the correct target. Perplexity is the exponential of that mean, so a lower value indicates better predictions on this corpus.

## Model and backpropagation

The model has 12,876 trainable parameters, learned token and position embeddings, one decoder block of width 32, two attention heads of width 16 each, and a width-64 feed-forward layer with `tanh`. It uses pre-layer normalization, residual connections, a final normalization, and a vocabulary projection. All training uses NumPy `float32`. The model has no recurrence.

Each head computes $S=QK^{\mathsf T}/\sqrt{16}$. Future positions are assigned a score of negative infinity before softmax. The resulting attention probabilities multiply $V$, and the two heads are concatenated and projected back to width 32. This operation creates a score matrix with shape `[batch, heads, context, context]`. [Original Transformer paper](https://arxiv.org/abs/1706.03762)

The implementation derives each gradient explicitly. At the output the mean cross-entropy derivative is $(P-Y)/N$ for scored targets. For a row of attention probabilities $A$ and incoming gradient $G$, the derivative through softmax is $A\odot(G-\sum_j A_jG_j)$. Matrix multiplications then distribute the gradient to queries, keys, and values. The residual paths add their gradients and `np.add.at` accumulates repeated token embedding contributions. Adam updates the parameters with bias-corrected first and second moments. [Adam paper](https://arxiv.org/abs/1412.6980)

## Observed results

The runs used Windows 11 x64, Intel Core i5-12500H, CPython 3.12.16, and NumPy 2.5.5 with one OpenBLAS thread. The fixed comparison used 500 Adam updates, a learning rate of `0.003`, and batches of 16 windows sampled with replacement. Each run used its reported seed for initialization, the next integer for minibatches, and the following integer for text sampling. Validation was observed at steps 0, 100, 250, and 500. The runner evaluated test after training ended for each preselected seed.

| Model | Seed | Validation loss at 0 | Validation loss at 100 | Validation loss at 250 | Validation loss at 500 | Test loss | Test perplexity |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Smoothed bigram | — | — | — | — | 1.8692 | 1.8704 | 6.491 |
| Transformer | 42 | 4.0255 | 1.2987 | 0.8897 | 0.5901 | 0.5874 | 1.799 |
| Transformer | 43 | 4.1076 | 1.3143 | 0.8654 | 0.5568 | 0.5517 | 1.736 |
| Transformer | 44 | 4.3373 | 1.3546 | 0.9361 | 0.6160 | 0.6038 | 1.829 |

Losses are natural-log nats per scored token. Mean test perplexity across Transformer seeds was **1.788**. The three Transformer training times were **1.908 s**, **2.029 s**, and **1.885 s**, excluding validation, test, and sampling. The bigram fit took **0.002–0.003 s**. Peak process working sets were **44.0 MiB**, **43.3 MiB**, and **43.5 MiB**, including the Python runtime, NumPy, and both models in each run. The Windows process counter reports the lifetime peak working set. [Microsoft counter definition](https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-process_memory_counters)

At temperature `0.7`, seed 42 produced `recuérdame compartir la la pupresta esta jues.`. The model learned some template structure and still repeated words and misspelled tokens. The results quantify next-character prediction on these shared templates. General Spanish, longer-context performance, and usefulness as a task assistant remain unmeasured.

## Verification and reproduction

Nine automated checks cover split integrity, Unicode normalization, windows, causal masking, padding, manual gradients, Adam convergence, bigram smoothing, and autoregressive generation. The finite-difference check samples scalar entries in all 16 parameter arrays using `float64`, epsilon `1e-5`, relative tolerance `3e-5`, and absolute tolerance `2e-8`. The causal check replaces future tokens and requires earlier logits to match to absolute tolerance `1e-12`.

Run from the repository root with the existing NumPy environment. See the [XOR setup](../../README.md#run-the-xor-experiment) if preparing a fresh checkout.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
foreach ($seed in @(42, 43, 44)) {
    & .\.venv\Scripts\python.exe -B -X utf8 -m research.experiments.tiny_transformer --seed $seed
}
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research -p test_tiny_transformer.py -v
```
