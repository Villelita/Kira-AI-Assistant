# Local chat streaming evaluation

## Setup and method

The dashboard shows fragments from `llama-completion` while the model generates a reply. Stop signals the active local process and keeps the draft available. The complete reply is the version recorded in conversation context. A stopped preview is temporary and cannot be sent to synthesis as a completed answer.

Evaluation uses Windows 11 Home x64, an Intel Core i5-12500H, CPython 3.12.16, Node.js 24.22.3, and Microsoft Edge 158.0.4370.61. The existing `llama.cpp` b13045 console tools run Qwen2.5-1.5B-Instruct Q4_K_M on six CPU threads with a 2,048-token context, up to 256 output tokens, temperature 0, and seed 42. The runner starts fresh tokenization and generation processes for each request. Both modes use the same model, prompt formatting, and decoding options. [Local chat setup and prior evaluation](DASHBOARD_CHAT_EVALUATION.md)

The real-model browser test uses a synthetic question asking for six detailed weekly planning tips with examples. It sends the question with empty history through the buffered endpoint and then through the streaming UI. The test compares the completed texts and records the time to the first visible fragment and the complete streamed turn. It uses a separate long prompt for cancellation and measures from the Stop click until the status appears after process cleanup. Browser observations are polled at 40 ms intervals. The full workflow also uses the existing public FLEURS fixture and synthetic task and Gmail data. [FLEURS provenance](VOICE_EVALUATION.md)

## Observed results

| Browser observation | Time |
| --- | ---: |
| Buffered long reply visible | 12.27 s |
| First visible fragment of the streamed long reply | 2.39 s |
| Complete streamed long reply | 12.47 s |
| Stop click to cancellation acknowledgement | 0.23 s |

Both paths returned the same completed text. The cancellation check confirmed that part of the reply was visible before stopping, the draft remained editable, the partial turn stayed outside the conversation, and the next request completed. The synthetic test also stopped a request before its start event reached the browser. Unit tests covered split UTF-8, the console end marker, cancellation of a sleeping child process, stream errors, session checks, and mismatched run IDs.

These figures describe one browser run and one long comparison prompt. Streaming changed when text first appeared in this run. Model throughput, peak memory under other workloads, and progressive audio playback need separate measurements.

## Reproduce

Prepare the portable text model, Whisper, the public WAV, and the optional speech synthesis assets using the [speech synthesis setup](SPEECH_SYNTHESIS_EVALUATION.md#reproduce). Run from the project root.

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
node --test tests/browser/dashboard.mjs

$env:DASHBOARD_VOICE_FIXTURE = '.local/voice-eval/fleurs_es_419_test_4963359825952343829.wav'
$env:DASHBOARD_REAL_CHAT = '1'
$env:DASHBOARD_REAL_SPEECH = '1'
node --test tests/browser/dashboard.mjs
Remove-Item Env:DASHBOARD_VOICE_FIXTURE, Env:DASHBOARD_REAL_CHAT, Env:DASHBOARD_REAL_SPEECH
```
