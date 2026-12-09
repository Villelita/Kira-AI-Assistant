import math
import unittest

import numpy as np

from research.experiments.xor import (
    DEFAULT_LEARNING_RATE,
    DEFAULT_SEEDS,
    DEFAULT_STEPS,
    train,
    xor_examples,
)
from research.models.xor import LogisticRegression, XorNetwork, binary_cross_entropy, sigmoid


class XorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.features, self.labels = xor_examples()

    def test_xor_truth_table_and_output_shapes(self) -> None:
        np.testing.assert_array_equal(self.features, [[0, 0], [0, 1], [1, 0], [1, 1]])
        np.testing.assert_array_equal(self.labels, [[0], [1], [1], [0]])
        for model_type, expected_parameter_count in ((LogisticRegression, 3), (XorNetwork, 17)):
            with self.subTest(model=model_type.__name__):
                model = model_type(np.random.default_rng(0))
                self.assertEqual(model.logits(self.features).shape, self.labels.shape)
                self.assertEqual(
                    sum(parameter.size for parameter in model.parameters.values()),
                    expected_parameter_count,
                )

    def test_loss_and_sigmoid_are_stable_for_large_logits(self) -> None:
        logits = np.array([[-1000.0], [1000.0], [1000.0], [-1000.0]])
        with np.errstate(over="raise", invalid="raise"):
            np.testing.assert_array_equal(sigmoid(logits), self.labels)
            self.assertEqual(binary_cross_entropy(logits, self.labels), 0.0)
            self.assertEqual(binary_cross_entropy(logits, 1.0 - self.labels), 1000.0)
        self.assertAlmostEqual(binary_cross_entropy(np.zeros_like(logits), self.labels), math.log(2))

    def test_analytic_gradients_match_central_differences(self) -> None:
        epsilon = 1e-5
        for model_type in (LogisticRegression, XorNetwork):
            model = model_type(np.random.default_rng(17))
            analytic = model.gradients(self.features, self.labels)
            self.assertEqual(analytic.keys(), model.parameters.keys())
            for name, parameter in model.parameters.items():
                with self.subTest(model=model_type.__name__, parameter=name):
                    numerical = np.empty_like(parameter)
                    for index in np.ndindex(parameter.shape):
                        original = parameter[index]
                        try:
                            parameter[index] = original + epsilon
                            plus = binary_cross_entropy(model.logits(self.features), self.labels)
                            parameter[index] = original - epsilon
                            minus = binary_cross_entropy(model.logits(self.features), self.labels)
                        finally:
                            parameter[index] = original
                        numerical[index] = (plus - minus) / (2 * epsilon)
                    np.testing.assert_allclose(analytic[name], numerical, rtol=1e-5, atol=1e-8)

    def test_network_learns_all_four_points_for_each_default_seed(self) -> None:
        for seed in DEFAULT_SEEDS:
            with self.subTest(seed=seed):
                result = train(
                    XorNetwork(np.random.default_rng(seed)),
                    self.features,
                    self.labels,
                    steps=DEFAULT_STEPS,
                    learning_rate=DEFAULT_LEARNING_RATE,
                )
                self.assertLess(result.final_loss, result.initial_loss)
                self.assertEqual(result.correct, 4)
                self.assertEqual(result.predictions, (0, 1, 1, 0))

    def test_logistic_baseline_converges_to_balanced_class_loss(self) -> None:
        result = train(
            LogisticRegression(np.random.default_rng(0)),
            self.features,
            self.labels,
            steps=DEFAULT_STEPS,
            learning_rate=DEFAULT_LEARNING_RATE,
        )
        self.assertAlmostEqual(result.final_loss, math.log(2), places=10)
        # Floating-point ties near a zero logit can change individual predictions.
        self.assertLess(result.correct, self.labels.size)
