"""Portable llama.cpp process and loopback streaming client."""

import http.client
import json
import os
import secrets
import socket
import subprocess
from codecs import getincrementaldecoder
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, ExitStack, contextmanager
from io import BufferedReader
from pathlib import Path
from queue import Empty, Queue
from tempfile import TemporaryDirectory, TemporaryFile
from threading import Event, Thread
from time import monotonic, sleep
from typing import Any, Self

from .chat import CONTEXT_TOKENS, Completion, GenerationCancelled, InferenceError, InferenceUnavailable, Message


PROJECT_ROOT = Path(__file__).resolve().parents[2]
LOCAL_ROOT = PROJECT_ROOT / ".local"
SERVER_PATH = LOCAL_ROOT / "llama.cpp" / "b13045" / "llama-server.exe"
MODEL_PATH = LOCAL_ROOT / "models" / "qwen2.5-1.5b-instruct-q4_k_m.gguf"
MODEL_ALIAS = "local-assistant"
THREADS = 6
GENERATION_SEED = 42
LOOPBACK = "127.0.0.1"


def structured_prompt_byte_limit(max_tokens: int) -> int:
    # The pinned byte-level tokenizer permits a conservative byte bound with room for special tokens.
    return CONTEXT_TOKENS - max_tokens - 8


