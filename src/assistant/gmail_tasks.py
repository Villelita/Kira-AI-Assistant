"""Shared task preparation and storage for explicitly reviewed Gmail suggestions."""

import re
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from .commitments import Candidate
from .reminders import ReminderError, absolute_deadline
from .tasks import Task, TaskStore


def suggested_deadline(deadline: str | None) -> datetime | None:
    if deadline is not None:
        try:
            return absolute_deadline(deadline)
        except ReminderError:
            pass
    return None


def gmail_task_title(candidate: Candidate) -> str:
    return re.sub(r"[\x00-\x1f\x7f-\x9f]", "", " ".join(candidate.action.split())).strip()


def save_gmail_task(
    database: Path, candidate: Candidate, *, message_id: str, content_digest: bytes,
) -> tuple[Task, bool]:
    """Persist one candidate after the caller has collected an explicit confirmation."""
    origin = f"gmail:{message_id}:{candidate.line}:".encode("utf-8")
    fingerprint = sha256(origin + content_digest).hexdigest()
    with TaskStore.open(database, writable=True) as store:
        return store.add_from_source(gmail_task_title(candidate), datetime.now(UTC), fingerprint=fingerprint,
                                     due=suggested_deadline(candidate.deadline))
