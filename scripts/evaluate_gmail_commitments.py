"""Score the Gmail commitment rules against labeled Spanish email bodies."""

import json
from pathlib import Path

from scripts.evaluate_commitments import evaluate
from src.assistant.commitments import extract_mail_commitments


FIXTURE = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "gmail_commitments_es_v1.json"


def main() -> None:
    messages = json.loads(FIXTURE.read_text(encoding="utf-8"))
    print(json.dumps(evaluate(extract_mail_commitments, messages), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
