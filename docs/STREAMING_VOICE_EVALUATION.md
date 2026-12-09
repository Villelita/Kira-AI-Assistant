# Progressive spoken replies evaluation

## Setup and method

The dashboard can play phrases from a live text reply when the owner selects Send and listen. Qwen generates the answer on six CPU threads while one Supertonic job uses two CPU threads. Both engines use the previously pinned local assets. The measured environment is Windows 11 Home x64, Intel Core i5-12500H, CPython 3.12.16, Node.js 24.22.3, and Edge 158.0.4370.61. [Chat engine and prompt settings](CHAT_STREAMING_EVALUATION.md) · [Speech engine and model settings](SPEECH_SYNTHESIS_EVALUATION.md)

The browser test uses the same synthetic Spanish planning question in both modes. For complete-reply playback, it adds the time for the buffered text request and the time from Listen to the first scheduled audio source for the identical text. The sum excludes time spent reading the answer or choosing Listen. For progressive playback, it measures from Send and listen to the first scheduled clip and checks that the client has yet to receive the text completion event. It compares the completed text with the buffered answer. Scheduled gaps measure time between the end of one decoded clip and the start of the next. They exclude silences generated within each clip. An additional long request tests Stop during audible playback. Observations use a 40 ms browser polling interval. The test also runs Whisper on the public Spanish FLEURS fixture and uses synthetic task and Gmail data. [FLEURS provenance](VOICE_EVALUATION.md)

## Observed results

| Browser observation | Result |
| --- | ---: |
| Buffered text and then Listen, excluding review time | 34.96 s to first audio |
| Send and listen | 10.29 s to first audio |
| Progressive clips | 7 |
| Largest scheduling gap between clips | 0.00 s at reported precision |
| Stop to completed cancellation | 0.23 s |

The progressive response started playback before the text completion event. The completed text matched the buffered reply. During the separate Stop test, the browser closed its audio context before the first poll following the click, and the next text request completed. The synthetic and unit tests covered cancellation, abbreviation and decimal handling, output order, an unavailable speech engine, and preservation of chat text when synthesis fails.

The timings describe a single run with one longer Spanish response. The test measured Web Audio source scheduling on a headless browser. Physical speaker latency, perceived naturalness, and peak memory during simultaneous inference remain unmeasured. The same synthesis backend was separately exercised in English during the browser run.

## Reproduce

Set up the installed local models and public WAV as described in the [speech synthesis evaluation](SPEECH_SYNTHESIS_EVALUATION.md#reproduce). Run from the project root.

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
node --test tests/browser/dashboard.mjs

$env:DASHBOARD_VOICE_FIXTURE = '.local/voice-eval/fleurs_es_419_test_4963359825952343829.wav'
$env:DASHBOARD_REAL_CHAT = '1'
$env:DASHBOARD_REAL_SPEECH = '1'
node --test tests/browser/dashboard.mjs
Remove-Item Env:DASHBOARD_VOICE_FIXTURE, Env:DASHBOARD_REAL_CHAT, Env:DASHBOARD_REAL_SPEECH
```
