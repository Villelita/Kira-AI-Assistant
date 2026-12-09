import csv
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from threadpoolctl import threadpool_limits

from research.experiments.intent_classification import evaluate, selective_metrics
from research.intent_data import FIELDS, KNOWN_INTENTS, UNKNOWN_INTENT, Example, load_dataset, normalize_text
from research.models.intent import Prediction, choose_threshold, fit_classifier, predict


class IntentDataTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()

    def fixture(self, *examples):
        path = self.root / "intent.csv"
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(FIELDS)
            writer.writerows(examples)
        return path

    def test_frozen_counts_and_scenario_families(self):
        examples = load_dataset()
        counts = Counter((example.intent, example.split) for example in examples)
        self.assertEqual(len(examples), 184)
        for intent in KNOWN_INTENTS:
            for split, count in (("train", 25), ("validation", 5), ("test", 10)):
                self.assertEqual(counts[intent, split], count)
            known_families = Counter(example.family for example in examples if example.intent == intent)
            self.assertEqual(len(known_families), 8)
            self.assertEqual(set(known_families.values()), {5})
        self.assertEqual(counts[UNKNOWN_INTENT, "validation"], 12)
        self.assertEqual(counts[UNKNOWN_INTENT, "test"], 12)
        family_splits = {split: {example.family for example in examples if example.split == split}
                         for split in ("train", "validation", "test")}
        self.assertTrue(family_splits["train"].isdisjoint(family_splits["validation"] | family_splits["test"]))
        self.assertTrue(family_splits["validation"].isdisjoint(family_splits["test"]))

    def test_normalized_duplicates_are_rejected_across_families(self):
        path = self.fixture(
            ("¿Qué dice el acta?", "document_question", "one", "train"),
            ("QUE  dice el acta", "document_question", "two", "test"),
        )
        with self.assertRaisesRegex(ValueError, "duplicate normalized"):
            load_dataset(path)

    def test_family_cannot_cross_splits_and_unknown_cannot_train(self):
        path = self.fixture(
            ("Avísame el viernes", "create_reminder", "laundry", "train"),
            ("Pon un aviso mañana", "create_reminder", "laundry", "validation"),
        )
        with self.assertRaisesRegex(ValueError, "crosses intent labels or splits"):
            load_dataset(path)
        path = self.fixture(("El asunto de ayer", UNKNOWN_INTENT, "unclear", "train"))
        with self.assertRaisesRegex(ValueError, "Invalid label"):
            load_dataset(path)

    def test_normalization_preserves_enye_and_keeps_single_letter_words(self):
        self.assertEqual(normalize_text("¿Qué año y mes?"), "que año y mes")


class IntentModelTests(unittest.TestCase):
    def test_pipeline_fits_vocabulary_from_training_rows_only(self):
        training = [
            Example("conversa sobre aves", "general_chat", "chat", "train"),
            Example("busca en el acta", "document_question", "doc", "train"),
            Example("guarda mi preferencia", "save_memory", "memory", "train"),
            Example("avísame mañana", "create_reminder", "reminder", "train"),
        ]
        held_out = Example("avísame para ver luciérnagas", "create_reminder", "new", "test")
        with threadpool_limits(limits=1):
            model = fit_classifier(training)
            predictions = predict(model, [held_out])
        vocabulary = model.named_steps["tfidf"].vocabulary_
        self.assertIn("avisame", vocabulary)
        self.assertNotIn("luciernagas", vocabulary)
        self.assertEqual(len(predictions), 1)
        with self.assertRaisesRegex(ValueError, "training examples"):
            fit_classifier([*training, held_out])

    def test_threshold_optimizes_balanced_validation_objective(self):
        examples = [Example(str(i), intent, f"group_{i}", "validation")
                    for i, intent in enumerate(("general_chat", "save_memory", UNKNOWN_INTENT, UNKNOWN_INTENT))]
        predictions = [Prediction("general_chat", 0.9), Prediction("save_memory", 0.6),
                       Prediction("create_reminder", 0.31), Prediction("save_memory", 0.59)]
        threshold = choose_threshold(examples, predictions)
        self.assertAlmostEqual(threshold, 0.595)
        with self.assertRaisesRegex(ValueError, "validation split only"):
            choose_threshold([Example("test", UNKNOWN_INTENT, "test", "test")], [predictions[0]])

    def test_selective_metrics_distinguish_wrong_labels_and_false_acceptance(self):
        examples = [Example(str(i), intent, f"family_{i}", "test")
                    for i, intent in enumerate(("general_chat", "save_memory", UNKNOWN_INTENT, UNKNOWN_INTENT))]
        predictions = [Prediction("general_chat", 0.8), Prediction("general_chat", 0.9),
                       Prediction("create_reminder", 0.7), Prediction("save_memory", 0.4)]
        report = selective_metrics(examples, predictions, 0.55)
        self.assertEqual(report["known_coverage"]["accepted"], 2)
        self.assertEqual(report["known_correct_and_accepted"]["correct"], 1)
        self.assertEqual(report["known_accuracy_when_accepted"], 0.5)
        self.assertEqual(report["unknown_false_acceptance"]["accepted"], 1)

    def test_runner_measures_both_baselines_on_the_held_out_rows(self):
        report = evaluate()
        self.assertEqual(report["dataset"]["total"], 184)
        self.assertEqual(report["abstention"]["test"]["known_coverage"]["total"], 40)
        self.assertEqual(report["abstention"]["test"]["unknown_false_acceptance"]["total"], 12)
        for model in ("baseline_test_known", "logistic_test_known"):
            matrix = report[model]["confusion_matrix"]
            self.assertEqual([sum(row) for row in matrix], [10, 10, 10, 10])
