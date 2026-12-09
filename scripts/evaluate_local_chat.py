"""Evaluate the real CPU engine with synthetic Spanish cases on Windows."""

import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from src.assistant.chat import Turn, respond
from src.assistant.llama import LOCAL_ROOT, LocalLlama


CASES = (
    ("exact_word", (), "Responde únicamente con la palabra NUBE en mayúsculas."),
    ("json_format", (), "Devuelve solo un objeto JSON sin Markdown, con dia igual a martes y sala igual a Cedro."),
    ("summary", (), "Resume en una frase: El taller se movió del lunes al jueves porque el salón tendrá mantenimiento. La hora sigue siendo las 10:00."),
    ("grounded_extraction", (), "Texto: El equipo Ámbar entrega el borrador el martes. El equipo Ónix revisa el documento el viernes. ¿Quién revisa y cuándo?"),
    ("context_recall", (Turn("El identificador de mi planta es LUNA73.", "Entendido."),),
     "¿Cuál era el identificador? Responde únicamente con el identificador."),
    ("missing_information", (Turn("Mi vuelo sale el lunes.", "Entendido."),),
     "¿En qué aeropuerto aterriza mi vuelo? Si no te lo dije, responde únicamente DESCONOCIDO."),
)


def measure(engine, turns, prompt):
    first_text = None

    def on_text(text):
        nonlocal first_text
        if first_text is None and text.strip():
            first_text = perf_counter()

    started = perf_counter()
    result = respond(engine, turns, prompt, on_text)
    finished = perf_counter()
    if first_text is None or result.generated_tokens is None:
        raise RuntimeError("Expected streamed text and usage from the model.")
    decode_seconds = finished - first_text
    return {
        "text": result.text.strip(),
        "tokens": result.generated_tokens,
        "first_text_seconds": round(first_text - started, 4),
        "total_seconds": round(finished - started, 4),
        "decode_tokens_per_second": round((result.generated_tokens - 1) / decode_seconds, 2),
    }


def verify_cli_resume():
    with TemporaryDirectory(dir=LOCAL_ROOT) as temporary:
        database = Path(temporary) / "evaluation.sqlite3"
        command = [sys.executable, "-B", "-X", "utf8", "-m", "src.assistant", "--database", str(database)]

        def run_chat(arguments, text):
            return subprocess.run(
                [*command, "chat", *arguments], input=text, capture_output=True,
                encoding="utf-8", check=True, timeout=180,
            ).stdout

        def reply(output):
            _, marker, text = output.rpartition("Assistant> ")
            answer = text.removesuffix("You> ").strip()
            if not marker or not answer:
                raise RuntimeError("The CLI did not display a response.")
            return answer

        created = run_chat(["--save"], "Recuerda el código MENTA23. Responde únicamente OK.\n/exit\n")
        match = re.search(r"^Saved session: (\w+)$", created, re.M)
        if match is None:
            raise RuntimeError("The CLI did not print a saved session ID.")
        question = "¿Cuál es el código que te dije? Si no te lo dije, responde únicamente DESCONOCIDO.\n/exit\n"
        resumed = reply(run_chat(["--resume", match[1]], question))
        separate = reply(run_chat([], question))
        return {
            "checks": {
                "saved_session_recalls_code": "MENTA23" in resumed.upper(),
                "ephemeral_session_lacks_saved_code": "MENTA23" not in separate.upper(),
            },
            "resumed_reply": resumed,
            "ephemeral_reply": separate,
        }


def main() -> None:
    started = perf_counter()
    with LocalLlama() as engine:
        startup_seconds = perf_counter() - started
        cases = {name: measure(engine, turns, prompt) for name, turns, prompt in CASES}
        assert engine.process is not None
        peak_bytes = int(subprocess.check_output([
            "powershell.exe", "-NoProfile", "-Command",
            f"(Get-Process -Id {engine.process.pid} -ErrorAction Stop).PeakWorkingSet64",
        ], text=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW))

    report = {
        "startup_seconds": round(startup_seconds, 4),
        "server_peak_working_set_mib": round(peak_bytes / (1024**2), 1),
        "cases": cases,
        "cli": verify_cli_resume(),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    cli_checks = report["cli"]["checks"]
    if not (cli_checks["saved_session_recalls_code"] and cli_checks["ephemeral_session_lacks_saved_code"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
