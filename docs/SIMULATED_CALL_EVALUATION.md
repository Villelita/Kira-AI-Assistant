# Simulated inbound call evaluation

This report covers the original text-only run. The later [audio evaluation](SIMULATED_CALL_AUDIO_EVALUATION.md) records the real local speech engines and synthetic audio results.

## Scope

The first Phase 5 increment replays built-in Spanish dialogue and events through the inbound consent state machine. The caller is one of two fictitious contact identifiers, and the only allowed direction is inbound. An approved contact must receive the AI disclosure and then grant consent in a distinct event. Spoken-looking text in a dialogue event cannot grant consent. The simulator releases a transcript only after the authorized caller grants consent and the call ends normally. A decline, withdrawal, unauthorized caller, missing consent, or disconnection yields a decision-only report.

The state machine rejects gaps in the event sequence and ignores stale or duplicate deliveries. It assembles an extractive summary of up to three distinct source lines and calls the existing Spanish rules to propose up to six evidence-linked tasks. The fixtures exercise one labeled commitment. This increment uses scripted text and neither measures speech recognition nor evaluates summary or extraction quality on real calls.

The simulation uses no provider, account, microphone, audio, or network. The transient audit contains event sequence, kind, state, and outcome. It contains no contact IDs or dialogue. No task, consent, audit, or transcript records are written to a database or file by the simulator. Copying or redirecting the terminal output is an explicit caller action.

## Observed results

On December 18, 2026, seven separate CLI processes ran on Windows using Python 3.12.16. They used the versioned built-in fixtures, temporary database paths, and no external services. Timings include process startup and JSON output. No database or transcript file was created.

| Scenario | End state | Transcript lines | Summary excerpts | Task suggestions | Elapsed |
| --- | --- | ---: | ---: | ---: | ---: |
| `granted` | Completed | 2 | 2 | 1 | 544 ms |
| `declined` | Declined | 0 | 0 | 0 | 523 ms |
| `withdrawn` | Withdrawn | 0 | 0 | 0 | 518 ms |
| `unauthorized` | Unauthorized | 0 | 0 | 0 | 437 ms |
| `disconnected` | Disconnected | 0 | 0 | 0 | 541 ms |
| `duplicates` | Completed | 2 | 2 | 1 | 576 ms |
| `no-consent` | Ended without consent | 0 | 0 | 0 | 544 ms |

For `granted` and `duplicates`, the only task matched the labeled source, owner Irene, and the relative deadline `mañana`. The replayed and clean scenarios yielded the same content. Automated tests verified that early consent, instruction-like dialogue, arbitrary input paths, and oversized or multiline utterances cannot change the intended workflow.

All 270 application tests and 27 research tests passed, including six new tests for the simulator and its CLI entry point.

## Reproduce

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m src.assistant call simulate --scenario granted
& .\.venv\Scripts\python.exe -B -X utf8 -m src.assistant call simulate --scenario withdrawn --json
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
```
