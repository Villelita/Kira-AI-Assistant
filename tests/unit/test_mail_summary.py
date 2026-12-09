import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from email.message import EmailMessage
from pathlib import Path

from src.assistant.__main__ import main
from src.assistant.mail_summary import MAX_EXCERPTS, MAX_SUMMARY_CHARS, Excerpt, summarize_mail


class MailSummaryTests(unittest.TestCase):
    def test_excerpts_preserve_wrapped_text_and_original_line_ranges(self):
        body = ("Hola, equipo.", "", "Se aprobó la agenda", "con tiempo para preguntas.", "", "Gracias.")
        result = summarize_mail("Agenda", body)
        self.assertEqual(result.excerpts, (Excerpt(3, 4, "Se aprobó la agenda\ncon tiempo para preguntas."),))

    def test_ranked_summary_surfaces_a_late_change_and_flags_the_old_schedule(self):
        body = ("La entrega se planeó para el lunes.", "", "Se archivaron los recibos.", "",
                "La puerta lateral estará habilitada.", "", "Corrección: la entrega queda para el martes.")
        summary = summarize_mail("Entrega", body)
        lead = summarize_mail("Entrega", body, ranked=False)
        self.assertEqual(summary.excerpts[0].first_line, 7)
        self.assertEqual(summary.review_lines, (1, 7))
        self.assertEqual([item.first_line for item in lead.excerpts], [1, 3, 5])
        self.assertEqual(lead.review_lines, ())

    def test_flags_competing_times_for_the_same_topic(self):
        body = ("La ceremonia será el viernes a las 09:00.", "",
                "La ceremonia figura para el viernes a las 15:00.")
        summary = summarize_mail("Ceremonia", body)
        self.assertEqual(summary.review_lines, (1, 3))

    def test_short_correction_can_flag_an_earlier_time_without_repeating_the_topic(self):
        body = ("El taller abre a las 09:00.", "", "Corrección: ahora empieza a las 12:00.")
        self.assertEqual(summarize_mail("Taller", body).review_lines, (1, 3))

    def test_distinct_topics_and_compatible_times_keep_their_excerpt_context(self):
        independent = ("El almacén abre el lunes.", "", "La exposición comienza el viernes.")
        compatible = ("La sesión se realizará el jueves.", "", "La sesión comienza el jueves a las 09:00.")
        self.assertEqual(summarize_mail("Avisos", independent).review_lines, ())
        self.assertEqual(summarize_mail("Sesión", compatible).review_lines, ())

    def test_quoted_content_after_reply_separator_is_excluded(self):
        body = ("¿Puedes confirmar el horario?", "", "> La versión previa se cancela.",
                "-----Mensaje original-----", "Corrección: no habrá reunión.")
        summary = summarize_mail("Horario", body)
        self.assertEqual(summary.excerpts, (Excerpt(1, 1, body[0]),))
        self.assertEqual(summary.review_lines, ())

    def test_duplicate_excerpts_are_collapsed_and_bullets_stay_separate(self):
        body = ("El orden está publicado.", "", "EL ORDEN ESTÁ PUBLICADO.", "", "- Entrada lateral.",
                "- Confirma asistencia.", "  Usa el canal habitual.")
        result = summarize_mail("Orden", body)
        self.assertEqual([item.first_line for item in result.excerpts], [1, 5, 6])
        self.assertEqual(result.excerpts[-1].text, "- Confirma asistencia.\n  Usa el canal habitual.")

    def test_budget_skips_oversized_paragraphs_without_cutting_their_text(self):
        long = "texto " * MAX_SUMMARY_CHARS
        body = (long, "", "Dato uno. " * 23, "", "Dato dos. " * 23, "", "Dato tres. " * 21, "", "Dato cuatro.")
        summary = summarize_mail("Aviso", body)
        self.assertLessEqual(len(summary.excerpts), MAX_EXCERPTS)
        self.assertLessEqual(sum(len(item.text) for item in summary.excerpts), MAX_SUMMARY_CHARS)
        self.assertNotIn(1, [item.first_line for item in summary.excerpts])
        for item in summary.excerpts:
            self.assertEqual(item.text, "\n".join(body[item.first_line - 1:item.last_line]))


class MailSummaryCliTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.source = self.directory / "correo.eml"
        self.database = self.directory / "task.sqlite3"

    def command(self):
        output, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            status = main(["--reminder-db", str(self.database), "mail", "summarize", str(self.source)])
        return status, output.getvalue(), errors.getvalue()

    def test_cli_displays_evidence_and_leaves_mail_and_database_untouched(self):
        message = EmailMessage()
        message["Subject"] = "Compra"
        message.set_content("La compra se registró el lunes.\n\nCorrección: la compra se registró el jueves,\n"
                            "en la oficina norte.", cte="base64")
        original = message.as_bytes()
        self.source.write_bytes(original)
        self.database.write_bytes(b"unchanged")
        status, output, errors = self.command()
        self.assertEqual((status, errors), (0, ""))
        self.assertIn("Review | Compare timing or changes at body lines 1, 3.", output)
        self.assertIn("Body lines 3-4 | Corrección: la compra se registró el jueves, en la oficina norte.", output)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(self.database.read_bytes(), b"unchanged")

    def test_html_only_and_empty_plain_body_have_clear_status(self):
        message = EmailMessage()
        message["Subject"] = "Aviso"
        message.set_content("<p>HTML que no se resume.</p>", subtype="html")
        self.source.write_bytes(message.as_bytes())
        status, output, errors = self.command()
        self.assertEqual((status, errors), (0, ""))
        self.assertIn("No eligible plain-text body", output)
        self.assertNotIn("HTML que no se resume.", output)

        message.set_content("Gracias.\n")
        self.source.write_bytes(message.as_bytes())
        self.assertIn("No current excerpts fit the summary budget.", self.command()[1])
        self.assertFalse(self.database.exists())


if __name__ == "__main__":
    unittest.main()
