"""Compare local commitment extraction against a fixed Spanish test set."""

import json
import re
import statistics
import subprocess
import sys
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from src.assistant.chat import InferenceError
from src.assistant.commitments import Extraction, ExtractionError, extract_with_model, extract_with_rules


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "commitments_es_v1.json"
EXAMPLE = ROOT / "examples" / "compromisos.md"


def _ratio(count: int, total: int) -> float | None:
    return round(count / total, 4) if total else None


def evaluate(extract: Callable[[tuple[str, ...]], Extraction], cases: list[dict]) -> dict:
    counts = Counter()
    elapsed = []
    mismatches = {}
    for case in cases:
        started = perf_counter()
        try:
            result = extract(tuple(case["note"].splitlines()))
        except (ExtractionError, InferenceError, OSError) as error:
            result = Extraction(())
            counts["errors"] += 1
            mismatches[case["id"]] = {"error": str(error)}
        elapsed.append(perf_counter() - started)
        counts["rejected"] += result.rejected
        counts["omitted_fields"] += result.omitted_fields
        expected = {item["line"]: item for item in case["tasks"]}
        missed = set(expected)
        extras = []
        field_errors = []
        for candidate in result.candidates:
            gold = expected.get(candidate.line)
            words = re.findall(r"[^\W_]+", candidate.action.casefold())
            if candidate.line not in missed or gold["anchor"].casefold() not in words:
                extras.append(f"{candidate.line}: {candidate.action}")
                counts["false_positive"] += 1
                continue
            missed.remove(candidate.line)
            counts["true_positive"] += 1
            for field in ("owner", "deadline"):
                actual = getattr(candidate, field)
                if actual == gold[field]:
                    counts[f"{field}_correct"] += 1
                else:
                    field_errors.append({"line": candidate.line, "field": field, "actual": actual,
                                         "expected": gold[field]})
        counts["false_negative"] += len(missed)
        if not expected and result.candidates:
            counts["negative_notes_with_predictions"] += 1
        if extras or missed or field_errors:
            mismatches.setdefault(case["id"], {}).update(
                extra=extras, missed_lines=sorted(missed), field_errors=field_errors,
            )

    tp, fp, fn = (counts[key] for key in ("true_positive", "false_positive", "false_negative"))
    return {
        "notes": len(cases),
        "expected_tasks": tp + fn,
        "true_positive": tp,
        "false_positive": fp,
        "false_negative": fn,
        "precision": _ratio(tp, tp + fp),
        "recall": _ratio(tp, tp + fn),
        "f1": _ratio(2 * tp, 2 * tp + fp + fn),
        "owner_correct_on_matches": [counts["owner_correct"], tp],
        "deadline_correct_on_matches": [counts["deadline_correct"], tp],
        "negative_notes_with_predictions": counts["negative_notes_with_predictions"],
        "rejected_candidates": counts["rejected"],
        "omitted_fields": counts["omitted_fields"],
        "failed_notes": counts["errors"],
        "median_seconds_per_note": round(statistics.median(elapsed), 4),
        "mismatches": mismatches,
    }


def run_cli(database: Path, *arguments: str) -> str:
    result = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", "-m", "src.assistant", "--reminder-db", str(database), *arguments],
        cwd=ROOT, capture_output=True, encoding="utf-8", timeout=55,
    )
    if result.returncode:
        raise RuntimeError(result.stderr)
    return result.stdout


def check_cli() -> dict:
    with TemporaryDirectory() as directory:
        path = Path(directory)
        database = path / "tasks.sqlite3"
        empty_preview = run_cli(database, "task", "extract", str(EXAMPLE))
        if database.exists() or "Deadline to confirm | mañana" not in empty_preview:
            raise RuntimeError("The rules preview did not leave the unused database untouched.")
        run_cli(database, "task", "add", "Tarea preexistente")
        run_cli(database, "reminder", "add", "Aviso preexistente", "--in", "1h")
        before = database.read_bytes()

        started = perf_counter()
        preview = run_cli(database, "task", "extract", str(EXAMPLE), "--mode", "model")
        elapsed = perf_counter() - started
        if "Suggested task | Enviar la lista de materiales" not in preview or f"{EXAMPLE}:3" not in preview:
            raise RuntimeError(f"The model did not preview the expected synthetic task. {preview}")
        if "Deadline to confirm | mañana" not in preview:
            raise RuntimeError("The preview did not preserve the relative deadline.")
        if before != database.read_bytes():
            raise RuntimeError("Extraction modified the task and reminder database.")

        saved = run_cli(database, "task", "add", "Enviar la lista de materiales")
        if not saved.startswith("Created: ") or "Enviar la lista de materiales" not in run_cli(database, "task", "list"):
            raise RuntimeError("The reviewed candidate was not saved through the explicit task command.")
        return {"model_preview_seconds": round(elapsed, 3), "database_unchanged": True, "manual_save": True}


def main() -> None:
    notes = json.loads(FIXTURE.read_text(encoding="utf-8"))
    cli = check_cli()
    rules = evaluate(extract_with_rules, notes)
    print(f"Evaluating the local model on {len(notes)} held-out notes...", file=sys.stderr, flush=True)
    model = evaluate(extract_with_model, notes)
    print(json.dumps({"cli": cli, "rules": rules, "model": model}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
