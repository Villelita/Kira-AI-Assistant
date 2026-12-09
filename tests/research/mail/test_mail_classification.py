import tempfile
import unittest
from collections import Counter
from pathlib import Path

from research.experiments.mail_classification import Example, Thresholds, choose_thresholds, evaluate, load_dataset
from research.intent_data import normalize_text
from research.models.text_classifier import build_text_classifier


class MailExperimentTests(unittest.TestCase):
    def test_frozen_split_sizes_and_family_isolation(self):
        examples = load_dataset()
        self.assertEqual(Counter(example.split for example in examples), {"train": 42, "validation": 18, "test": 30})
        self.assertEqual(len({example.family for example in examples}), 30)
        for family in {example.family for example in examples}:
            self.assertEqual(len({example.split for example in examples if example.family == family}), 1)

    def test_dataset_rejects_normalized_duplicates_and_cross_partition_families(self):
        file = Path(self.enterContext(tempfile.TemporaryDirectory())) / "synthetic.csv"
        header = "subject,body,label,family,split\n"
        first = "Aviso,Acción ficticia,action_required,operations,train\n"
        file.write_text(header + first + "AVISO,accion FICTICIA,action_required,another,test\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            load_dataset(file)
        file.write_text(header + first + "Otro,Otro correo,action_required,operations,test\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "crosses"):
            load_dataset(file)

    def test_learning_uses_training_vocabulary_without_quoted_lines(self):
        examples = load_dataset()
        train = [example for example in examples if example.split == "train"]
        model = build_text_classifier(normalize_text).fit(
            [example.features for example in train], [example.label for example in train],
        )
        self.assertNotIn("tiraje", model.named_steps["tfidf"].vocabulary_)
        email = Example("Asunto", "Texto actual.\n> Cita oculta.\n-----Mensaje original-----\nParte oculta.",
                        "review", "synthetic", "test")
        self.assertEqual(email.features, "Asunto Texto actual.")

    def test_threshold_selection_uses_validation_labels_and_prioritizes_action_risk(self):
        examples = [
            Example("a", "a", "action_required", "a", "validation"),
            Example("b", "b", "informational", "b", "validation"),
            Example("c", "c", "review", "c", "validation"),
        ]
        threshold = choose_thresholds(examples, [0.48, 0.48, 0.59])
        self.assertEqual(threshold.classify(0.48), "review")
        self.assertEqual(threshold.classify(0.59), "review")
        self.assertEqual(Thresholds(0.35, 0.65).classify(0.65), "action_required")
        with self.assertRaisesRegex(ValueError, "validation"):
            choose_thresholds([*examples[:2], Example("c", "c", "review", "c", "test")], [0.48, 0.48, 0.59])

    def test_both_methods_measure_missed_and_reviewed_action_messages(self):
        report = evaluate()
        for method in ("rules", "tfidf_logistic"):
            result = report[method]
            self.assertEqual(sum(map(sum, result["confusion_matrix"])), 30)
            action = result["action_messages"]
            self.assertEqual(action["total"], 12)
            self.assertEqual(action["total"],
                             action["detected"] + action["sent_to_review"] + action["misclassified_informational"])


if __name__ == "__main__":
    unittest.main()
