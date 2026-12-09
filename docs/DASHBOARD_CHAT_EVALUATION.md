# Dashboard conversation evaluation

## Workflow and setup

The user records a phrase, opens the transcript in the Chat tab, reviews the editable text, and sends it for a local reply. Follow-up questions reuse recent completed exchanges. The interface also accepts typed messages and clears the conversation on reload.

The evaluation used Windows 11 Home x64, an Intel Core i5-12500H, CPython 3.12.16, Node.js 24.22.3, and Microsoft Edge 158.0.4370.61. Both native engines ran on six CPU threads. Whisper used portable `whisper.cpp` b5907 with the multilingual `base` model and Spanish selected. Chat used the `llama-tokenize` and `llama-completion` executables from `llama.cpp` b13045 with Qwen2.5-1.5B-Instruct Q4_K_M, a 2,048-token context, 256 output tokens, temperature 0, and seed 42. The browser renders the complete reply. Its measured reply time includes local token counting, process startup, and model loading on every request.

The initial real-model attempt transcribed the recording but could not start `llama-server` (`0xC0E90002`). The Windows Code Integrity log recorded event 3077 for `llama-server-impl.dll`. The bundled console tools executed successfully under the existing policy and provide local text inference for the dashboard. [Microsoft App Control event reference](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/app-control-for-business/operations/event-id-explanations)

The recording is the public Spanish FLEURS test clip `4963359825952343829`, distributed under CC BY 4.0. The test feeds its 16 kHz PCM WAV into the browser's simulated microphone. To exercise the editing step and make the follow-up deterministic to score, the test replaces the transcript with a synthetic workshop key and asks the model to recall it on the next turn. Gmail and task data are synthetic. [Audio provenance and pinned download instructions](VOICE_EVALUATION.md#reproduce)

## Observed results

| Interval in Edge | Observed time |
| --- | ---: |
| Stop recording to visible Whisper transcript | 1.67 s |
| Send edited message to visible Qwen reply | 2.56 s |
| Send follow-up to visible contextual reply | 2.80 s |

The real-model test found the expected recognized phrase, confirmed that neither recording nor opening the draft triggered chat, and verified that Qwen recalled the workshop key on the follow-up. A competing voice request received `409` while chat held the local inference slot. The synthetic browser run exercised error recovery with the draft preserved, plain-text rendering, reload, navigation, tasks, and Gmail. These timings describe a single run with short prompts. The physical microphone, longer replies, and simultaneous native inference resource use remain unmeasured.

## Reproduce

Prepare the portable engines and the public WAV using the setup and download commands in the [local speech evaluation](VOICE_EVALUATION.md#reproduce) and the [local text setup](../README.md#run-the-local-text-assistant). Run from the project root.

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
node --test tests/browser/dashboard.mjs

$env:DASHBOARD_VOICE_FIXTURE = '.local/voice-eval/fleurs_es_419_test_4963359825952343829.wav'
$env:DASHBOARD_REAL_CHAT = '1'
node --test tests/browser/dashboard.mjs
Remove-Item Env:DASHBOARD_VOICE_FIXTURE, Env:DASHBOARD_REAL_CHAT
```
