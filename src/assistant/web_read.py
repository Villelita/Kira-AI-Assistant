"""Read and summarize explicitly approved public documentation pages."""

import ipaddress
import re
import socket
import ssl
from dataclasses import dataclass
from html.parser import HTMLParser
from http.client import HTTPException, HTTPSConnection
from threading import Timer
from time import monotonic
from urllib.parse import SplitResult, urlsplit


APPROVED_WEB_HOSTS = frozenset({"docs.python.org", "developer.mozilla.org"})
MAX_PAGE_BYTES = 1024 * 1024
TIMEOUT_SECONDS = 8
_MAX_URL_CHARS = 1500
_HTML_TAGS_TO_SKIP = {
    "aside", "details", "dialog", "footer", "header", "iframe", "nav", "noscript", "script", "style", "template",
}
_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+")


class WebReadError(Exception):
    """An error code that is safe to display in the dashboard."""


@dataclass(frozen=True)
class WebSummary:
    url: str
    title: str
    summary: tuple[str, ...]


def _approved_url(value: object) -> SplitResult:
    if (not isinstance(value, str) or not value or len(value) > _MAX_URL_CHARS
            or any(not "!" <= char <= "~" for char in value) or "\\" in value):
        raise WebReadError("webInvalid")
    try:
        url = urlsplit(value)
    except ValueError:
        raise WebReadError("webInvalid") from None
    if url.scheme != "https" or url.netloc.lower() not in APPROVED_WEB_HOSTS:
        raise WebReadError("webSourceBlocked")
    if "?" in value.split("#", 1)[0] or url.path.startswith("//"):
        raise WebReadError("webInvalid")
    return url._replace(netloc=url.netloc.lower(), path=url.path or "/")


def _public_addresses(host: str) -> list:
    addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP)
    for _, _, _, _, destination in addresses:
        ip = ipaddress.ip_address(destination[0])
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        if not ip.is_global or ip.is_multicast or ip.is_reserved or "%" in destination[0]:
            raise WebReadError("webSourceBlocked")
    return addresses


def _remaining(deadline: float) -> float:
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise TimeoutError
    return remaining


def _connect(addresses: list, deadline: float) -> socket.socket:
    error = OSError("No approved address accepted the connection")
    for family, kind, protocol, _, destination in addresses:
        sock = socket.socket(family, kind, protocol)
        try:
            sock.settimeout(min(2.0, _remaining(deadline)))
            sock.connect(destination)
        except OSError as failure:
            error = failure
            sock.close()
        else:
            return sock
    _remaining(deadline)
    raise error


def _interrupt(sock: ssl.SSLSocket) -> None:
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass


def _read_response(connection: HTTPSConnection, path: str) -> str:
    connection.request("GET", path, headers={"Accept": "text/html", "Accept-Encoding": "identity"})
    with connection.getresponse() as response:
        if 300 <= response.status < 400:
            raise WebReadError("webRedirect")
        if response.status != 200:
            raise WebReadError("webUnavailable")
        content_type = response.headers.get_content_type()
        encoding = response.headers.get("Content-Encoding", "identity").strip().lower()
        if content_type != "text/html" or encoding != "identity":
            raise WebReadError("webFormat")
        if response.length is not None and response.length > MAX_PAGE_BYTES:
            raise WebReadError("webTooLarge")
        body = response.read(MAX_PAGE_BYTES + 1)
        if len(body) > MAX_PAGE_BYTES:
            raise WebReadError("webTooLarge")
        if response.length:
            raise WebReadError("webUnavailable")
    return body.decode("utf-8", errors="replace")


def _download(url: SplitResult) -> str:
    deadline = monotonic() + TIMEOUT_SECONDS
    try:
        addresses = _public_addresses(url.netloc)
        with _connect(addresses, deadline) as raw:
            context = ssl.create_default_context()
            with context.wrap_socket(raw, server_hostname=url.netloc, do_handshake_on_connect=False) as tls:
                remaining = _remaining(deadline)
                tls.settimeout(remaining)
                watchdog = Timer(remaining, _interrupt, args=(tls,))
                watchdog.daemon = True
                watchdog.start()
                connection = HTTPSConnection(url.netloc, context=context)
                try:
                    tls.do_handshake()
                    # Use the verified destination directly, with the approved host for TLS and HTTP.
                    connection.sock = tls
                    content = _read_response(connection, url.path)
                    _remaining(deadline)
                    return content
                finally:
                    watchdog.cancel()
                    connection.close()
    except TimeoutError:
        raise WebReadError("webTimeout") from None
    except (HTTPException, OSError):
        code = "webTimeout" if monotonic() >= deadline else "webUnavailable"
        raise WebReadError(code) from None


class _PageText(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.title = ""
        self.heading = ""
        self.main: list[str] = []
        self.paragraphs: list[str] = []
        self._main_depth = 0
        self._skipped: list[str] = []
        self._block = ""
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag in _HTML_TAGS_TO_SKIP:
            self._skipped.append(tag)
        if self._skipped:
            return
        if tag in {"main", "article"}:
            self._main_depth += 1
        if tag in {"title", "h1", "p"}:
            self._finish_block()
            self._block = tag
        elif tag == "br" and self._block:
            self._parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if self._skipped:
            if self._skipped[-1] == tag:
                self._skipped.pop()
            return
        if tag == self._block or tag in {"main", "article"}:
            self._finish_block()
        if tag in {"main", "article"} and self._main_depth:
            self._main_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._block and not self._skipped:
            self._parts.append(data)

    def _finish_block(self) -> None:
        text = " ".join("".join(self._parts).split())
        if text:
            if self._block == "p":
                (self.main if self._main_depth else self.paragraphs).append(text)
            elif self._block == "h1" and not self.heading:
                self.heading = text
            elif self._block == "title" and not self.title:
                self.title = text
        self._block = ""
        self._parts.clear()

    def close(self) -> None:
        super().close()
        self._finish_block()


def summarize_web_link(value: object) -> WebSummary:
    url = _approved_url(value)
    page = _PageText()
    html = _download(url)
    try:
        page.feed(html)
        page.close()
    except (AssertionError, ValueError):
        raise WebReadError("webFormat") from None
    excerpts: dict[str, str] = {}
    for paragraph in page.main or page.paragraphs:
        for sentence in _SENTENCE_BREAK.split(paragraph):
            if 40 <= len(sentence) <= 360:
                excerpts.setdefault(sentence.casefold(), sentence)
                if len(excerpts) == 3:
                    break
        if len(excerpts) == 3:
            break
    if not excerpts:
        raise WebReadError("webNoText")
    return WebSummary(url.geturl(), (page.heading or page.title or url.netloc)[:160], tuple(excerpts.values()))
