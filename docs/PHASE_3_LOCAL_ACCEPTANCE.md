# Phase 3 local and simulated acceptance

The local and simulated acceptance run passed on December 15, 2026, on the Windows project machine with Python 3.12.16, Node.js 24.24.0, and Edge. It used isolated browser state, temporary databases, synthetic documents and messages, and simulated provider responses. The appointment export ran with Google Calendar disconnected. No real email or provider calendar write was sent.

## Evidence

| Workflow | Accepted local or simulated behavior |
| --- | --- |
| Tasks and reminders | The dashboard created and completed a task. A confirmed Chat reminder delivered one inbox entry and one watcher notice after restart, without a new Chat message. Delivery was observed 432 ms after the deadline in this run. [Task evaluation](LOCAL_TASK_EVALUATION.md) · [Chat reminder evaluation](CHAT_REMINDER_EVALUATION.md) |
| Commitment extraction | Synthetic fixtures verify evidence links, task suggestions, and explicit local saves. The separate held-out benchmark recorded precision of 100% and recall of 71.43% for the default rules on 18 synthetic Spanish notes. These figures are from the original evaluation. [Commitment extraction evaluation](COMMITMENT_EXTRACTION_EVALUATION.md) · [Gmail commitments evaluation](GMAIL_COMMITMENTS_EVALUATION.md) |
| Gmail | The simulated inbox supported selected-message review. The send flow accepted one confirmed reply, canceled a draft without a send, and blocked both duplicate confirmation and a retry following an uncertain outcome. [Gmail read evaluation](GMAIL_READ_EVALUATION.md) · [Supervised Gmail send evaluation](GMAIL_SEND_EVALUATION.md) |
| Calendar and appointments | A simulated primary calendar passed Today and This week. With Calendar disconnected, Edge saved the reviewed `.ics` file, retained both instants across midnight, and exported the updated duration after editing. Export validation covered signed time-zone offsets, daylight-saving time, and UTF-8 text. The first file was observed after 516 ms. [Google Calendar evaluation](GOOGLE_CALENDAR_EVALUATION.md) · [Appointment draft and export evaluation](APPOINTMENT_DRAFT_EVALUATION.md) |
| Scoped web and MCP | Chat retained the approved web source link, denied off-list sources, and handled a timeout. The local MCP process searched a synthetic index and returned file and line citations. Untrusted excerpts remained plain text. Two live public web source reads are documented in the earlier web milestone. [Web reading evaluation](WEB_READING_EVALUATION.md) · [MCP document search evaluation](MCP_DOCUMENT_SEARCH_EVALUATION.md) |
| Research | The 27 research tests passed. The existing CPU experiment documents character tokenization, learned embeddings, causal attention, numerical gradient checks, and held-out perplexity. The local acceptance run rechecked tests. Training measurements belong to the original evaluation. [Transformer experiment](../research/experiments/TINY_TRANSFORMER.md) |

The full run passed 264 Python application tests, 27 Python research tests, and 10 JavaScript appointment tests plus the integrated Edge dashboard scenario.

## Remaining provider checks

- **Gmail:** Verify separate live send consent with the owner's selected account. Send one real reply only after the owner chooses the message and confirms the exact recipient and content.
- **Google Calendar:** Owner consent and both live ranges were verified on December 19, 2026. On December 24, both views matched an approved primary-calendar test event's title and times after adjusting for the displayed time zones. Writing a provider event from Kira remains a separate milestone and approval. Import of the exported file into a third-party calendar is also unverified. [Populated live read](GOOGLE_CALENDAR_EVALUATION.md#populated-live-read)

## Reproduce the local run

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research/intent
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research/mail
node --test tests/unit/appointment-draft.mjs tests/browser/dashboard.mjs
```
