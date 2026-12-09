"""Compare lexical and semantic retrieval on fixed synthetic Spanish cases."""

import json
import statistics
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from scripts.evaluate_lexical_retrieval import CASES, DOCUMENTS, Case
from src.assistant.document_answers import answer_from_passages
from src.assistant.embeddings import MODEL_KEY, LocalEmbeddings
from src.assistant.knowledge import KnowledgeIndex, Passage
from src.assistant.llama import LOCAL_ROOT, LocalLlama
from src.assistant.semantic import build_embeddings, rank_passages


ADDITIONAL_DOCUMENTS = {
    "recepcion.md": (
        "# Recepción de paquetería\n\n"
        "La entrega de paquetes en el turno nocturno se cierra a las 21:30.\n\n"
        "Las baterías de los equipos móviles se recargan en el armario Violeta.\n"
    ),
    "archivo.txt": (
        "# Archivo de contratos\n\n"
        "Los contratos con firma se conservan durante cinco años antes de su revisión.\n\n"
        "La cuenta de Inés Quiroz usa una llave física.\n"
    ),
    "ordenes.txt": (
        "# Órdenes de inventario\n\n"
        "La orden ZX-614 está concluida. La responsable es Nuria.\n\n"
        "La orden ZX-641 está pendiente. El responsable es Mario.\n"
    ),
}

ADDITIONAL_CASES = (
    Case("night_paraphrase", "¿Hasta qué hora reciben envíos por la noche?", ("recepcion.md", 3), "21:30"),
    Case("retention_paraphrase", "¿Por cuánto tiempo se guardan los acuerdos rubricados?", ("archivo.txt", 3), "cinco años"),
    Case("battery_location", "¿En qué sitio puedo cargar las baterías portátiles?", ("recepcion.md", 5), "armario Violeta"),
    Case("exact_ticket_owner", "¿Quién es responsable de la orden ZX-614?", ("ordenes.txt", 3), "Nuria"),
    Case("unaccented_account", "¿Qué método de autenticación usa Ines Quiroz?", ("archivo.txt", 5), "llave física"),
    Case("exact_ticket_status", "¿Cuál es el estado de la orden ZX-641?", ("ordenes.txt", 5), "pendiente"),
    Case("missing_owner_phone", "¿Cuál es el teléfono de Nuria?", None),
    Case("missing_close_date", "¿Qué día se cerró la orden ZX-614?", None),
)


def run_cli(database: Path, *arguments: str) -> str:
    command = [sys.executable, "-B", "-X", "utf8", "-m", "src.assistant", "--knowledge-db", str(database)]
    result = subprocess.run(
        [*command, *arguments], capture_output=True, encoding="utf-8", timeout=180,
    )
    if result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    return result.stdout.strip()


def locate(passage: Passage) -> str:
    return f"{passage.source.name}:{passage.first_line}-{passage.last_line}"


def make_index(root: Path, documents: dict[str, str]) -> Path:
    root.mkdir()
    database = root / "evaluation.sqlite3"
    paths = []
    for name, content in documents.items():
        path = root / name
        path.write_text(content, encoding="utf-8")
        paths.append(str(path))
    run_cli(database, "index", "add", *paths)
    return database


def measure_retrieval(index: KnowledgeIndex, encoder: LocalEmbeddings, case: Case):
    started = perf_counter()
    lexical = index.search(case.question)
    lexical_done = perf_counter()
    query = encoder.query(case.question)
    encoded = perf_counter()
    semantic = rank_passages(index, query)
    ranked = perf_counter()
    return (
        (lexical, {"retrieval_ms": round((lexical_done - started) * 1000, 3)}),
        (semantic, {
            "encode_ms": round((encoded - lexical_done) * 1000, 3),
            "rank_ms": round((ranked - encoded) * 1000, 3),
            "retrieval_ms": round((ranked - lexical_done) * 1000, 3),
        }),
    )


