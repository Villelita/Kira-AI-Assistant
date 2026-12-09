"""Read headers and text from an explicitly selected email."""

import re
from dataclasses import dataclass
from email import policy
from email.errors import MessageError
from email.message import EmailMessage
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path

from .knowledge import resolve_source_path


MAX_EMAIL_BYTES = 16 * 1024**2
_DISPLAY_HEADERS = ("Subject", "From", "To", "Date")
_BODY_ENCODINGS = frozenset({"7bit", "8bit", "binary", "base64", "quoted-printable"})
_UNREADABLE_BODY = "The plain-text body could not be decoded."
_HTML_LINE_BREAKS = frozenset({"address", "article", "br", "dd", "div", "dt", "h1", "h2", "h3", "h4",
                               "h5", "h6", "hr", "li", "p", "pre", "section", "table", "tr"})
_HTML_SKIP = frozenset({"blockquote", "head", "noscript", "script", "style", "template", "svg"})
_HTML_VOID = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source",
                         "track", "wbr"})
_HTML_QUOTED_CLASSES = frozenset({"gmail_quote", "gmail_signature", "yahoo_quoted"})
_HTML_HIDDEN_STYLE = re.compile(r"(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\b", re.IGNORECASE)


class MailError(Exception):
    """An invalid or unreadable email file."""


@dataclass(frozen=True)
class ReplyTarget:
    header: str
    address: str


@dataclass(frozen=True)
class MailPreview:
    source: Path | str
    headers: tuple[tuple[str, str], ...]
    body_lines: tuple[str, ...]
    body_issue: str | None = None
    reply_target: ReplyTarget | None = None
    body_from_html: bool = False


class _EmailHTMLText(HTMLParser):
    """Extract text in document order without rendering or loading resources."""

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.skipped_tag: str | None = None
        self.skipped_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.skipped_tag is not None:
            if tag == self.skipped_tag:
                self.skipped_depth += 1
            return
        attributes = dict(attrs)
        classes = (attributes.get("class") or "").casefold().split()
        if tag not in _HTML_VOID and (
            tag in _HTML_SKIP or _HTML_QUOTED_CLASSES.intersection(classes)
            or "hidden" in attributes or (attributes.get("aria-hidden") or "").casefold() == "true"
            or _HTML_HIDDEN_STYLE.search(attributes.get("style") or "")
        ):
            self.skipped_tag = tag
            self.skipped_depth = 1
            self.parts.append("\n")
        elif tag in _HTML_LINE_BREAKS:
            self.parts.append("\n")
        elif tag in {"td", "th"}:
            self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if self.skipped_tag is not None:
            if tag == self.skipped_tag:
                self.skipped_depth -= 1
                if self.skipped_depth == 0:
                    self.skipped_tag = None
        elif tag in _HTML_LINE_BREAKS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self.skipped_tag is None:
            self.parts.append(re.sub(r"\s+", " ", data))

    def lines(self) -> tuple[str, ...]:
        return tuple(text for line in "".join(self.parts).splitlines() if (text := " ".join(line.split())))


def _plain_body(message: EmailMessage) -> EmailMessage | None:
    # Treat named file parts as attachments even when the exporter omitted their disposition.
    parts = [message]
    while parts:
        part = parts.pop()
        if part.is_attachment():
            continue
        if part.get_filename() is not None:
            if "Content-Disposition" in part:
                part.replace_header("Content-Disposition", "attachment")
            else:
                part["Content-Disposition"] = "attachment"
        elif part.get_content_maintype() == "multipart":
            parts.extend(part.iter_parts())
    return message.get_body(preferencelist=("plain",))


def resolve_reply_target(from_headers: list[str], reply_to_headers: list[str]) -> ReplyTarget:
    header_name, headers = ("Reply-To", reply_to_headers) if reply_to_headers else ("From", from_headers)
    if len(headers) == 1:
        header = policy.default.header_fetch_parse(header_name, headers[0])
        if not header.defects and len(header.addresses) == 1:
            address, = header.addresses
            if address.username and address.domain:
                return ReplyTarget(header_name, address.addr_spec)
    raise MailError(f"A draft requires one valid address in {header_name}.")


def _decode_body(part: EmailMessage | None) -> tuple[tuple[str, ...], str | None]:
    if part is None:
        return (), "No eligible plain-text body is available."
    html = part.get_content_subtype() == "html"
    unreadable = "The HTML body could not be decoded." if html else _UNREADABLE_BODY
    encoding = str(part.get("Content-Transfer-Encoding", "7bit")).strip().casefold()
    if encoding not in _BODY_ENCODINGS:
        return (), unreadable
    try:
        body = part.get_content(errors="strict")
    except (LookupError, UnicodeError):
        return (), unreadable
    if part.defects:
        return (), unreadable
    if html:
        parser = _EmailHTMLText()
        try:
            parser.feed(body)
            parser.close()
        except (ValueError, AssertionError):
            return (), unreadable
        return parser.lines(), None
    return tuple(body.splitlines()), None


def inspect_mail(path: Path, *, for_reply: bool = False) -> MailPreview:
    source = resolve_source_path(path, extensions=(".eml",))
    if not source.is_file():
        raise MailError("Email file not found.")
    with source.open("rb") as file:
        content = file.read(MAX_EMAIL_BYTES + 1)
    return inspect_mime(content, source, for_reply=for_reply)


def inspect_mime(
    content: bytes, source: Path | str, *, for_reply: bool = False, allow_html: bool = False,
) -> MailPreview:
    """Preview a bounded MIME message from a file or an in-memory source."""
    if len(content) > MAX_EMAIL_BYTES:
        raise MailError("The email exceeds the 16 MiB inspection limit.")

    try:
        message = BytesParser(policy=policy.default).parsebytes(content)
        if message.defects or not message.keys():
            raise MailError("The email has malformed or missing message headers or MIME structure.")
        headers = tuple((name, str(message[name] or "")) for name in _DISPLAY_HEADERS)
        reply_target = None
        if for_reply:
            reply_target = resolve_reply_target(message.get_all("From", []), message.get_all("Reply-To", []))
        part = _plain_body(message)
        body_lines, body_issue = _decode_body(part)
        if allow_html and (body_issue or not any(line.strip() for line in body_lines)):
            html_part = message.get_body(preferencelist=("html",))
            if html_part is not None:
                body_lines, body_issue = _decode_body(html_part)
                return MailPreview(source, headers, body_lines, body_issue, reply_target, body_from_html=True)
    except (MessageError, RecursionError) as error:
        raise MailError("The email has malformed or excessively nested MIME structure.") from error
    return MailPreview(source, headers, body_lines, body_issue, reply_target)
