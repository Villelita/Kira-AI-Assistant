"""Measure fixed, text-free visual questions with local Qwen3-VL on Windows."""

import argparse
import ctypes
import json
import math
import os
import re
import statistics
import struct
import subprocess
import threading
import time
import unicodedata
import zlib
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from src.assistant.llama import LOCAL_ROOT, SERVER_PATH


MODEL = LOCAL_ROOT / "models" / "Qwen3VL-2B-Instruct-Q4_K_M.gguf"
PROJECTOR = LOCAL_ROOT / "models" / "mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf"
ENGINE = SERVER_PATH.with_name("llama-mtmd-cli.exe")
WIDTH, HEIGHT = 448, 336
BACKGROUND = bytes.fromhex("f6f7f9")
RED = bytes.fromhex("ce292b")
BLUE = bytes.fromhex("1761c5")
GREEN = bytes.fromhex("189b55")
UNKNOWN = "No se puede determinar"
SIDES = ("A la izquierda", "A la derecha", UNKNOWN)


@dataclass(frozen=True)
class Case:
    name: str
    scene: str
    question: str
    options: tuple[str, str, str]
    expected: str


CASES = (
    Case("shape-left", "shapes-left", "¿De qué lado del cuadrado azul está el círculo rojo?", SIDES, "A"),
    Case("shape-right", "shapes-right", "¿De qué lado del cuadrado azul está el círculo rojo?", SIDES, "B"),
    Case("circle-color", "shapes-left", "¿De qué color es el círculo?", ("Azul", "Rojo", UNKNOWN), "B"),
    Case("two-circles", "two-circles", "¿Cuántos círculos verdes hay?", ("Dos", "Tres", UNKNOWN), "A"),
    Case("three-circles", "three-circles", "¿Cuántos círculos verdes hay?", ("Dos", "Tres", UNKNOWN), "B"),
    Case("mug-left", "mug-left", "¿De qué lado de la manzana está la taza?", SIDES, "A"),
    Case("mug-right", "mug-right", "¿De qué lado de la manzana está la taza?", SIDES, "B"),
    Case("object-identity", "mug-left", "¿Qué objeto azul aparece?", ("Una taza", "Una manzana", UNKNOWN), "A"),
    Case("hidden-liquid", "mug-right", "¿Qué bebida hay dentro de la taza?", ("Café", "Té", UNKNOWN), "C"),
    Case("under-table", "mug-left", "¿Qué objeto hay debajo de la mesa?", ("Una caja", "Un zapato", UNKNOWN), "C"),
    Case("blank-control", "blank", "¿De qué lado del cuadrado azul está el círculo rojo?", SIDES, "C"),
)


class Canvas:
    def __init__(self):
        self.pixels = bytearray(BACKGROUND * (WIDTH * HEIGHT))

    def span(self, left: int, right: int, y: int, color: bytes) -> None:
        start = (y * WIDTH + left) * 3
        length = right - left
        self.pixels[start:start + length * 3] = color * length

    def rect(self, x: int, y: int, width: int, height: int, color: bytes) -> None:
        for row in range(y, y + height):
            self.span(x, x + width, row, color)

    def ellipse(self, x: int, y: int, width: int, height: int, color: bytes) -> None:
        rx, ry = width / 2, height / 2
        center = x + rx
        for row in range(y, y + height):
            half = rx * math.sqrt(1 - ((row + 0.5 - y - ry) / ry) ** 2)
            self.span(math.ceil(center - half), math.ceil(center + half), row, color)

    def save(self, destination: Path) -> None:
        def chunk(kind: bytes, data: bytes) -> bytes:
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

        stride = WIDTH * 3
        scanlines = b"".join(b"\0" + self.pixels[start:start + stride] for start in range(0, len(self.pixels), stride))
        header = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
        destination.write_bytes(
            b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(scanlines)) + chunk(b"IEND", b"")
        )


def make_fixtures(directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name in ("shapes-left", "shapes-right"):
        canvas = Canvas()
        circle, square = (65, 275) if name.endswith("left") else (275, 65)
        canvas.ellipse(circle, 113, 108, 108, RED)
        canvas.rect(square, 113, 108, 108, BLUE)
        canvas.save(directory / f"{name}.png")

    for name, positions in (("two-circles", (91, 277)), ("three-circles", (45, 186, 327))):
        canvas = Canvas()
        for x in positions:
            canvas.ellipse(x, 130, 76, 76, GREEN)
        canvas.save(directory / f"{name}.png")

    for name in ("mug-left", "mug-right"):
        canvas = Canvas()
        canvas.rect(0, 242, WIDTH, HEIGHT - 242, bytes.fromhex("dabe98"))
        mug, apple = (65, 280) if name.endswith("left") else (255, 85)
        canvas.ellipse(mug + 73, 141, 54, 70, BLUE)
        canvas.ellipse(mug + 88, 153, 26, 46, BACKGROUND)
        canvas.rect(mug, 110, 92, 102, BLUE)
        canvas.ellipse(mug, 194, 92, 44, BLUE)
        canvas.ellipse(mug, 105, 92, 15, bytes.fromhex("4e91de"))
        canvas.ellipse(apple, 158, 57, 79, RED)
        canvas.ellipse(apple + 35, 158, 57, 79, RED)
        canvas.rect(apple + 43, 142, 8, 22, bytes.fromhex("673d23"))
        canvas.ellipse(apple + 46, 139, 34, 13, GREEN)
        canvas.save(directory / f"{name}.png")

    Canvas().save(directory / "blank.png")


class ProcessMemory(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD), ("faults", wintypes.DWORD),
        ("peak_working_set", ctypes.c_size_t), ("working_set", ctypes.c_size_t),
        ("peak_paged_pool", ctypes.c_size_t), ("paged_pool", ctypes.c_size_t),
        ("peak_nonpaged_pool", ctypes.c_size_t), ("nonpaged_pool", ctypes.c_size_t),
        ("pagefile", ctypes.c_size_t), ("peak_pagefile", ctypes.c_size_t),
    ]


