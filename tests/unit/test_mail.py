import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from email import policy
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import patch

from src.assistant.__main__ import main
from src.assistant.knowledge import KnowledgeError
from src.assistant.mail import MailError, inspect_mail


def message_with_headers():
    message = EmailMessage(policy=policy.SMTP)
    message["Subject"] = "Revisión de envío"
    message["From"] = "Tomás <tomas@example.invalid>"
    message["To"] = "Operaciones <ops@example.invalid>"
    message["Date"] = "Wed, 9 Dec 2026 09:30:00 -0600"
    return message


class LocalMailTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.source = self.directory / "synthetic #1.eml"

    def test_decode_international_headers_and_base64(self):
        message = message_with_headers()
        message.set_content("Hola.\n\nTomás entregará la guía mañana.", cte="base64")
        self.source.write_bytes(message.as_bytes())
        preview = inspect_mail(self.source)
        self.assertEqual(preview.source, self.source)
        self.assertEqual(dict(preview.headers), {
            "Subject": "Revisión de envío",
            "From": "Tomás <tomas@example.invalid>",
            "To": "Operaciones <ops@example.invalid>",
            "Date": "Wed, 09 Dec 2026 09:30:00 -0600",
        })
        self.assertEqual(preview.body_lines, ("Hola.", "", "Tomás entregará la guía mañana."))
        self.assertIsNone(preview.body_issue)

    def test_choose_plain_alternative_and_ignore_attachments_and_forwarded_bodies(self):
        message = message_with_headers()
        message.set_content("Irene revisará la guía.", charset="iso-8859-1", cte="quoted-printable")
        message.add_alternative('<p>HTML body</p><img src="https://assets.example.invalid/pixel">', subtype="html")
        message.add_attachment("Adjunto textual.", filename="another.txt")
        forwarded = EmailMessage()
        forwarded.set_content("Adentro del mensaje reenviado.")
        message.add_attachment(forwarded, filename="forward.eml")
        self.source.write_bytes(message.as_bytes())
        self.assertEqual(inspect_mail(self.source).body_lines, ("Irene revisará la guía.",))

    def test_named_part_without_attachment_disposition_is_excluded(self):
        message = message_with_headers()
        message.make_mixed()
        attached = EmailMessage()
        attached.set_content("Texto del adjunto.")
        attached.set_param("name", "attachment.txt")
        message.attach(attached)
        body = EmailMessage()
        body.set_content("Texto del cuerpo real.")
        message.attach(body)
        self.source.write_bytes(message.as_bytes())
        self.assertEqual(inspect_mail(self.source).body_lines, ("Texto del cuerpo real.",))

    def test_related_selects_the_designated_root_body(self):
        message = message_with_headers()
        message.make_related()
        resource = EmailMessage()
        resource.set_content("Contenido relacionado.")
        resource["Content-ID"] = "<resource@example.invalid>"
        message.attach(resource)
        body = EmailMessage()
        body.set_content("Cuerpo de la parte raíz.")
        body["Content-ID"] = "<body@example.invalid>"
        message.attach(body)
        message.set_param("start", "<body@example.invalid>")
        self.source.write_bytes(message.as_bytes())
        self.assertEqual(inspect_mail(self.source).body_lines, ("Cuerpo de la parte raíz.",))

    def test_html_only_returns_headers_without_body(self):
        message = message_with_headers()
        message.set_content("<p>Solo HTML</p>", subtype="html")
        self.source.write_bytes(message.as_bytes())
        preview = inspect_mail(self.source)
        self.assertEqual(dict(preview.headers)["Subject"], "Revisión de envío")
        self.assertEqual(preview.body_lines, ())
        self.assertIn("No eligible plain-text body", preview.body_issue)

    def test_invalid_encoding_displays_headers_and_marks_body_unreadable(self):
        for charset, transfer, body in (
            ("utf-8", "base64", b"%%%%"),
            ("utf-8", "8bit", b"\xff"),
            ("made-up-charset", "7bit", b"content"),
            ("utf-8", "unknown-transfer", b"content"),
        ):
            with self.subTest(charset=charset, transfer=transfer, body=body):
                headers = ("Subject: Synthetic message\n"
                           f"Content-Type: text/plain; charset={charset}\n"
                           f"Content-Transfer-Encoding: {transfer}\n\n")
                self.source.write_bytes(headers.encode("ascii") + body)
                preview = inspect_mail(self.source)
                self.assertEqual(dict(preview.headers)["Subject"], "Synthetic message")
                self.assertEqual(preview.body_lines, ())
                self.assertIn("could not be decoded", preview.body_issue)

    def test_reject_missing_unsupported_oversized_or_malformed_sources(self):
        with self.assertRaisesRegex(MailError, "not found"):
            inspect_mail(self.source)
        with self.assertRaisesRegex(KnowledgeError, r"\.eml"):
            inspect_mail(self.source.with_suffix(".txt"))
        self.source.write_bytes(b"Text without a message header")
        with self.assertRaisesRegex(MailError, "malformed"):
            inspect_mail(self.source)
        self.source.write_bytes(b"Subject: Test\nContent-Type: multipart/mixed\n\nMissing boundary.")
        with self.assertRaisesRegex(MailError, "MIME structure"):
            inspect_mail(self.source)
        with patch("src.assistant.mail.MAX_EMAIL_BYTES", 10):
            with self.assertRaisesRegex(MailError, "exceeds"):
                inspect_mail(self.source)


