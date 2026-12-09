"""Evaluate Gmail reply preview with synthetic transport and the installed CPU model."""

import base64
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from datetime import UTC, datetime
from email import policy
from email.parser import BytesParser
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from src.assistant.__main__ import main as assistant_main
from src.assistant.gmail import GMAIL_READ_SCOPE
from src.assistant.tasks import TaskStore


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "correo-borrador.eml"


def evaluate(directory: Path, content: bytes, *, expect_excerpt: bool) -> dict:
    database = directory / "tasks.sqlite3"
    with TaskStore.open(database, writable=True) as store:
        store.add("Synthetic task", datetime(2026, 12, 7, tzinfo=UTC))
    before = {path.name: path.read_bytes() for path in directory.iterdir()}
    message_id = "draft-fixture"
    encoded = base64.urlsafe_b64encode(content).decode("ascii")
    stdout, stderr = io.StringIO(), io.StringIO()

    with redirect_stdout(stdout), redirect_stderr(stderr), patch(
        "src.assistant.__main__.authorize_gmail", return_value="synthetic-token",
    ) as authorize, patch("src.assistant.gmail.http.client.HTTPSConnection") as connect:
        transport = connect.return_value
        response = transport.getresponse.return_value.__enter__.return_value
        response.status = 200
        response.read.return_value = json.dumps({"id": message_id, "raw": encoded}).encode("utf-8")
        started = perf_counter()
        status = assistant_main([
            "--reminder-db", str(database), "mail", "draft", "--gmail-id", message_id,
            "--client-config", str(directory / "unused-client.json"), "--instruction",
            "Confirma que recibí el archivo y pregunta cuál es el plazo para revisarlo.",
        ])
        elapsed = perf_counter() - started

    authorize.assert_called_once_with(directory / "unused-client.json", scope=GMAIL_READ_SCOPE)
    transport.request.assert_called_once()
    method, target = transport.request.call_args.args
    location = urlsplit(target)
    expected_request = (method == "GET" and location.path == f"/gmail/v1/users/me/messages/{message_id}"
                        and parse_qs(location.query) == {"format": ["raw"], "fields": ["id,raw"]})
    unchanged = {path.name: path.read_bytes() for path in directory.iterdir()} == before
    header, _, body = stdout.getvalue().partition("Draft for review\n")
    folded = body.casefold()
    expected_preview = ("Proposed recipient (Reply-To) | proyectos@example.invalid" in header
                        and "Subject | Re: Archivo del taller ficticio" in header
                        and ("recibí el archivo" in folded or "recibido el archivo" in folded)
                        and "plazo" in folded and "?" in folded)
    excerpt_displayed = "Email context was shortened" in header
    return {
        "passed": (status == 0 and expected_request and expected_preview and unchanged
                   and excerpt_displayed == expect_excerpt),
        "seconds": round(elapsed, 3), "gmail_requests": transport.request.call_count,
        "expected_request": expected_request, "test_directory_unchanged": unchanged,
        "excerpt_displayed": excerpt_displayed,
        "preview": stdout.getvalue().strip(), "error": stderr.getvalue().strip(),
    }


def main() -> None:
    content = EXAMPLE.read_bytes()
    long_message = BytesParser(policy=policy.default).parsebytes(content)
    extra = "Nota de referencia con texto adicional para el taller.\n" * 400
    long_message.set_content(long_message.get_content() + extra, cte="quoted-printable")
    with TemporaryDirectory() as directory:
        result = {
            "short": evaluate(Path(directory), content, expect_excerpt=False),
            "long": evaluate(Path(directory), long_message.as_bytes(), expect_excerpt=True),
        }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not all(case["passed"] for case in result.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
