"""One bundled MCP tool for read-only search of Kira's local index."""

import argparse
import json
import sqlite3
import subprocess
import sys
from concurrent.futures import Future
from pathlib import Path
from threading import Thread
from typing import BinaryIO

from .knowledge import KnowledgeIndex, MAX_PASSAGE_CHARS, MAX_SOURCE_BYTES, PASSAGE_LIMIT


MAX_QUERY_CHARS = 512
_MAX_MESSAGE_BYTES = 64 * 1024
_MAX_SOURCE_CHARS = 32768
_SEARCH_TIMEOUT = 4.0
_PROTOCOL_VERSION = "2025-11-25"
_TOOL_NAME = "search_indexed_documents"
_TOOL = {
    "name": _TOOL_NAME,
    "description": "Find lexical matches in existing local document snapshots and cite their source lines.",
    "inputSchema": {
        "type": "object", "properties": {"query": {"type": "string", "minLength": 1, "maxLength": MAX_QUERY_CHARS}},
        "required": ["query"], "additionalProperties": False,
    },
    "annotations": {"readOnlyHint": True, "openWorldHint": False},
}


class DocumentSearchError(Exception):
    """A failure safe to display to the dashboard owner."""


def validate_query(arguments: object) -> str:
    if not isinstance(arguments, dict) or set(arguments) != {"query"} or not isinstance(arguments["query"], str):
        raise DocumentSearchError("documentsInvalid")
    query = arguments["query"].strip()
    if not query or len(query) > MAX_QUERY_CHARS or "\x00" in query:
        raise DocumentSearchError("documentsInvalid")
    try:
        query.encode("utf-8")
    except UnicodeEncodeError:
        raise DocumentSearchError("documentsInvalid") from None
    return query


def _read_message(stream: BinaryIO) -> dict | None:
    line = stream.readline(_MAX_MESSAGE_BYTES + 1)
    if not line:
        return None
    if len(line) > _MAX_MESSAGE_BYTES or not line.endswith(b"\n"):
        raise ValueError("Invalid MCP message size")
    message = json.loads(line.decode("utf-8"))
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        raise ValueError("Invalid MCP message envelope")
    return message


def _write_message(stream: BinaryIO, message: dict) -> None:
    line = (json.dumps({"jsonrpc": "2.0", **message}, ensure_ascii=False) + "\n").encode("utf-8")
    if len(line) > _MAX_MESSAGE_BYTES:
        raise ValueError("Invalid MCP message size")
    stream.write(line)
    stream.flush()


def _tool_error(code: str) -> dict:
    return {"content": [{"type": "text", "text": code}], "isError": True}


def _call_tool(database: Path, arguments: object) -> dict:
    try:
        query = validate_query(arguments)
        if database.drive.startswith("\\\\"):
            return _tool_error("documentsUnavailable")
        if not database.is_file():
            return _tool_error("documentsNoIndex" if not database.exists() else "documentsUnavailable")
        with KnowledgeIndex.open(database, read_only=True) as index:
            matches = [
                {"source": str(passage.source), "first_line": passage.first_line,
                 "last_line": passage.last_line, "text": passage.text}
                for passage in index.search(query)
            ]
    except DocumentSearchError as error:
        return _tool_error(str(error))
    except (OSError, sqlite3.Error):
        return _tool_error("documentsUnavailable")
    result = {"matches": matches}
    return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}], "structuredContent": result}


def _serve(database: Path, incoming: BinaryIO, outgoing: BinaryIO) -> None:
    handshake = False
    ready = False
    while (message := _read_message(incoming)) is not None:
        method = message.get("method")
        if "id" not in message:
            if method == "notifications/initialized" and handshake:
                ready = True
            continue
        request_id = message["id"]
        if type(request_id) not in (str, int):
            _write_message(outgoing, {"id": None, "error": {"code": -32600, "message": "Invalid request ID"}})
            continue
        if method == "initialize" and not handshake:
            handshake = True
            result = {"protocolVersion": _PROTOCOL_VERSION, "capabilities": {"tools": {}},
                      "serverInfo": {"name": "kira-indexed-documents", "version": "1.0"}}
        elif method == "ping":
            result = {}
        elif method == "tools/list" and ready:
            result = {"tools": [_TOOL]}
        elif method == "tools/call" and ready:
            params = message.get("params")
            if not isinstance(params, dict) or params.get("name") != _TOOL_NAME:
                _write_message(outgoing, {"id": request_id, "error": {"code": -32602, "message": "Unknown tool"}})
                continue
            result = _call_tool(database, params.get("arguments"))
        else:
            _write_message(outgoing, {"id": request_id, "error": {"code": -32601, "message": "Method unavailable"}})
            continue
        _write_message(outgoing, {"id": request_id, "result": result})


