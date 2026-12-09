import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import patch

from src.assistant.__main__ import main
from src.assistant.mail_classification import active_mail_lines, classify_mail


class MailClassificationTests(unittest.TestCase):
    def test_explicit_action_preserves_numbered_body_evidence(self):
        result = classify_mail("Documentos", ("Hola", "", "Por favor, envía el registro."))
        self.assertEqual(result.label, "action_required")
        self.assertEqual(result.evidence, ((3, "Por favor, envía el registro."),))

    def test_informational_marker_preserves_subject_evidence(self):
        result = classify_mail("Sólo para tu información", ("La sala abre a las ocho.",))
        self.assertEqual(result.label, "informational")
        self.assertEqual(result.evidence, ((None, "Sólo para tu información"),))

    def test_conflicting_signals_are_sent_to_review(self):
        result = classify_mail("Solo para tu conocimiento", ("¿Podrías revisar la edición?",))
        self.assertEqual(result.label, "review")
        self.assertEqual(result.evidence, (
            (1, "¿Podrías revisar la edición?"),
            (None, "Solo para tu conocimiento"),
        ))

    def test_ignores_quotes_and_preserves_original_line_numbers(self):
        lines = (" > No se requiere acción.", "", "¿Puedes enviar el registro?", "El lunes escribió:",
                 "Solo para tu información. Es el aviso anterior.")
        self.assertEqual(active_mail_lines(lines), ((3, "¿Puedes enviar el registro?"),))
        self.assertEqual(classify_mail("Consulta", lines).label, "action_required")

    def test_negated_request_and_no_visible_body_are_sent_to_review(self):
        self.assertEqual(classify_mail("Agenda", ("No puedes enviar el horario aún.",)).label, "review")
        self.assertEqual(classify_mail("Acción requerida", ("", "> Cuerpo citado.",)).label, "review")

    def test_no_action_is_assumed_from_generic_status_information(self):
        result = classify_mail("Estado del envío", ("El pedido sigue en camino.",))
        self.assertEqual(result.label, "review")
        self.assertEqual(result.evidence, ())


class MailClassificationCliTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.source = self.directory / "synthetic.eml"

    def command(self):
        output, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            status = main(["--reminder-db", str(self.directory / "tasks.sqlite3"),
                           "mail", "classify", str(self.source)])
        return status, output.getvalue(), errors.getvalue()

    def test_classification_is_read_only_and_displays_evidence(self):
        message = EmailMessage()
        message["Subject"] = "Mesa ficticia"
        message.set_content("Hola.\n\n¿Puedes confirmar el lugar de la mesa?")
        original = message.as_bytes()
        self.source.write_bytes(original)
        with patch("src.assistant.__main__.TaskStore.open") as tasks, patch(
            "src.assistant.__main__.ReminderStore.open"
        ) as reminders:
            status, output, errors = self.command()
        self.assertEqual((status, errors), (0, ""))
        self.assertIn("Category | action_required", output)
        self.assertIn("Evidence (body line 3) | ¿Puedes confirmar el lugar de la mesa?", output)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertFalse((self.directory / "tasks.sqlite3").exists())
        tasks.assert_not_called()
        reminders.assert_not_called()

    def test_html_only_is_review_even_with_an_action_subject(self):
        message = EmailMessage()
        message["Subject"] = "Acción requerida"
        message.set_content("<p>¿Puedes confirmar el horario?</p>", subtype="html")
        self.source.write_bytes(message.as_bytes())
        status, output, errors = self.command()
        self.assertEqual((status, errors), (0, ""))
        self.assertIn("Category | review", output)
        self.assertIn("No eligible plain-text body", output)
        self.assertNotIn("horario", output)


if __name__ == "__main__":
    unittest.main()
