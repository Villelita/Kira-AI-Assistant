"""Measure Spanish email summary excerpts against hand-labeled source spans."""

import json
import subprocess
import sys
from collections import Counter
from email.message import EmailMessage
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from src.assistant.mail_classification import active_mail_lines
from src.assistant.mail_summary import MAX_EXCERPTS, MAX_SUMMARY_CHARS, MailSummary, summarize_mail


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "mail_summary_es_v1.json"
EXAMPLE = ROOT / "examples" / "correo-resumen.eml"


def includes(summary: MailSummary, first: int, last: int) -> bool:
    return any(item.first_line <= first <= last <= item.last_line for item in summary.excerpts)


def evaluate(cases: list[dict], *, ranked: bool) -> dict:
    counts = Counter()
    missing_details = {}
    started = perf_counter()
    for case in cases:
        body = tuple(case["body"].splitlines())
        summary = summarize_mail(case["subject"], body, ranked=ranked)
        characters = sum(len(item.text) for item in summary.excerpts)
        if len(summary.excerpts) > MAX_EXCERPTS or characters > MAX_SUMMARY_CHARS:
            raise RuntimeError(f"{case['id']} exceeded the shared summary budget.")
        for item in summary.excerpts:
            if item.text != "\n".join(body[item.first_line - 1:item.last_line]):
                raise RuntimeError(f"{case['id']} returned text that did not match the source range.")
        counts["summary_characters"] += characters
        counts["body_characters"] += len("\n".join(text for _, text in active_mail_lines(body)))
        details = case["key_details"]
        missed = [span for span in details if not includes(summary, *span)]
        counts["detail_total"] += len(details)
        counts["detail_retained"] += len(details) - len(missed)
        if missed:
            missing_details[case["id"]] = missed
        for old, new in case.get("revisions", []):
            old_shown = includes(summary, old, old)
            new_shown = includes(summary, new, new)
            counts["revision_total"] += 1
            counts["revision_retained"] += new_shown
            counts["old_shown_without_context"] += old_shown and not (new_shown or old in summary.review_lines)
        for pair in case.get("competing_dates", []):
            counts["competing_pairs"] += 1
            counts["flagged_pairs"] += all(line in summary.review_lines for line in pair)
        counts["excluded_lines_shown"] += sum(
            includes(summary, line, line) for line in case.get("excluded_lines", [])
        )

    elapsed = (perf_counter() - started) * 1000
    return {
        "notes": len(cases),
        "key_details_retained": [counts["detail_retained"], counts["detail_total"]],
        "corrections_retained": [counts["revision_retained"], counts["revision_total"]],
        "superseded_without_context": counts["old_shown_without_context"],
        "competing_dates_flagged": [counts["flagged_pairs"], counts["competing_pairs"]],
        "excluded_lines_shown": counts["excluded_lines_shown"],
        "character_ratio": round(counts["summary_characters"] / counts["body_characters"], 4),
        "batch_ms": round(elapsed, 3),
        "missed_detail_spans": missing_details,
    }


def run_cli(database: Path, *arguments: str) -> str:
    result = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", "-m", "src.assistant", "--reminder-db", str(database), *arguments],
        cwd=ROOT, capture_output=True, encoding="utf-8", timeout=20,
    )
    if result.returncode:
        raise RuntimeError(result.stderr)
    return result.stdout


def check_cli() -> dict:
    with TemporaryDirectory() as temporary:
        directory = Path(temporary)
        database = directory / "synthetic.sqlite3"
        html = EmailMessage()
        html["Subject"] = "Aviso exclusivamente en HTML"
        html.set_content("<p>Texto HTML de prueba.</p>", subtype="html")
        html_path = directory / "html-only.eml"
        html_path.write_bytes(html.as_bytes())
        html_preview = run_cli(database, "mail", "summarize", str(html_path))
        if "No eligible plain-text body" not in html_preview or database.exists():
            raise RuntimeError("The HTML-only preview returned an unexpected result.")
        run_cli(database, "task", "add", "Tarea sintética")
        run_cli(database, "reminder", "add", "Aviso sintético", "--in", "1h")
        previous = database.read_bytes()
        source = EXAMPLE.read_bytes()
        started = perf_counter()
        preview = run_cli(database, "mail", "summarize", str(EXAMPLE))
        elapsed = (perf_counter() - started) * 1000
        expected = ("Review | Compare timing or changes at body lines 3, 5.",
                    "Body lines 5-6 | Corrección: la entrega queda para el viernes a las 15:00,",
                    "Body line 8 | ¿Puedes confirmar la recepción antes del jueves?")
        if any(fragment not in preview for fragment in expected):
            raise RuntimeError(f"The summary did not preserve expected evidence. {preview}")
        if EXAMPLE.read_bytes() != source or database.read_bytes() != previous:
            raise RuntimeError("The preview modified the selected message or task database.")
        return {"example_ms": round(elapsed, 1), "read_only": True, "html_only_status": True}


def main() -> None:
    cases = json.loads(FIXTURE.read_text(encoding="utf-8"))
    result = {
        "budget": {"excerpts": MAX_EXCERPTS, "characters": MAX_SUMMARY_CHARS},
        "first_excerpts": evaluate(cases, ranked=False),
        "ranked_excerpts": evaluate(cases, ranked=True),
        "cli": check_cli(),
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