class MailCliTests(unittest.TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.source = self.directory / "synthetic #1.eml"
        self.database = self.directory / "assistant.sqlite3"

    def command(self, *args):
        output, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(errors):
            status = main(["--reminder-db", str(self.database), "mail", "inspect", str(self.source), *args])
        return status, output.getvalue(), errors.getvalue()

    def test_actions_use_decoded_line_numbers_and_leave_inputs_untouched(self):
        message = message_with_headers()
        message.set_content("Buenas tardes.\n\nSofía revisará las actas mañana.", cte="base64")
        message.add_alternative("<p>Laura enviará las claves mañana.</p>", subtype="html")
        message.add_attachment("Luis entregará el registro mañana.", filename="separate.txt")
        original = message.as_bytes()
        self.source.write_bytes(original)
        self.database.write_bytes(b"unchanged")
        status, output, errors = self.command("--actions")
        self.assertEqual((status, errors), (0, ""))
        self.assertIn("Subject | Revisión de envío", output)
        self.assertIn("3 | Sofía revisará las actas mañana.", output)
        self.assertIn(f"Source {self.source} (body line 3)", output)
        self.assertIn("Deadline to confirm | mañana", output)
        self.assertEqual(output.count("Suggested task"), 1)
        self.assertNotIn("Laura", output)
        self.assertNotIn("Luis", output)
        self.assertEqual(self.source.read_bytes(), original)
        self.assertEqual(self.database.read_bytes(), b"unchanged")

    def test_body_rendering_removes_escape_characters_and_actions_are_optional(self):
        message = message_with_headers()
        message.set_content("\x1b[31mTexto con indicador.")
        self.source.write_bytes(message.as_bytes())
        with patch("src.assistant.__main__.extract_with_rules") as extract:
            status, output, errors = self.command()
        self.assertEqual((status, errors), (0, ""))
        self.assertIn("Texto con indicador.", output)
        self.assertNotIn("\x1b", output)
        self.assertFalse(self.database.exists())
        extract.assert_not_called()

    def test_html_only_actions_skip_the_extractor(self):
        message = message_with_headers()
        message.set_content("<p>Julia enviará el informe mañana.</p>", subtype="html")
        self.source.write_bytes(message.as_bytes())
        with patch("src.assistant.__main__.extract_with_rules") as extract:
            status, output, errors = self.command("--actions")
        self.assertEqual((status, errors), (0, ""))
        self.assertIn("Subject | Revisión de envío", output)
        self.assertIn("No eligible plain-text body", output)
        self.assertNotIn("Julia", output)
        extract.assert_not_called()


if __name__ == "__main__":
    unittest.main()