def measure_answer(engine: LocalLlama, case: Case, passages: list[Passage], timings: dict) -> dict:
    hit = None
    if case.expected is not None:
        filename, line = case.expected
        hit = any(item.source.name == filename and item.first_line <= line <= item.last_line for item in passages)
    started = perf_counter()
    answer = answer_from_passages(engine, case.question, passages)
    return {
        "hit_at_3": hit,
        "expected_fact": case.expected_fact,
        "retrieved": [locate(passage) for passage in passages],
        "status": answer.status,
        "text": answer.text,
        "citations": [locate(citation.passage) for citation in answer.citations],
        **timings,
        "answer_ms": round((perf_counter() - started) * 1000, 3),
    }


def summarize(results: dict[str, dict]) -> dict:
    answerable = [record for record in results.values() if record["hit_at_3"] is not None]
    unanswerable = [record for record in results.values() if record["hit_at_3"] is None]
    timings = {
        f"median_{metric}": round(statistics.median(record[metric] for record in results.values()), 3)
        for metric in ("retrieval_ms", "encode_ms", "rank_ms")
        if all(metric in record for record in results.values())
    }
    return {
        "hit_at_3": [sum(record["hit_at_3"] for record in answerable), len(answerable)],
        "unanswerable": {
            status: sum(record["status"] == status for record in unanswerable)
            for status in ("insufficient", "excerpts", "answer")
        },
        "median_answer_ms_with_matches": round(statistics.median(
            record["answer_ms"] for record in results.values() if record["retrieved"]
        ), 3),
        **timings,
    }


def main() -> None:
    with TemporaryDirectory(dir=LOCAL_ROOT) as temporary:
        root = Path(temporary)
        baseline = make_index(root / "original", DOCUMENTS)
        extended = make_index(root / "additional", {**DOCUMENTS, **ADDITIONAL_DOCUMENTS})
        suites = (("original", baseline, CASES), ("additional", extended, ADDITIONAL_CASES))

        started = perf_counter()
        with LocalEmbeddings() as encoder:
            startup_seconds = perf_counter() - started
            retrieved = {}
            build = {}
            for name, database, cases in suites:
                with KnowledgeIndex.open(database) as index:
                    build_started = perf_counter()
                    written = build_embeddings(index, encoder)
                    build[name] = {"passages": written, "seconds": round(perf_counter() - build_started, 3)}
                    assert (written, written) == index.embedding_coverage(MODEL_KEY)
                    retrieved[name] = {case.name: measure_retrieval(index, encoder, case) for case in cases}
            assert encoder.process is not None
            peak_bytes = int(subprocess.check_output([
                "powershell.exe", "-NoProfile", "-Command",
                f"(Get-Process -Id {encoder.process.pid} -ErrorAction Stop).PeakWorkingSet64",
            ], text=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW))

        results = {}
        with LocalLlama() as engine:
            for name, _, cases in suites:
                print(f"Evaluating answers on the {name} suite...", file=sys.stderr, flush=True)
                results[name] = {}
                for position, mode in enumerate(("lexical", "semantic")):
                    outcomes = {
                        case.name: measure_answer(engine, case, *retrieved[name][case.name][position])
                        for case in cases
                    }
                    results[name][mode] = {"summary": summarize(outcomes), "cases": outcomes}

        question = "¿Qué día y a qué hora se realiza el respaldo?"
        found = run_cli(baseline, "search", "--mode", "semantic", question)
        answer = run_cli(baseline, "ask", "--mode", "semantic", question)
        cli_text, _, cli_sources = answer.partition("Fuentes:")
        cli_text = cli_text.strip()
        cli_verified = (
            "resguardo.md:3-3" in found and "resguardo.md:3-3" in cli_sources
            and "viernes" in cli_text.casefold() and "18:00" in cli_text
        )
        report = {
            "encoder_startup_seconds": round(startup_seconds, 4),
            "encoder_peak_working_set_mib": round(peak_bytes / (1024**2), 1),
            "build": build,
            "results": results,
            "cli": {
                "verified": cli_verified, "text": cli_text,
                "citations": cli_sources.strip().replace(str(baseline.parent) + "\\", ""),
            },
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if not cli_verified:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
