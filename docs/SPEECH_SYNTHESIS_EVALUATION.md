# Local speech synthesis evaluation

## Setup and scope

The dashboard reads a selected chat reply in Spanish or English after the owner chooses Listen. Playback is interruptible and uses the same local access boundary as chat and transcription.

The evaluation uses Windows 11 Home x64, an Intel Core i5-12500H, CPython 3.12.16, Node.js 24.22.3, and Microsoft Edge 158.0.4370.61. Supertonic 3 INT8 uses two CPU threads, eight generation steps, speaker ID 0, and speed 1.0. It produces 44,100 Hz mono WAV. The Sherpa ONNX and Sherpa ONNX Core versions are both `2.0.4` and their Windows wheel hashes are recorded in `uv.lock`. The setup script verifies the 128,774,318-byte release archive against SHA-256 `82fa96f91c4ef8abaae3a14a3f4153facf88bed821d1f7331cec2700f432c427`. [Supertonic INT8 configuration](https://k2-fsa.github.io/sherpa/onnx/tts/supertonic.html)

Sherpa ONNX publishes its engine under Apache-2.0. Supertone publishes the model under OpenRAIL-M. Model and runtime downloads stay outside version control. Document these terms when assessing redistribution. [Sherpa ONNX license](https://github.com/k2-fsa/sherpa-onnx/blob/v2.0.4/LICENSE) · [Supertonic 3 model license](https://huggingface.co/Supertone/supertonic-3/blob/main/LICENSE)

The browser scenario uses the public FLEURS Spanish WAV from the speech recognition evaluation and synthetic chat, task, and Gmail content. For the real-engine run, Qwen generates the meeting replies used for TTS and the browser runs through Whisper, Qwen, and Supertonic in sequence. Listen-to-playback time includes the request, a fresh model worker, decoding the WAV in Web Audio, and starting the browser audio source. Headless playback measures the browser audio pipeline and excludes the physical speakers. [FLEURS clip provenance](VOICE_EVALUATION.md)

## Observed results

| Language | Listen to browser playback | Synthesis outside the browser | Resulting audio | Real-time factor |
| --- | ---: | ---: | ---: | ---: |
| Spanish | 2.84 s | 3.65 s | 4.90 s | 0.74 |
| English | 2.99 s | 2.74 s | 4.66 s | 0.59 |

The first column records one short reply per language in the real-engine browser test. The stand-alone measurements each use a single synthesis request for a short greeting followed by a meeting time. The real-time factor is synthesis wall time divided by audio duration. The factors below 1 indicate that those particular clips were generated faster than their playback duration. Whisper recovered the meeting day and time from both generated clips in an additional intelligibility check. It rendered the name as `Keira` in English and wrote the English time as digits. This check relied on automatic transcription and did not score pronunciation or naturalness.

The browser tests confirmed playback only after a click, stopping during playback, automatic interruption when recording starts, and continued access to the text reply when synthesis assets are missing. They also covered Tasks and Gmail against synthetic data. Starting the microphone also discards a pending speech response in the browser, while the synthesis worker can finish within its deadline. Peak RAM, physical speakers, and longer replies remain unmeasured.

## Reproduce

Prepare [Whisper and the public WAV](VOICE_EVALUATION.md#reproduce), [the local chat model](../README.md#run-the-local-text-assistant), and [the optional synthesis dependencies](../README.md#listen-to-a-chat-reply). Run these commands from the project root.

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
node --test tests/browser/dashboard.mjs

$env:DASHBOARD_VOICE_FIXTURE = '.local/voice-eval/fleurs_es_419_test_4963359825952343829.wav'
$env:DASHBOARD_REAL_CHAT = '1'
$env:DASHBOARD_REAL_SPEECH = '1'
node --test tests/browser/dashboard.mjs
Remove-Item Env:DASHBOARD_VOICE_FIXTURE, Env:DASHBOARD_REAL_CHAT, Env:DASHBOARD_REAL_SPEECH
```

For the stand-alone timings, compare one request per language from the same environment.

```powershell
$probe = @'
import io
import wave
from time import perf_counter
from src.assistant.speech import LocalSpeech

inputs = {
    'es': 'Hola, soy Kira. Tu reunión es el martes a las nueve y media.',
    'en': 'Hello, I am Kira. Your meeting is on Tuesday at nine thirty.',
}
engine = LocalSpeech()
for language, text in inputs.items():
    start = perf_counter()
    wav = engine.synthesize(text, language)
    elapsed = perf_counter() - start
    with wave.open(io.BytesIO(wav), 'rb') as recording:
        duration = recording.getnframes() / recording.getframerate()
    print(f'{language}: {elapsed:.2f} s synthesis, {duration:.2f} s audio, RTF {elapsed / duration:.2f}')
'@
& .\.venv\Scripts\python.exe -B -X utf8 -c $probe
```
