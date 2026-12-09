# XOR experiment

The experiment asks whether a small neural network can learn XOR and whether its hand-derived gradients match numerical estimates. Run it from the repository root using the [research setup](../../README.md#run-the-xor-experiment).

## Data and models

The dataset is the complete binary truth table. The inputs `(0, 0)`, `(0, 1)`, `(1, 0)`, and `(1, 1)` have labels `0, 1, 1, 0`. The positive examples are on opposite corners, so a single straight decision boundary cannot separate the classes.

- **Logistic regression.** Two weights and one bias produce the logit $Z=XW+b$.
- **Multilayer perceptron.** The hidden layer computes $H=\tanh(XW_1+b_1)$ with $W_1$ of shape $2\times4$. The output is $Z=HW_2+b_2$, with $W_2$ of shape $4\times1$. Including biases, the network has 17 trainable parameters.

The sigmoid maps a logit to a probability. Classification uses probability at least 0.5, equivalent to a logit at least zero. For a binary label $y$ and logit $z$, binary cross-entropy is $\log(1+\exp((1-2y)z))$. The code uses `logaddexp` to evaluate it without exponentiating a large positive logit directly.

## Backpropagation and training

For $n$ examples, the derivative of the mean loss with respect to the output logits is $D=(\sigma(Z)-Y)/n$. For positive labels the implementation computes $-\sigma(-Z)/n$ to avoid subtracting nearly equal values. Logistic regression uses $X^{\mathsf T}D$ for the weight gradient. The network uses $H^{\mathsf T}D$ at the output and propagates $D$ through $W_2^{\mathsf T}$ and the `tanh` derivative $1-H^2$. Multiplying the resulting hidden gradient by $X^{\mathsf T}$ gives the gradient of $W_1$. Bias gradients sum the corresponding derivatives over the rows.

Each step subtracts the learning rate times the gradient calculated on all four examples. Both classifiers use `float64` arrays, Glorot uniform weights, and zero biases. This setup makes each gradient visible in the code. A framework with automatic differentiation would support larger models more easily and provides a reference for a later experiment.

## Measured results

Measured on December 7, 2026, on the Windows 11 x64 laptop with an Intel Core i5-12500H. The locked research environment used CPython 3.12.16, NumPy 2.5.5, and `uv` 0.13.7. The default run used independent PCG64 generators for seeds `0`, `1`, and `2`, with 4,000 full-batch updates and a learning rate of 0.5 per model. The timer measures gradient and parameter updates only. Times below are from one run and will vary with load.

| Seed | Model | Initial BCE | Final BCE | Correct | Predictions | Training time (s) |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | Logistic regression | 0.712997 | 0.693147 | 1/4 | `1000` | 0.0521 |
| 0 | Multilayer perceptron | 0.728558 | 0.001017 | 4/4 | `0110` | 0.0960 |
| 1 | Logistic regression | 0.790816 | 0.693147 | 1/4 | `0001` | 0.0526 |
| 1 | Multilayer perceptron | 0.734200 | 0.001073 | 4/4 | `0110` | 0.0904 |
| 2 | Logistic regression | 0.762655 | 0.693147 | 1/4 | `1000` | 0.0514 |
| 2 | Multilayer perceptron | 0.697484 | 0.001056 | 4/4 | `0110` | 0.0919 |

The logistic model converged to $\log 2$, the loss for assigning probability 0.5 to every example. A check using the same settings measured absolute logits below $1.6\times10^{-16}$ for all seeds. The observed thresholded predictions depend on the signs of those floating-point residuals. They can change across numerical environments even when the loss matches.

The network fit all four points for each measured seed. Training and evaluation used the same four rows, so these results describe fit on the truth table. Generalization to unseen inputs would require an independent evaluation set.

## Automated checks

All five tests passed. They check the truth table and parameter dimensions, stable sigmoid and loss for large logits, analytic gradients for all 20 parameters across the two classifiers, recovery of the truth table for the three default seeds, and convergence of the logistic baseline to $\log 2$. The gradient test uses central differences at seed `17`, step size `1e-5`, relative tolerance `1e-5`, and absolute tolerance `1e-8`.

- [Model definitions and explicit gradients](../models/xor.py)
- [Training and comparison entry point](xor.py)
- [Automated tests](../../tests/research/test_xor.py)
