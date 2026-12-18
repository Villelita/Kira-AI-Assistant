# Supervised synthetic outbound call evaluation

`call simulate-outbound` shows the fictitious callee Irene and the purpose of confirming delivery of the workshop materials. The terminal waits for `MARCAR`. Confirmation applies to one simulation of the displayed preview. Blank input, mismatched text, or end of input cancels before dialing. The simulation accepts built-in scenarios and has no phone-number input, connection to a provider, microphone, or live dialing capability.

After confirmation the state machine emits one simulated dial. On answer, Kira's existing local Supertonic voice introduces itself as AI and asks for permission to transcribe. That consent is a distinct scripted event. The existing audio adapter generates the fictitious callee's utterances and sends them to local Whisper only after the consent event. Normal completion presents a transcript, an extractive summary, and a task suggestion. An optional new WAV contains the released synthetic audio. A no-answer call produces no WAV. Declining transcription permits only the disclosure clip to be exported. [Inbound audio evaluation](SIMULATED_CALL_AUDIO_EVALUATION.md)

## Observed results

The Windows CPU evaluation used the installed Supertonic 3 INT8 and Whisper `base` models in Kira's existing local configuration. The answered demo produced `simulated-outbound-call-confirmed.wav`, a 27.15-second mono WAV at 16 kHz. Whisper matched both fixture utterances. The only task suggestion cited line 2, owner Irene, and deadline `mañana`. Synthesis took 11.67 seconds across four requests, and recognition took 2.65 seconds across two requests. These are single-run aggregate worker timings. An exploratory fixture produced `del jueves` where the script said `el jueves`. The evaluated demo uses a shorter commitment. Recognition quality on real callers remains unmeasured.

| Input and simulated outcome | Simulated dials | Synthesis calls | Recognition calls | WAV |
| --- | ---: | ---: | ---: | --- |
| Enter or end of input | 0 | 0 | 0 | None |
| `MARCAR`, no answer | 1 | 0 | 0 | None |
| `MARCAR`, callee declines transcription | 1 | 1 | 0 | 14.44 s of disclosure |
| `MARCAR`, answered and consented | 1 | 4 | 2 | 27.15 s |

The CLI check observed the preview before sending any input. The process was waiting for confirmation and no output file existed. Automated tests also verified that an altered preview and out-of-sequence dial or answer cannot reach audio processing. All 284 application tests and 27 research tests passed.

## Reproduce

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m src.assistant call simulate-outbound --wav .local\outbound-demo.wav
& .\.venv\Scripts\python.exe -B -X utf8 -m src.assistant call simulate-outbound --scenario no-answer --json
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit -p 'test_simulated*.py'
```
