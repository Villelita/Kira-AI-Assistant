import math
import unittest

import numpy as np

from research.experiments.tiny_transformer import Bigram, generate
from research.models.tiny_transformer import Adam, TinyTransformer, TransformerConfig
from research.transformer_data import BOS, EOS, PAD, UNK, CharacterTokenizer, Record, corpus, windows


class DataTests(unittest.TestCase):
    def test_groups_and_text_are_disjoint_between_splits(self):
        splits = corpus()
        previous_groups = set()
        previous_text = set()
        for records in splits.values():
            groups = {record.group for record in records}
            texts = {record.text for record in records}
            self.assertTrue(groups)
            self.assertEqual(len(texts), len(records))
            self.assertFalse(groups & previous_groups)
            self.assertFalse(texts & previous_text)
            previous_groups.update(groups)
            previous_text.update(texts)
        self.assertEqual(splits, corpus())

    def test_tokenizer_normalizes_accents_and_marks_unknown_characters(self):
        tokenizer = CharacterTokenizer(("año, día.",))
        tokens = tokenizer.encode("an\u0303o")
        self.assertEqual((tokens[0], tokens[-1]), (BOS, EOS))
        self.assertEqual(tokenizer.decode(tokens), "año")
        self.assertEqual(tokenizer.encode("x"), [BOS, UNK, EOS])

    def test_windows_cover_characters_once_and_avoid_crossing_records(self):
        tokenizer = CharacterTokenizer(("aábc", "ba"))
        records = (Record(("a", "b"), "aábc"), Record(("b", "a"), "ba"))
        x, y = windows(records, tokenizer, 3)
        _, a, accent, b, c, _ = tokenizer.encode("aábc")
        np.testing.assert_array_equal(x, [[BOS, a, accent], [b, c, PAD], [BOS, b, a]])
        np.testing.assert_array_equal(y, [[a, accent, b], [c, EOS, PAD], [b, a, EOS]])
        self.assertEqual(np.count_nonzero(y != PAD), 8)


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.model = TinyTransformer(TransformerConfig(8, context=5, width=8, heads=2, hidden_width=12),
                                     seed=17, dtype=np.float64)
        self.inputs = np.array([[BOS, 4, 4, 5, PAD], [BOS, 5, 6, 5, PAD]])
        self.targets = np.array([[4, 4, 5, EOS, PAD], [5, 6, 5, EOS, PAD]])

    def test_future_tokens_cannot_change_earlier_predictions(self):
        altered = self.inputs.copy()
        altered[:, 3:] = [[6, 5], [4, 6]]
        original_logits = self.model.logits(self.inputs)
        changed_logits = self.model.logits(altered)
        np.testing.assert_allclose(original_logits[:, :3], changed_logits[:, :3], rtol=0.0, atol=1e-12)
        self.assertGreater(np.linalg.norm(original_logits[:, 3:] - changed_logits[:, 3:]), 0.01)

    def test_padding_does_not_change_loss(self):
        padded = self.model.loss(self.inputs, self.targets, pad=PAD)
        unpadded = self.model.loss(self.inputs[:, :4], self.targets[:, :4], pad=PAD)
        self.assertAlmostEqual(padded, unpadded, places=12)
        with self.assertRaisesRegex(ValueError, "At least one target"):
            self.model.loss(self.inputs, np.zeros_like(self.targets), pad=PAD)

    def test_manual_gradients_match_central_finite_differences(self):
        _, gradients = self.model.loss_and_gradients(self.inputs, self.targets, pad=PAD)
        self.assertEqual(set(gradients), set(self.model.parameters))
        epsilon = 1e-5
        for name, parameter in self.model.parameters.items():
            gradient = gradients[name]
            self.assertEqual(gradient.shape, parameter.shape)
            self.assertTrue(np.isfinite(gradient).all())
            indices = {0, parameter.size // 2, int(np.abs(gradient).argmax())}
            for index in indices:
                with self.subTest(parameter=name, index=index):
                    original = parameter.flat[index]
                    parameter.flat[index] = original + epsilon
                    positive = self.model.loss(self.inputs, self.targets, pad=PAD)
                    parameter.flat[index] = original - epsilon
                    negative = self.model.loss(self.inputs, self.targets, pad=PAD)
                    parameter.flat[index] = original
                    numerical = (positive - negative) / (2 * epsilon)
                    np.testing.assert_allclose(gradient.flat[index], numerical, rtol=3e-5, atol=2e-8)

    def test_adam_can_fit_a_tiny_batch(self):
        initial = self.model.loss(self.inputs, self.targets, pad=PAD)
        optimizer = Adam(self.model.parameters, learning_rate=0.02)
        for _ in range(55):
            _, gradients = self.model.loss_and_gradients(self.inputs, self.targets, pad=PAD)
            optimizer.update(self.model.parameters, gradients)
        self.assertLess(self.model.loss(self.inputs, self.targets, pad=PAD), initial * 0.15)


class ComparisonTests(unittest.TestCase):
    def test_bigram_smoothing_and_masked_targets(self):
        x = np.array([[BOS, 4, PAD]])
        y = np.array([[4, EOS, PAD]])
        bigram = Bigram(x, y, vocabulary_size=5)
        metrics = bigram.evaluate(x, y)
        self.assertEqual(metrics.tokens, 2)
        self.assertAlmostEqual(metrics.loss, -math.log(1.5 / 3.5))
        self.assertAlmostEqual(metrics.perplexity, 3.5 / 1.5)

    def test_generation_rolls_the_context_and_stops_at_end_token(self):
        tokenizer = CharacterTokenizer(("año",))
        config = TransformerConfig(tokenizer.vocabulary_size, context=2)
        _, a, enye, o, _ = tokenizer.encode("año")

        class PredictableModel:
            def __init__(self):
                self.config = config
                self.contexts = []
                self.next_tokens = iter((o, EOS))

            def logits(self, tokens):
                self.contexts.append(tokens[0].tolist())
                scores = np.zeros((*tokens.shape, config.vocabulary_size))
                scores[0, -1, PAD] = 20
                scores[0, -1, next(self.next_tokens)] = 10
                return scores

        model = PredictableModel()
        self.assertEqual(generate(model, tokenizer, "añ", limit=4, temperature=0, seed=1), "año")
        self.assertEqual(model.contexts, [[a, enye], [enye, o]])
