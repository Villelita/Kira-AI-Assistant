"""Run the local assistant from PowerShell."""

import argparse
import json
import re
import sqlite3
import sys
import time
from contextlib import ExitStack
from dataclasses import asdict
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from .chat import InferenceError, Turn, respond
from .commitments import (
    Extraction, ExtractionError, extract_mail_commitments, extract_with_model, extract_with_rules, read_note,
)
from .document_answers import NO_EVIDENCE, Citation, answer_from_passages
from .embeddings import MODEL_KEY, LocalEmbeddings
from .gmail import (
    GMAIL_READ_SCOPE, MAX_INBOX_RESULTS, GmailError, GmailInbox, InboxEntry, authorize_gmail, require_message_id,
)
from .gmail_tasks import gmail_task_title, save_gmail_task, suggested_deadline
from .history import History, HistoryError
from .knowledge import KnowledgeError, KnowledgeIndex, Passage
from .llama import LOCAL_ROOT, LocalLlama
from .mail import MailError, MailPreview, inspect_mail, inspect_mime
from .mail_classification import classify_mail
from .mail_draft import MailDraft, acknowledge_mail, draft_mail, draft_reply, require_reply_instruction
from .mail_summary import summarize_mail
from .memory import MemoryStore, MemoryStoreError
from .reminders import ReminderError, ReminderStore, absolute_deadline, relative_deadline
from .semantic import build_embeddings, rank_passages
from .simulated_call_audio import AudioMetrics, SimulatedAudioError, simulate_audio_call, simulate_outbound_audio_call
from .simulated_calls import (
    OUTBOUND_SCENARIOS, SCENARIOS, CallReport, CallState, OutboundPreview, preview_outbound_call, simulate_call,
)
from .tasks import TaskError, TaskStore


REMINDER_POLL_SECONDS = 1


def run_chat(database: Path, *, save: bool, resume: str | None, memory_database: Path | None = None) -> None:
    with ExitStack() as stack:
        store = stack.enter_context(History.open(database)) if save or resume else None
        if resume and store is not None:
            session = store.load(resume, "resume")
        else:
            session = None

        print("Loading the local model on CPU...", flush=True)
        engine = stack.enter_context(LocalLlama())
        if save and store is not None:
            session = store.create()
        print("Local chat. Type /exit to close.", flush=True)
        if session is not None:
            print(f"Saved session: {session.id}", flush=True)
        turns = list(session.turns) if session is not None else []
        revision = session.revision if session is not None else 0

        while True:
            try:
                prompt = input("You> ").strip()
            except EOFError:
                return
            if prompt == "/exit":
                return
            if not prompt:
                continue

            memories = []
            if memory_database is not None and memory_database.is_file():
                with MemoryStore.open(memory_database) as memory:
                    memories = [(entry.label, entry.value) for entry in memory.recall(prompt)]
            used_memory: list[str] = []
            print("Assistant> ", end="", flush=True)
            try:
                result = respond(
                    engine, turns, prompt, lambda text: print(text, end="", flush=True),
                    memories=memories, on_memory=used_memory.extend,
                )
            except InferenceError as error:
                print()
                if store is not None and session is not None:
                    store.record_inference_failure(session.id)
                print(f"Error: {error}", file=sys.stderr)
                continue
            print()
            if used_memory:
                _print_safe_text(f"Memoria consultada: {', '.join(used_memory)}")

            turn = Turn(prompt, result.text)
            if store is not None and session is not None:
                revision = store.append(session.id, revision, turn)
            turns.append(turn)


def _terminal_text(text: str) -> str:
    # Keep stored text control characters out of the terminal while preserving paragraphs.
    return re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", text)


def _print_safe_text(text: str, *, flush: bool = False) -> None:
    print(_terminal_text(text), flush=flush)


