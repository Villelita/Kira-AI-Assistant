"""Check local email inspection through the real CLI with synthetic messages."""

import json
import subprocess
import sys
from email import policy
from email.message import EmailMessage
from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from src.assistant.mail import MAX_EMAIL_BYTES


ROOT = Path(__file__).resolve().parents[1]


def run_cli(database: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-B", "-X", "utf8", "-m", "src.assistant", "--reminder-db", str(database), *arguments],
        cwd=ROOT, capture_output=True, encoding="utf-8", timeout=20,
    )


def make_email(subject: str) -> EmailMessage:
    email = EmailMessage(policy=policy.SMTP)
    email["Subject"] = subject
    email["From"] = "Coordinación <coord@example.invalid>"
    email["To"] = "Equipo de prueba <team@example.invalid>"
    return email


def digest(path: Path) -> str:
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def check_message(
    database: Path, source: Path, *, expected: tuple[str, ...],
    excluded: tuple[str, ...] = (), suggestions: int = 0, exit_code: int = 0,
) -> dict:
    before = digest(source)
    started = perf_counter()
    result = run_cli(database, "mail", "inspect", str(source), "--actions")
    elapsed = perf_counter() - started
    output = result.stdout + result.stderr
    if (result.returncode != exit_code
            or any(fragment not in output for fragment in expected)
            or any(fragment in output for fragment in excluded)
            or output.count("Suggested task") != suggestions):
        raise RuntimeError(f"{source.name}: unexpected CLI result. {output}")
    if before != digest(source):
        raise RuntimeError(f"{source.name}: inspection modified the input message.")
    return {"exit_code": result.returncode, "suggestions": suggestions, "elapsed_ms": round(elapsed * 1000, 1)}


def evaluate(directory: Path) -> dict:
    database = directory / "synthetic.sqlite3"
    fixture = ROOT / "examples" / "correo-taller.eml"
    quoted_printable = check_message(
        database, fixture, suggestions=1,
        expected=("Subject | Confirmación del taller ficticio", "Owner | Inés", "(body line 3)",
                  "Deadline to confirm | mañana"),
    )
    if database.exists():
        raise RuntimeError("Inspecting a message created a task database.")
    run_cli(database, "task", "add", "Tarea sintética").check_returncode()
    run_cli(database, "reminder", "add", "Aviso sintético", "--in", "1h").check_returncode()
    original_database = digest(database)

    multipart = make_email("Actualización de logística")
    multipart.set_content("Buen día.\n\nLucía compartirá el índice mañana.",
                          charset="iso-8859-1", cte="quoted-printable")
    multipart.add_alternative(
        '<p>Felipe enviará el registro mañana.</p><img src="https://assets.example.invalid/pixel.png">',
        subtype="html",
    )
    multipart.add_attachment("Alicia enviará las actas el viernes.", filename="actas.txt")
    forwarded = make_email("Reenvío adjunto")
    forwarded.set_content("Iván revisará el material mañana.")
    multipart.add_attachment(forwarded, filename="forward.eml")
    file = directory / "multipart.eml"
    file.write_bytes(multipart.as_bytes())
    multipart_result = check_message(
        database, file, suggestions=1,
        expected=("Subject | Actualización de logística", "Owner | Lucía", "(body line 3)"),
        excluded=("Felipe", "Alicia", "Iván", "pixel.png", "Reenvío adjunto"),
    )

    file = directory / "base64.eml"
    base64 = make_email("Confirmación de horarios")
    base64.set_content("Marco confirmará los horarios este jueves.", cte="base64")
    file.write_bytes(base64.as_bytes())
    base64_result = check_message(
        database, file, suggestions=1, expected=("1 | Marco confirmará los horarios este jueves.",
                                                 "(body line 1)", "Deadline to confirm | este jueves"),
    )

    file = directory / "html-only.eml"
    html = make_email("Aviso en HTML")
    html.set_content("<p>María enviará los planos mañana.</p>", subtype="html")
    file.write_bytes(html.as_bytes())
    html_result = check_message(
        database, file, expected=("Subject | Aviso en HTML", "No eligible plain-text body"), excluded=("María",),
    )

    file = directory / "bad-encoding.eml"
    file.write_bytes(b"Subject: Body unreadable\r\nContent-Type: text/plain; charset=utf-8\r\n"
                     b"Content-Transfer-Encoding: base64\r\n\r\n%%%%")
    bad_encoding = check_message(
        database, file, expected=("Subject | Body unreadable", "could not be decoded"), excluded=("%%%%",),
    )

    file = directory / "bad-structure.eml"
    file.write_bytes(b"Subject: Broken multipart\r\nContent-Type: multipart/mixed\r\n\r\nMissing boundary.")
    bad_structure = check_message(database, file, expected=("MIME structure",), exit_code=1)

    file = directory / "oversized.eml"
    with file.open("wb") as large_email:
        large_email.truncate(MAX_EMAIL_BYTES + 1)
    oversized = check_message(database, file, expected=("exceeds the 16 MiB inspection limit",), exit_code=1)
    if digest(database) != original_database:
        raise RuntimeError("Inspecting the messages modified the task and reminder database.")

    return {
        "python": sys.version.split()[0],
        "cases": {
            "quoted_printable": quoted_printable,
            "multipart": multipart_result,
            "base64": base64_result,
            "html_only": html_result,
            "bad_encoding": bad_encoding,
            "bad_structure": bad_structure,
            "oversized": oversized,
        },
        "email_inputs_unchanged": True,
        "database_unchanged": True,
    }


def main() -> None:
    with TemporaryDirectory() as directory:
        result = evaluate(Path(directory))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