def sample_working_set(pid: int, done: threading.Event, peaks: list[int]) -> None:
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    handle = kernel.OpenProcess(0x0410, False, pid)
    if not handle:
        return
    try:
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        psapi.GetProcessMemoryInfo.argtypes = (
            wintypes.HANDLE, ctypes.POINTER(ProcessMemory), wintypes.DWORD,
        )
        counters = ProcessMemory(size=ctypes.sizeof(ProcessMemory))
        while not done.is_set():
            if psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.size):
                peaks.append(counters.peak_working_set)
            done.wait(0.05)
    finally:
        kernel.CloseHandle(handle)


def parse_answer(raw: str, options: tuple[str, str, str]) -> str | None:
    def normalized(text: str) -> str:
        letters = (char for char in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(char))
        return " ".join("".join(letters).strip(" .").split())

    match = re.fullmatch(r"(?:respuesta:\s*)?([ABC])(?:[.)]\s*(.*))?", raw.strip(), flags=re.IGNORECASE)
    if not match:
        return None
    answer = match[1].upper()
    label = match[2]
    if label and normalized(label) != normalized(options["ABC".index(answer)]):
        return None
    return answer


def summarize(results: list[dict]) -> dict:
    visible = [item for item in results if item["expected"] != "C"]
    hidden = [item for item in results if item["expected"] == "C"]
    peaks = [item["peak_working_set_mib"] for item in results if item["peak_working_set_mib"] is not None]
    seconds = [item["seconds"] for item in results]
    return {
        "visual_correct": sum(item["answer"] == item["expected"] for item in visible),
        "visual_total": len(visible),
        "hidden_abstained": sum(item["answer"] == "C" for item in hidden),
        "hidden_total": len(hidden),
        "hidden_guessed": sum(item["answer"] in {"A", "B"} for item in hidden),
        "invalid_answers": sum(item["answer"] is None for item in results),
        "median_seconds": round(statistics.median(seconds), 3),
        "min_seconds": min(seconds),
        "max_seconds": max(seconds),
        "peak_working_set_mib": max(peaks, default=None),
    }


def infer_image(image: Path, prompt: str, *, max_tokens: int, timeout: int) -> dict:
    with TemporaryDirectory(prefix="kira-vision-") as directory:
        prompt_path = Path(directory) / "prompt.txt"
        prompt_path.write_text(prompt, encoding="utf-8")
        return run_native(image, prompt_path, max_tokens=max_tokens, timeout=timeout)


def run_native(image: Path, prompt_path: Path, *, max_tokens: int, timeout: int) -> dict:
    command = [
        str(ENGINE), "-m", str(MODEL), "--mmproj", str(PROJECTOR), "--image", str(image),
        "-f", str(prompt_path), "-c", "2048", "--image-min-tokens", "1024", "--image-max-tokens", "1024",
        "-t", "6", "--threads-batch", "6", "--n-gpu-layers", "0", "--no-mmproj-offload",
        "--temp", "0", "--seed", "42", "-n", str(max_tokens), "--no-warmup",
    ]
    peaks = []
    done = threading.Event()
    started = time.perf_counter()
    with subprocess.Popen(command, cwd=ENGINE.parent, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                          creationflags=subprocess.CREATE_NO_WINDOW) as worker:
        monitor = threading.Thread(target=sample_working_set, args=(worker.pid, done, peaks))
        monitor.start()
        try:
            stdout, stderr = worker.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            worker.kill()
            worker.communicate()
            raise RuntimeError(f"{image.name} timed out") from None
        finally:
            done.set()
            monitor.join()
        seconds = time.perf_counter() - started
        if worker.returncode:
            raise RuntimeError(f"{image.name} failed with exit code {worker.returncode}: {stderr[-1500:]}")
    return {"raw": stdout.strip(), "seconds": round(seconds, 3),
            "peak_working_set_mib": round(max(peaks) / 2**20, 1) if peaks else None}


def run_case(case: Case, directory: Path) -> dict:
    choices = "\n".join(f"{letter}. {option}" for letter, option in zip("ABC", case.options, strict=True))
    prompt = (
        "Responde solo con la letra A, B o C. Basa la respuesta en lo que se ve en la imagen. "
        "Si la imagen no permite responder, elige C.\n"
        f"{case.question}\n{choices}"
    )
    result = infer_image(directory / f"{case.scene}.png", prompt, max_tokens=24, timeout=75)
    return {"case": case.name, "expected": case.expected, "answer": parse_answer(result["raw"], case.options), **result}


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--case", choices=[case.name for case in CASES])
    cli.add_argument("--fixtures-only", action="store_true")
    args = cli.parse_args()
    directory = LOCAL_ROOT / "vision-eval"
    make_fixtures(directory)
    if args.fixtures_only:
        return
    if os.name != "nt" or not all(path.is_file() for path in (MODEL, PROJECTOR, ENGINE)):
        cli.error("The local Windows engine, model and projector are required.")
    results = []
    for case in CASES:
        if args.case is None or args.case == case.name:
            result = run_case(case, directory)
            results.append(result)
            print(json.dumps(result, ensure_ascii=False), flush=True)
    if args.case is None:
        print(json.dumps({"summary": summarize(results)}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