def _run_memory(args: argparse.Namespace) -> None:
    database = args.memory_db
    if args.operation != "set" and not database.is_file():
        if args.operation == "list":
            print("No personal memories.")
            return
        raise MemoryStoreError("Memory entry not found.")

    with MemoryStore.open(database, writable=args.operation in ("set", "remove")) as memory:
        if args.operation == "set":
            entry = memory.set(args.label, args.value)
            _print_safe_text(f"Saved memory: {entry.label}")
        elif args.operation == "show":
            entry = memory.show(args.label)
            _print_safe_text(f"{entry.label}: {entry.value}")
            print(f"Updated (UTC): {entry.updated_at} | Source: {entry.provenance}")
            if not entry.eligible_for_chat:
                print("Excluded from chat context by the prompt-control filter.")
        elif args.operation == "remove":
            memory.remove(args.label)
            print("Personal memory removed.")
        else:
            entries = memory.entries()
            if not entries:
                print("No personal memories.")
            for entry in entries:
                _print_safe_text(entry.label)


def _print_local_entry(prefix: str, text: str) -> None:
    message = " ".join(text.splitlines())
    _print_safe_text(f"{prefix} | {message}", flush=True)


def _run_reminders(args: argparse.Namespace) -> None:
    database = args.reminder_db
    operation = args.operation
    if operation == "add":
        due = (absolute_deadline(args.at) if args.at is not None
               else relative_deadline(args.duration, datetime.now(UTC)))
        with ReminderStore.open(database, writable=True) as store:
            reminder = store.add(args.text, due)
        print(f"Scheduled: {reminder.id} | {reminder.due_at}")
        return

    if operation == "watch":
        with ReminderStore.open(database, writable=True) as store:
            print("Watching for reminders. Press Ctrl+C to stop.", flush=True)
            while True:
                for item in store.notify_due(datetime.now(UTC)):
                    _print_local_entry(f"Reminder due: {item.reminder_id}", item.text)
                time.sleep(REMINDER_POLL_SECONDS)

    if operation == "cancel":
        if not database.is_file():
            raise ReminderError("No pending reminder matches that ID.")
        with ReminderStore.open(database, writable=True) as store:
            store.cancel(args.reminder_id)
        print(f"Cancelled: {args.reminder_id}")
        return

    if not database.is_file():
        print("No reminders." if operation == "list" else "No reminder notifications.")
        return

    with ReminderStore.open(database) as store:
        if operation == "list":
            entries = store.list_reminders()
            for reminder in entries:
                _print_local_entry(f"{reminder.id} | {reminder.state} | {reminder.due_at}", reminder.text)
            if not entries:
                print("No reminders.")
        else:
            notifications = store.inbox()
            for item in notifications:
                _print_local_entry(f"{item.reminder_id} | {item.recorded_at}", item.text)
            if not notifications:
                print("No reminder notifications.")


def _print_task_preview(
    source: Path | str, lines: tuple[str, ...], result: Extraction, *, decoded_body: bool = False,
    numbered: bool = False,
) -> None:
    if not result.candidates:
        print("No task suggestions to review.")
    for number, candidate in enumerate(result.candidates, 1):
        label = f"Tarea sugerida {number}" if numbered else "Suggested task"
        _print_local_entry(label, candidate.action)
        location = f"{source} (body line {candidate.line})" if decoded_body else f"{source}:{candidate.line}"
        _print_local_entry(f"Source {location}", lines[candidate.line - 1])
        _print_local_entry("Evidence", candidate.evidence)
        _print_local_entry("Owner", candidate.owner or "unknown")
        if candidate.deadline is None:
            print("Deadline: unknown")
        else:
            due = suggested_deadline(candidate.deadline)
            if due is None:
                _print_local_entry("Deadline to confirm", candidate.deadline)
            else:
                _print_local_entry("Deadline", due.isoformat())
        print()
    if result.rejected or result.omitted_fields:
        print(f"Review checks skipped {result.rejected} candidate(s) and {result.omitted_fields} field(s).")