def complete_structured(prompt: str, schema: dict[str, Any], max_tokens: int) -> str:
    """Run a single Qwen ChatML prompt through the installed CPU executable."""
    executable = SERVER_PATH.with_name("llama-completion.exe")
    if not executable.is_file() or not MODEL_PATH.is_file():
        raise InferenceError("Run scripts/setup-llama.ps1 to prepare the local engine and model.")

    if len(prompt.encode("utf-8")) > structured_prompt_byte_limit(max_tokens):
        raise InferenceError("The input exceeds the local model context budget. Use a shorter excerpt.")

    with TemporaryDirectory(prefix="assistant-prompt-") as directory:
        prompt_path = Path(directory) / "prompt.txt"
        schema_path = Path(directory) / "schema.json"
        prompt_path.write_bytes(prompt.encode("utf-8"))
        schema_path.write_text(json.dumps(schema, ensure_ascii=False), encoding="utf-8")
        environment = {key: value for key, value in os.environ.items() if not key.upper().startswith("LLAMA_")}
        try:
            result = subprocess.run(
                [
                    str(executable), "--model", str(MODEL_PATH), "--file", str(prompt_path),
                    "--json-schema-file", str(schema_path), "--n-predict", str(max_tokens),
                    "--ctx-size", str(CONTEXT_TOKENS), "--threads", str(THREADS),
                    "--threads-batch", str(THREADS), "--n-gpu-layers", "0",
                    "--temp", "0", "--seed", str(GENERATION_SEED), "--no-display-prompt",
                    "--no-conversation", "--no-escape", "--no-context-shift",
                ],
                cwd=executable.parent, env=environment, capture_output=True, stdin=subprocess.DEVNULL,
                timeout=45, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
        except subprocess.TimeoutExpired as error:
            raise InferenceError("The local model timed out.") from error
    if result.returncode:
        raise InferenceError(f"The local model exited with status {result.returncode}.")
    try:
        return result.stdout.decode("utf-8").strip().removesuffix("[end of text]").strip()
    except UnicodeDecodeError as error:
        raise InferenceError("The local model returned invalid UTF-8.") from error


def _free_port() -> int:
    with socket.socket() as listener:
        listener.bind((LOOPBACK, 0))
        return listener.getsockname()[1]


def _json_object(payload: bytes) -> dict[str, Any]:
    try:
        value = json.loads(payload)
    except (ValueError, UnicodeError) as error:
        raise InferenceError("The local engine sent invalid JSON.") from error
    if not isinstance(value, dict) or "error" in value:
        raise InferenceError("The local engine sent an error or an unexpected response.")
    return value


def _stream_events(response: http.client.HTTPResponse) -> Iterator[bytes]:
    data: list[bytes] = []
    for line in response:
        line = line.rstrip(b"\r\n")
        if line.startswith(b"data:"):
            data.append(line[5:].removeprefix(b" "))
        elif not line and data:
            yield b"\n".join(data)
            data.clear()


class LlamaServer(AbstractContextManager["LlamaServer"]):
    def __init__(self, model_path: Path, alias: str, options: tuple[str, ...], setup_hint: str) -> None:
        self.model_path = model_path
        self.alias = alias
        self.options = options
        self.setup_hint = setup_hint
        self.process: subprocess.Popen[bytes] | None = None
        self._port = 0
        self._key = secrets.token_urlsafe(32)

    def __enter__(self) -> Self:
        if not SERVER_PATH.is_file() or not self.model_path.is_file():
            raise InferenceUnavailable(self.setup_hint)
        self._port = _free_port()
        child_env = {
            key: value for key, value in os.environ.items() if not key.upper().startswith("LLAMA_")
        }
        child_env["LLAMA_API_KEY"] = self._key
        try:
            self.process = subprocess.Popen(
                [
                    str(SERVER_PATH), "--model", str(self.model_path), "--alias", self.alias,
                    "--host", LOOPBACK, "--port", str(self._port),
                    "--parallel", "1",
                    "--threads", str(THREADS), "--threads-batch", str(THREADS),
                    "--n-gpu-layers", "0", "--no-context-shift", "--no-cache-prompt",
                    "--no-webui", "--no-agent", *self.options,
                ],
                cwd=SERVER_PATH.parent,
                env=child_env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
        except OSError as error:
            raise InferenceError(f"Could not launch llama-server: {error}") from error

        try:
            self._wait_until_ready()
        except BaseException:
            self._stop()
            raise
        return self

    def __exit__(self, *exc_info: object) -> None:
        self._stop()

    def _wait_until_ready(self) -> None:
        assert self.process is not None
        deadline = monotonic() + 120
        while monotonic() < deadline:
            if self.process.poll() is not None:
                raise InferenceError(f"llama-server exited during startup ({self.process.returncode}).")
            try:
                with self._request("/health", timeout=0.5) as response:
                    response.read()
                with self._request("/v1/models", timeout=1) as response:
                    models = _json_object(response.read()).get("data", [])
                if any(model.get("id") == self.alias for model in models):
                    return
            except InferenceError:
                pass
            sleep(0.1)
        raise InferenceError("The local model was not ready within 120 seconds.")

    def _stop(self) -> None:
        if self.process is None or self.process.poll() is not None:
            return
        self.process.terminate()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()

    @contextmanager
    def _request(
        self, path: str, payload: dict[str, Any] | None = None, *, timeout: float = 60
    ) -> Iterator[http.client.HTTPResponse]:
        connection = http.client.HTTPConnection(LOOPBACK, self._port, timeout=timeout)
        headers = {"Authorization": f"Bearer {self._key}"}
        method = "GET" if payload is None else "POST"
        body = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        try:
            connection.request(method, path, body, headers)
            with connection.getresponse() as response:
                if response.status != 200:
                    raise InferenceError(f"The local engine returned HTTP {response.status}.")
                yield response
        except (OSError, http.client.HTTPException) as error:
            raise InferenceError("The connection to the local engine failed or timed out.") from error
        finally:
            connection.close()


class LocalLlama(LlamaServer):
    def __init__(self) -> None:
        super().__init__(
            MODEL_PATH, MODEL_ALIAS, ("--ctx-size", str(CONTEXT_TOKENS)),
            "Run scripts/setup-llama.ps1 to prepare the local engine and model.",
        )

    def count_tokens(self, messages: list[Message]) -> int:
        payload = {"model": self.alias, "messages": messages}
        with self._request("/v1/chat/completions/input_tokens", payload) as response:
            count = _json_object(response.read()).get("input_tokens")
        if type(count) is not int or count < 1:
            raise InferenceError("The local engine did not return a valid token count.")
        return count

    def complete(
        self, messages: list[Message], max_tokens: int, emit: Callable[[str], None]
    ) -> Completion:
        payload = {
            "model": self.alias,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": 0.0,
            "seed": GENERATION_SEED,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        pieces: list[str] = []
        tokens = None
        with self._request("/v1/chat/completions", payload) as response:
            for event in _stream_events(response):
                if event == b"[DONE]":
                    text = "".join(pieces)
                    if not text.strip():
                        raise InferenceError("The local model returned an empty answer.")
                    return Completion(text, tokens)
                data = _json_object(event)
                try:
                    choices = data.get("choices") or []
                    fragment = choices[0]["delta"].get("content") if choices else None
                    usage = data.get("usage") or {}
                    token_count = usage.get("completion_tokens")
                except (AttributeError, IndexError, KeyError, TypeError) as error:
                    raise InferenceError("The local engine sent an invalid stream event.") from error
                if type(token_count) is int and token_count > 0:
                    tokens = token_count
                if isinstance(fragment, str) and fragment:
                    pieces.append(fragment)
                    emit(fragment)
        raise InferenceError("The response stream ended before the answer was complete.")


def _read_console(output: BufferedReader, blocks: Queue[bytes | OSError | None]) -> None:
    try:
        while block := output.read1(4096):
            blocks.put(block)
    except OSError as error:
        blocks.put(error)
    finally:
        blocks.put(None)


def _run_cancellable_console(
    command: list[str], cwd: Path, environment: dict[str, str], creation_flags: int,
    timeout: int, cancel: Event, prompt: bytes | None, consume: Callable[[bytes], None] | None,
) -> subprocess.CompletedProcess[bytes]:
    deadline = monotonic() + timeout

    def wait_interval() -> float:
        if cancel.is_set():
            raise GenerationCancelled
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(command, timeout)
        return min(remaining, 0.05)

    with ExitStack() as stack:
        stdin = subprocess.DEVNULL
        if prompt is not None:
            stdin = stack.enter_context(TemporaryFile())
            stdin.write(prompt)
            stdin.seek(0)
        wait_interval()
        process = stack.enter_context(subprocess.Popen(
            command, cwd=cwd, env=environment, stdin=stdin, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, creationflags=creation_flags,
        ))
        assert process.stdout is not None
        blocks: Queue[bytes | OSError | None] = Queue()
        reader = Thread(target=_read_console, args=(process.stdout, blocks))
        reader.start()
        output: list[bytes] = []
        try:
            while True:
                try:
                    block = blocks.get(timeout=wait_interval())
                except Empty:
                    continue
                if block is None:
                    break
                if isinstance(block, OSError):
                    raise block
                output.append(block)
                if consume is not None:
                    consume(block)
            while process.poll() is None:
                cancel.wait(wait_interval())
            if cancel.is_set():
                raise GenerationCancelled
            return subprocess.CompletedProcess(command, process.returncode, b"".join(output))
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            reader.join()


class _ConsolePreview:
    """Decode partial UTF-8 while holding a possible console end marker."""

    marker = " [end of text]"

    def __init__(self, emit: Callable[[str], None]) -> None:
        self.emit = emit
        self.decoder = getincrementaldecoder("utf-8")()
        self.pending = ""
        self.started = False

    def consume(self, block: bytes) -> None:
        self.pending += self.decoder.decode(block)
        trimmed = self.pending.rstrip()
        if trimmed.endswith(self.marker):
            split = len(trimmed) - len(self.marker)
        else:
            split = len(self.pending)
            for size in range(min(len(self.pending), len(self.marker) - 1), 0, -1):
                if self.pending.endswith(self.marker[:size]):
                    split -= size
                    break
        text, self.pending = self.pending[:split], self.pending[split:]
        if not self.started:
            text = text.lstrip()
        if text:
            self.emit(text)
            self.started = True


class ConsoleInferenceTimeout(InferenceError):
    """The local console process exceeded its deadline."""


class LocalLlamaCompletion:
    """One-shot Qwen conversation inference using the portable console tools."""

    def __init__(self, *, cancel: Event | None = None) -> None:
        self.cancel = cancel
        self.tokenizer = SERVER_PATH.with_name("llama-tokenize.exe")
        self.generator = SERVER_PATH.with_name("llama-completion.exe")
        if not all(path.is_file() for path in (self.tokenizer, self.generator, MODEL_PATH)):
            raise InferenceUnavailable("Run scripts/setup-llama.ps1 to prepare the local engine and model.")

    @staticmethod
    def _prompt(messages: list[Message]) -> bytes:
        # Escape user-provided Qwen special-token prefixes before adding the role markers.
        parts = [f"<|im_start|>{message['role']}\n{message['content'].replace('<|', '< |')}<|im_end|>\n"
                 for message in messages]
        return ("".join(parts) + "<|im_start|>assistant\n").encode("utf-8")

    def _run(
        self, executable: Path, options: list[str], *, timeout: int, prompt: bytes | None = None,
        consume: Callable[[bytes], None] | None = None,
    ) -> bytes:
        system_variables = {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP"}
        environment = {key: value for key, value in os.environ.items() if key.upper() in system_variables}
        command = [str(executable), "--model", str(MODEL_PATH), *options]
        creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        try:
            if self.cancel is not None:
                result = _run_cancellable_console(command, executable.parent, environment, creation_flags,
                                                 timeout, self.cancel, prompt, consume)
            else:
                result = subprocess.run(
                    command, cwd=executable.parent, env=environment,
                    input=prompt, stdin=subprocess.DEVNULL if prompt is None else None,
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout, creationflags=creation_flags,
                )
        except UnicodeError as error:
            raise InferenceError("The local model returned invalid UTF-8.") from error
        except subprocess.TimeoutExpired as error:
            raise ConsoleInferenceTimeout("The local console engine timed out.") from error
        except OSError as error:
            raise InferenceError("The local console engine failed.") from error
        if result.returncode:
            raise InferenceError(f"The local console engine exited with status {result.returncode}.")
        return result.stdout

    def count_tokens(self, messages: list[Message]) -> int:
        result = self._run(self.tokenizer, ["--stdin", "--ids", "--no-escape", "--log-disable"],
                           timeout=15, prompt=self._prompt(messages))
        try:
            tokens = json.loads(result)
        except (ValueError, UnicodeError) as error:
            raise InferenceError("The local token counter returned invalid data.") from error
        if not isinstance(tokens, list) or not tokens:
            raise InferenceError("The local token counter returned no token IDs.")
        return len(tokens)

    def complete(
        self, messages: list[Message], max_tokens: int, emit: Callable[[str], None], *, timeout: int = 45,
    ) -> Completion:
        preview = _ConsolePreview(emit) if self.cancel is not None else None
        with TemporaryDirectory(prefix="assistant-chat-") as directory:
            prompt_file = Path(directory) / "prompt.txt"
            prompt_file.write_bytes(self._prompt(messages))
            result = self._run(self.generator, [
                "--binary-file", str(prompt_file), "--n-predict", str(max_tokens),
                "--ctx-size", str(CONTEXT_TOKENS), "--threads", str(THREADS), "--threads-batch", str(THREADS),
                "--n-gpu-layers", "0", "--temp", "0", "--seed", str(GENERATION_SEED), "--no-warmup",
                "--color", "off", "--no-display-prompt", "--no-conversation", "--no-escape", "--no-context-shift",
                "--simple-io",
            ], timeout=timeout, consume=preview.consume if preview is not None else None)
        try:
            text = result.decode("utf-8").strip().removesuffix("[end of text]").strip()
        except UnicodeError as error:
            raise InferenceError("The local model returned invalid UTF-8.") from error
        if not text:
            raise InferenceError("The local model returned an empty answer.")
        if preview is None:
            emit(text)
        return Completion(text, None)