def _rpc(incoming: BinaryIO, outgoing: BinaryIO, request_id: int, method: str, params: dict) -> dict:
    _write_message(outgoing, {"id": request_id, "method": method, "params": params})
    response = _read_message(incoming)
    if (response is None or type(response.get("id")) is not int or response["id"] != request_id
            or "error" in response or not isinstance(response.get("result"), dict)):
        raise DocumentSearchError("documentsUnavailable")
    return response["result"]


def _validate_result(result: dict) -> dict:
    if result.get("isError") is True:
        if result.get("content") == _tool_error("documentsNoIndex")["content"]:
            raise DocumentSearchError("documentsNoIndex")
        raise DocumentSearchError("documentsUnavailable")
    payload = result.get("structuredContent")
    if not isinstance(payload, dict) or set(payload) != {"matches"}:
        raise DocumentSearchError("documentsUnavailable")
    matches = payload["matches"]
    if not isinstance(matches, list) or len(matches) > PASSAGE_LIMIT:
        raise DocumentSearchError("documentsUnavailable")
    for match in matches:
        if (not isinstance(match, dict) or set(match) != {"source", "first_line", "last_line", "text"}
                or not isinstance(match["source"], str) or not 0 < len(match["source"]) <= _MAX_SOURCE_CHARS
                or not isinstance(match["text"], str) or not 0 < len(match["text"]) <= MAX_PASSAGE_CHARS
                or type(match["first_line"]) is not int or type(match["last_line"]) is not int
                or not 0 < match["first_line"] <= match["last_line"] <= MAX_SOURCE_BYTES):
            raise DocumentSearchError("documentsUnavailable")
    return payload


def _search(incoming: BinaryIO, outgoing: BinaryIO, query: str) -> dict:
    hello = _rpc(incoming, outgoing, 1, "initialize", {"protocolVersion": _PROTOCOL_VERSION, "capabilities": {},
                 "clientInfo": {"name": "kira-dashboard", "version": "1.0"}})
    capabilities = hello.get("capabilities")
    if (hello.get("protocolVersion") != _PROTOCOL_VERSION or not isinstance(capabilities, dict)
            or not isinstance(capabilities.get("tools"), dict)):
        raise DocumentSearchError("documentsUnavailable")
    _write_message(outgoing, {"method": "notifications/initialized"})
    if _rpc(incoming, outgoing, 2, "tools/list", {}).get("tools") != [_TOOL]:
        raise DocumentSearchError("documentsUnavailable")
    return _validate_result(_rpc(incoming, outgoing, 3, "tools/call", {"name": _TOOL_NAME, "arguments": {"query": query}}))


def search_documents(database: Path, query: str) -> dict:
    query = validate_query({"query": query})
    database = database.absolute()
    if database.drive.startswith("\\\\"):
        raise DocumentSearchError("documentsUnavailable")
    command = [sys.executable, "-E", "-s", "-B", "-X", "utf8", "-m", __name__, str(database)]
    try:
        with subprocess.Popen(command, cwd=Path(__file__).resolve().parents[2], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as child:
            outcome = Future()

            def exchange() -> None:
                try:
                    outcome.set_result(_search(child.stdout, child.stdin, query))
                except Exception as error:
                    outcome.set_exception(error)

            worker = Thread(target=exchange, daemon=True)
            worker.start()
            try:
                return outcome.result(timeout=_SEARCH_TIMEOUT)
            finally:
                if not outcome.done():
                    child.kill()
                worker.join()
                child.stdin.close()
                try:
                    child.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    child.kill()
    except TimeoutError:
        raise DocumentSearchError("documentsTimeout") from None
    except (OSError, ValueError, RecursionError):
        raise DocumentSearchError("documentsUnavailable") from None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    args = parser.parse_args()
    try:
        _serve(args.database, sys.stdin.buffer, sys.stdout.buffer)
    except (OSError, ValueError, RecursionError):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