def _print_mail_triage(preview: MailPreview, *, classify: bool, summarize: bool) -> None:
    subject = dict(preview.headers)["Subject"]
    _print_local_entry("Subject", subject or "(missing)")
    if classify:
        classification = classify_mail(subject, preview.body_lines)
        print(f"Category | {classification.label}")
        _print_local_entry("Reason", preview.body_issue or classification.reason)
        for line, quote in classification.evidence:
            label = "Evidence (subject)" if line is None else f"Evidence (body line {line})"
            _print_local_entry(label, quote)
    if summarize:
        if preview.body_issue:
            if not classify:
                print(preview.body_issue)
            return
        summary = summarize_mail(subject, preview.body_lines)
        if not summary.excerpts:
            print("No current excerpts fit the summary budget.")
            return
        if summary.review_lines:
            lines = ", ".join(str(line) for line in summary.review_lines)
            print(f"Review | Compare timing or changes at body lines {lines}.")
        for excerpt in summary.excerpts:
            first, last = excerpt.first_line, excerpt.last_line
            label = f"Body line {first}" if first == last else f"Body lines {first}-{last}"
            _print_local_entry(label, excerpt.text)


def _print_mail_preview(preview: MailPreview, *, actions: bool = False) -> None:
    for label, value in preview.headers:
        _print_local_entry(label, value or "(missing)")
    print()
    if preview.body_issue:
        print(preview.body_issue)
        return
    if not preview.body_lines:
        print("The plain-text body is empty.")
        return
    print("Plain-text body")
    for number, line in enumerate(preview.body_lines, 1):
        _print_local_entry(str(number), line)
    if actions:
        print()
        _print_task_preview(preview.source, preview.body_lines, extract_with_rules(preview.body_lines),
                            decoded_body=True)


def _inspect_gmail_message(message_id: str, client_config: Path, *, for_reply: bool = False) -> MailPreview:
    message_id = require_message_id(message_id)
    inbox = GmailInbox(authorize_gmail(client_config, scope=GMAIL_READ_SCOPE))
    return inspect_mime(inbox.read_message(message_id), f"Gmail message {message_id}", for_reply=for_reply)


def _print_mail_draft(draft: MailDraft) -> None:
    _print_local_entry(f"Proposed recipient ({draft.recipient.header})", draft.recipient.address)
    _print_local_entry("Subject", draft.subject)
    if draft.context_limited:
        print("Email context was shortened to fit the model. Review the original message.")
    print("\nDraft for review")
    _print_safe_text(draft.body)


def _choose_number(count: int, prompt: str) -> int | None:
    choices = {str(number): number for number in range(1, count + 1)}
    while True:
        try:
            choice = input(prompt).strip()
        except (EOFError, KeyboardInterrupt):
            return None
        if not choice:
            return None
        if choice in choices:
            return choices[choice]
        print(f"Escribe un número del 1 al {count}.")


def _choose_gmail_entry(entries: list[InboxEntry]) -> InboxEntry | None:
    for number, entry in enumerate(entries, 1):
        subject = entry.subject or "(sin asunto)"
        sender = entry.sender or "(remitente desconocido)"
        _print_local_entry(str(number), f"{subject} — {sender}")
    choice = _choose_number(len(entries), "Elige el número del correo o presiona Enter para cancelar: ")
    return entries[choice - 1] if choice is not None else None


def _offer_gmail_task_save(database: Path, result: Extraction, message_id: str, content: bytes) -> None:
    choice = _choose_number(len(result.candidates), "Elige el número de la tarea o presiona Enter para salir: ")
    if choice is None:
        return
    candidate = result.candidates[choice - 1]
    title = gmail_task_title(candidate)
    due = suggested_deadline(candidate.deadline)
    print("\nRevisa la tarea que vas a guardar.")
    _print_local_entry("Título", title)
    if due is not None:
        _print_local_entry("Plazo (UTC)", due.isoformat())
    elif candidate.deadline:
        _print_local_entry("Fecha pendiente de confirmar", candidate.deadline)
    else:
        print("Fecha pendiente.")
    try:
        confirmed = input("¿Guardar esta tarea en tu lista local? [s/N] ").strip().casefold() in {"s", "sí", "si"}
    except (EOFError, KeyboardInterrupt):
        confirmed = False
    if not confirmed:
        print("Tarea no guardada.")
        return

    task, created = save_gmail_task(database, candidate, message_id=message_id, content_digest=sha256(content).digest())
    if created:
        _print_local_entry("Tarea guardada", task.title)
    else:
        status = "completada" if task.completed_at is not None else "pendiente"
        _print_local_entry(f"La tarea ya está guardada ({status})", task.title)


def _run_gmail_commitments(client_config: Path, *, save_to: Path | None = None) -> None:
    inbox = GmailInbox(authorize_gmail(client_config, scope=GMAIL_READ_SCOPE))
    entries = inbox.list_recent(MAX_INBOX_RESULTS)
    if not entries:
        print("No hay correos en la bandeja de entrada.")
        return
    entry = _choose_gmail_entry(entries)
    if entry is None:
        print("Selección cancelada.")
        return

    content = inbox.read_message(entry.message_id)
    preview = inspect_mime(content, f"Gmail message {entry.message_id}", allow_html=True)
    _print_local_entry("Subject", dict(preview.headers)["Subject"] or "(sin asunto)")
    if preview.body_issue:
        print(preview.body_issue)
        return
    if preview.body_from_html:
        print("El correo usa HTML. Los números de línea corresponden al texto extraído.")
    result = extract_mail_commitments(preview.body_lines)
    if result.candidates:
        _print_task_preview(preview.source, preview.body_lines, result, decoded_body=True, numbered=save_to is not None)
        if save_to is not None:
            _offer_gmail_task_save(save_to, result, entry.message_id, content)
    else:
        print("No encontré tareas sugeridas en este correo.")


def _run_mail(args: argparse.Namespace) -> None:
    if args.operation == "commitments":
        _run_gmail_commitments(args.client_config, save_to=args.reminder_db if args.save else None)
        return
    if args.operation == "acknowledge":
        inbox = GmailInbox(authorize_gmail(args.client_config))
        for entry in inbox.list_recent(MAX_INBOX_RESULTS, for_reply=True):
            if entry.reply_target is not None:
                _print_mail_draft(acknowledge_mail(entry.reply_target, entry.subject))
                return
        print("No eligible messages among the recent inbox entries.")
        return
    if args.operation == "inbox":
        inbox = GmailInbox(authorize_gmail(args.client_config))
        entries = inbox.list_recent(args.limit)
        if not entries:
            print("No inbox messages.")
        for entry in entries:
            received = entry.received_at.isoformat(timespec="milliseconds") if entry.received_at else "(unavailable)"
            _print_local_entry("Received (UTC)", received)
            _print_local_entry("From", entry.sender or "(missing)")
            _print_local_entry("Subject", entry.subject or "(missing)")
            _print_local_entry("Message ID", entry.message_id)
            print()
        return
    if args.operation == "draft":
        if args.gmail_id is None:
            draft = draft_mail(args.source, args.instruction)
        else:
            instruction = require_reply_instruction(args.instruction)
            preview = _inspect_gmail_message(args.gmail_id, args.client_config, for_reply=True)
            draft = draft_reply(preview, instruction)
        _print_mail_draft(draft)
        return
    if args.operation == "read":
        preview = _inspect_gmail_message(args.message_id, args.client_config)
        classify, summarize = args.classify, args.summary
    else:
        preview = inspect_mail(args.source)
        classify, summarize = args.operation == "classify", args.operation == "summarize"
    if classify or summarize:
        _print_mail_triage(preview, classify=classify, summarize=summarize)
    else:
        _print_mail_preview(preview, actions=args.operation == "inspect" and args.actions)


def _run_tasks(args: argparse.Namespace) -> None:
    if args.operation == "extract":
        source, lines = read_note(args.source)
        extract = extract_with_rules if args.mode == "rules" else extract_with_model
        _print_task_preview(source, lines, extract(lines))
        return
    database = args.reminder_db
    now = datetime.now(UTC)
    if args.operation == "add":
        due = None
        if args.due_at is not None:
            due = absolute_deadline(args.due_at)
        elif args.due_in is not None:
            due = relative_deadline(args.due_in, now)
        with TaskStore.open(database, writable=True) as store:
            task = store.add(args.title, now, due=due, remind=args.remind)
        print(f"Created: {task.id}")
        if task.reminder_id is not None:
            print(f"Scheduled reminder: {task.reminder_id} | {task.due_at}")
        return

    if args.operation == "done":
        if not database.is_file():
            raise TaskError("Task not found.")
        with TaskStore.open(database, writable=True) as store:
            task = store.complete(args.task_id, now)
        print(f"Completed: {task.id} | {task.completed_at}")
        return

    tasks = []
    if database.is_file():
        with TaskStore.open(database) as store:
            tasks = store.list_tasks(include_completed=args.include_completed)
    if not tasks:
        print("No tasks." if args.include_completed else "No open tasks.")
    for task in tasks:
        fields = [task.id, task.status(now)]
        if task.due_at is not None:
            fields.append(f"due {task.due_at}")
        if task.completed_at is not None:
            fields.append(f"completed {task.completed_at}")
        if task.reminder_id is not None:
            fields.append(f"reminder {task.reminder_id}")
        _print_local_entry(" | ".join(fields), task.title)


def _print_citations(citations: tuple[Citation, ...], *, excerpts: bool) -> None:
    if citations:
        print("\nFuentes:")
    for item in citations:
        passage = item.passage
        _print_safe_text(f"[{item.number}] {passage.source}:{passage.first_line}-{passage.last_line}")
        if excerpts:
            _print_safe_text(passage.text)


def _embed_index(index: KnowledgeIndex) -> None:
    ready, total = index.embedding_coverage(MODEL_KEY)
    if total == 0:
        print("No indexed passages. Run index add with a .txt or .md file first.")
        return
    written = 0
    if ready < total:
        print(f"Preparing embeddings for {total - ready} passages on CPU...", flush=True)
        with LocalEmbeddings() as encoder:
            written = build_embeddings(index, encoder)
        ready, total = index.embedding_coverage(MODEL_KEY)
    print(f"Embedded {written} passages. Semantic index covers {ready}/{total} passages.")
    if ready < total:
        print("Some passages changed during indexing. Run index embed again.", file=sys.stderr)


def _semantic_passages(index: KnowledgeIndex, question: str) -> list[Passage]:
    if not question.strip():
        raise KnowledgeError("Enter a question or search phrase.")
    ready, total = index.embedding_coverage(MODEL_KEY)
    if ready == 0:
        raise KnowledgeError("No current embeddings. Run index add if needed, then index embed.")
    if ready < total:
        print(f"Semantic index covers {ready}/{total} passages. Run index embed to update it.", file=sys.stderr)
    with LocalEmbeddings() as encoder:
        query = encoder.query(question)
    return rank_passages(index, query)


def _run_knowledge(args: argparse.Namespace) -> None:
    database = args.knowledge_db
    if args.command == "index" and args.operation == "add":
        with KnowledgeIndex.open(database) as index:
            for path in args.files:
                source, count, changed = index.add(path)
                action = "Indexed" if changed else "Already indexed"
                _print_safe_text(f"{action}: {source} ({count} passages)")
        return

    if not database.is_file():
        if args.command == "index" and args.operation == "remove":
            raise KnowledgeError("Source is not indexed.")
        if args.command != "index" and args.mode == "semantic":
            raise KnowledgeError("No current embeddings. Run index add, then index embed.")
        print("No indexed sources." if args.command == "index" else NO_EVIDENCE)
        return

    with KnowledgeIndex.open(database) as index:
        if args.command == "index":
            if args.operation == "remove":
                index.remove(args.file)
                print("Removed the source from the index.")
            elif args.operation == "embed":
                _embed_index(index)
            else:
                sources = index.list_sources()
                for path, count in sources:
                    _print_safe_text(f"{path} ({count} passages)")
                if not sources:
                    print("No indexed sources.")
            return
        passages = (_semantic_passages(index, args.question) if args.mode == "semantic"
                    else index.search(args.question))

    if not passages:
        print(NO_EVIDENCE)
    elif args.command == "search":
        citations = tuple(Citation(number, item) for number, item in enumerate(passages, 1))
        _print_citations(citations, excerpts=True)
    else:
        with LocalLlama() as engine:
            answer = answer_from_passages(engine, args.question, passages)
        _print_safe_text(answer.text)
        _print_citations(answer.citations, excerpts=answer.status == "excerpts")


def _run_simulated_call(args: argparse.Namespace) -> None:
    if args.wav is not None and not args.audio:
        raise SimulatedAudioError("Use --audio with --wav to save a simulated recording.")
    metrics = None
    if args.audio:
        report, metrics = simulate_audio_call(args.scenario, args.wav)
    else:
        report = simulate_call(args.scenario)
    _print_simulated_call(args, report, metrics)


def _run_simulated_outbound_call(args: argparse.Namespace) -> None:
    preview = preview_outbound_call(args.scenario)
    print(f"Llamada saliente simulada\nDestino | {preview.contact}\nMotivo | {preview.purpose}", file=sys.stderr)
    print("Escribe MARCAR para confirmar o pulsa Enter para cancelar.", file=sys.stderr, flush=True)
    try:
        confirmed = input().strip() == "MARCAR"
    except EOFError:
        confirmed = False
    report, metrics = simulate_outbound_audio_call(preview, confirmed, args.wav)
    _print_simulated_call(args, report, metrics, preview)


def _print_simulated_call(
    args: argparse.Namespace, report: CallReport, metrics: AudioMetrics | None, outbound: OutboundPreview | None = None,
) -> None:
    if args.json:
        result = {"simulation": args.scenario, **asdict(report)}
        if outbound is not None:
            result["outbound_preview"] = asdict(outbound)
        if metrics is not None:
            result["audio"] = asdict(metrics)
        print(json.dumps(result, ensure_ascii=True))
        return

    direction = "outbound" if outbound is not None else "inbound"
    print(f"Simulated {direction} call | {args.scenario}")
    for item in report.audit:
        print(f"{item.sequence:>2} | {item.event} | {item.outcome}")
        if item.outcome == "ai_disclosed" and report.disclosure:
            _print_safe_text(f"     Kira> {report.disclosure}")
    print(f"Outcome: {report.state}")
    if metrics is not None:
        print(f"Synthetic audio: {metrics.audio_seconds:.2f} s | "
              f"Synthesis: {metrics.synthesis_seconds:.2f} s | Transcription: {metrics.transcription_seconds:.2f} s")
        if args.wav is not None and metrics.audio_seconds:
            _print_safe_text(f"Saved synthetic audio: {args.wav}")
    if report.state != CallState.COMPLETED:
        return
    print("Transcript:")
    for number, text in enumerate(report.transcript, start=1):
        _print_safe_text(f"  {number} | {text}")
    print("Summary excerpts:")
    for item in report.summary:
        _print_safe_text(f"  {item.line} | {item.text}")
    print("Suggested tasks (review only):")
    for item in report.suggestions:
        _print_safe_text(f"  {item.line} | {item.action} | {item.owner or 'unspecified'} | {item.deadline or 'unspecified'}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=LOCAL_ROOT / "history.sqlite3")
    parser.add_argument("--knowledge-db", type=Path, default=LOCAL_ROOT / "knowledge.sqlite3")
    parser.add_argument("--memory-db", type=Path, default=LOCAL_ROOT / "memory.sqlite3")
    parser.add_argument("--reminder-db", type=Path, default=LOCAL_ROOT / "reminders.sqlite3",
                        help="path to the local reminders and tasks database")
    commands = parser.add_subparsers(dest="command", required=True)
    chat = commands.add_parser("chat", help="start a chat with the local model")
    retention = chat.add_mutually_exclusive_group()
    retention.add_argument("--save", action="store_true", help="save this new session locally")
    retention.add_argument("--resume", metavar="SESSION_ID", help="resume a saved session")
    chat.add_argument("--memory", action="store_true", help="use relevant personal memory in this chat")
    commands.add_parser("history", help="list saved sessions")
    show = commands.add_parser("show", help="show a saved transcript")
    show.add_argument("session_id")
    delete = commands.add_parser("delete", help="delete a saved transcript")
    delete.add_argument("session_id")
    delete.add_argument("--confirm", action="store_true", required=True)
    memory = commands.add_parser("memory", help="manage personal memories")
    memory_operations = memory.add_subparsers(dest="operation", required=True)
    set_memory = memory_operations.add_parser("set", help="save or update a short fact or preference")
    set_memory.add_argument("label")
    set_memory.add_argument("value")
    memory_operations.add_parser("list", help="list memory labels")
    memory_operations.add_parser("show", help="show a memory value").add_argument("label")
    remove_memory = memory_operations.add_parser("remove", help="remove a personal memory")
    remove_memory.add_argument("label")
    remove_memory.add_argument("--confirm", action="store_true", required=True)
    reminder = commands.add_parser("reminder", help="schedule and receive local reminders")
    reminder_operations = reminder.add_subparsers(dest="operation", required=True)
    add_reminder = reminder_operations.add_parser("add", help="schedule a one-time reminder")
    add_reminder.add_argument("text")
    deadline = add_reminder.add_mutually_exclusive_group(required=True)
    deadline.add_argument("--in", dest="duration", help="positive duration, for example 5m")
    deadline.add_argument("--at", help="ISO date and time with a UTC offset")
    reminder_operations.add_parser("list", help="list reminders and their states")
    cancel_reminder = reminder_operations.add_parser("cancel", help="cancel a pending reminder")
    cancel_reminder.add_argument("reminder_id")
    reminder_operations.add_parser("watch", help="show due reminders while this terminal is open")
    reminder_operations.add_parser("inbox", help="list recorded reminder notifications")
    task = commands.add_parser("task", help="manage local tasks and optional reminders")
    task_operations = task.add_subparsers(dest="operation", required=True)
    add_task = task_operations.add_parser("add", help="create a task")
    add_task.add_argument("title")
    task_deadline = add_task.add_mutually_exclusive_group()
    task_deadline.add_argument("--due-in", help="positive duration, for example 2d")
    task_deadline.add_argument("--due-at", help="ISO date and time with a UTC offset")
    add_task.add_argument("--remind", action="store_true", help="schedule one reminder at the deadline")
    list_tasks = task_operations.add_parser("list", help="list open tasks and show which are overdue")
    list_tasks.add_argument("--all", action="store_true", dest="include_completed", help="include completed tasks")
    done_task = task_operations.add_parser("done", help="mark a task complete")
    done_task.add_argument("task_id")
    extract_tasks = task_operations.add_parser("extract", help="preview task suggestions from a local note")
    extract_tasks.add_argument("source", type=Path, help="an explicitly selected UTF-8 .txt or .md note")
    extract_tasks.add_argument("--mode", choices=("rules", "model"), default="rules",
                               help="use rules (default) or the experimental local model")
    mail = commands.add_parser("mail", help="review email and preview replies or tasks")
    mail_operations = mail.add_subparsers(dest="operation", required=True)
    inspect_message = mail_operations.add_parser("inspect", help="show headers and the plain-text body")
    inspect_message.add_argument("source", type=Path, help="an explicitly selected local .eml file")
    inspect_message.add_argument("--actions", action="store_true", help="preview rule-based task suggestions")
    classify_message = mail_operations.add_parser("classify", help="preview a triage label and its evidence")
    classify_message.add_argument("source", type=Path, help="an explicitly selected local .eml file")
    summarize_message = mail_operations.add_parser("summarize", help="preview short excerpts with source line numbers")
    summarize_message.add_argument("source", type=Path, help="an explicitly selected local .eml file")
    draft_message = mail_operations.add_parser("draft", help="preview a reply using the local model")
    draft_source = draft_message.add_mutually_exclusive_group(required=True)
    draft_source.add_argument("source", nargs="?", type=Path, help="an explicitly selected local .eml file")
    draft_source.add_argument("--gmail-id", metavar="MESSAGE_ID", help="the Message ID from mail inbox")
    draft_message.add_argument("--instruction", required=True, help="what the reply should say")
    inbox = mail_operations.add_parser("inbox", help="list Gmail inbox headers with browser consent")
    inbox.add_argument("--limit", type=int, choices=range(1, MAX_INBOX_RESULTS + 1), default=MAX_INBOX_RESULTS)
    acknowledge = mail_operations.add_parser("acknowledge", help="preview a receipt acknowledgement from Gmail headers")
    commitments = mail_operations.add_parser("commitments", help="choose a recent Gmail message and preview tasks")
    commitments.add_argument("--save", action="store_true", help="offer to save one selected task after confirmation")
    read_message = mail_operations.add_parser("read", help="read a selected Gmail message with browser consent")
    read_message.add_argument("message_id", metavar="MESSAGE_ID", help="the Message ID from mail inbox")
    read_message.add_argument("--classify", action="store_true", help="show the triage label and evidence")
    read_message.add_argument("--summary", action="store_true", help="show short excerpts with source line numbers")
    for gmail_command in (inbox, acknowledge, commitments, read_message, draft_message):
        gmail_command.add_argument("--client-config", type=Path, default=LOCAL_ROOT / "gmail-client.json",
                                   help="Google Desktop app JSON, defaults to .local/gmail-client.json")
    call = commands.add_parser("call", help="run synthetic telephony scenarios")
    call_operations = call.add_subparsers(dest="operation", required=True)
    simulate = call_operations.add_parser("simulate", help="simulate an inbound call without a provider")
    simulate.add_argument("--scenario", choices=SCENARIOS, default="granted")
    simulate.add_argument("--json", action="store_true", help="print the report as JSON")
    simulate.add_argument("--audio", action="store_true", help="use the local voice and Whisper on synthetic call audio")
    simulate.add_argument("--wav", type=Path, help="save the released synthetic audio to a new local WAV file")
    outbound = call_operations.add_parser("simulate-outbound", help="confirm and simulate an outbound call with local audio")
    outbound.add_argument("--scenario", choices=OUTBOUND_SCENARIOS, default="answered")
    outbound.add_argument("--json", action="store_true", help="print the report as JSON")
    outbound.add_argument("--wav", type=Path, help="save the released synthetic audio to a new local WAV file")

    index = commands.add_parser("index", help="manage indexed text documents")
    operations = index.add_subparsers(dest="operation", required=True)
    add = operations.add_parser("add", help="index or refresh explicitly selected files")
    add.add_argument("files", type=Path, nargs="+")
    operations.add_parser("list", help="list indexed sources")
    operations.add_parser("embed", help="build missing embeddings for indexed passages")
    remove = operations.add_parser("remove", help="remove a source from the index")
    remove.add_argument("file", type=Path)
    remove.add_argument("--confirm", action="store_true", required=True)
    for command, description in (("search", "show ranked document passages"),
                                 ("ask", "answer a question about indexed documents")):
        documents = commands.add_parser(command, help=description)
        documents.add_argument("--mode", choices=("lexical", "semantic"), default="lexical")
        documents.add_argument("question")
    args = parser.parse_args(argv)

    try:
        if args.command == "chat":
            run_chat(args.database, save=args.save, resume=args.resume,
                     memory_database=args.memory_db if args.memory else None)
        elif args.command == "memory":
            _run_memory(args)
        elif args.command == "reminder":
            _run_reminders(args)
        elif args.command == "task":
            _run_tasks(args)
        elif args.command == "mail":
            _run_mail(args)
        elif args.command == "call":
            if args.operation == "simulate-outbound":
                _run_simulated_outbound_call(args)
            else:
                _run_simulated_call(args)
        elif args.command in ("index", "search", "ask"):
            _run_knowledge(args)
        elif not args.database.is_file():
            if args.command == "history":
                print("No saved sessions.")
            else:
                raise HistoryError("Saved session not found.")
        else:
            with History.open(args.database) as store:
                if args.command == "history":
                    print("Session ID                        Updated (UTC)        Turns")
                    for session_id, updated_at, count in store.list_sessions():
                        print(f"{session_id}  {updated_at}  {count:>5}")
                elif args.command == "show":
                    for turn in store.load(args.session_id, "show").turns:
                        print(f"You> {turn.user}\nAssistant> {turn.assistant}")
                elif args.command == "delete":
                    store.delete(args.session_id)
                    print("Saved session deleted.")
    except (ExtractionError, GmailError, HistoryError, InferenceError, KnowledgeError, MailError, MemoryStoreError,
            ReminderError, SimulatedAudioError, TaskError, OSError, sqlite3.Error) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        message = {"reminder": "Reminder watcher stopped.", "call": "Call simulation stopped."}.get(args.command, "Chat closed.")
        print(f"\n{message}", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
