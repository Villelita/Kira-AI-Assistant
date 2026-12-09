# Local speech transcription evaluation

The first voice milestone records a short utterance after an explicit action and displays its transcript in the local dashboard. This establishes a speech recognition baseline for later model comparisons and conversation latency measurements.

## Environment and method

The test ran on Windows 11 Home x64, CPython 3.12.16, and an Intel Core i5-12500H. Browser checks used Microsoft Edge 158.0.4370.61 and Node.js 24.22.3. Portable `whisper.cpp` b5907 ran the multilingual Whisper `base` model on six CPU threads with a separate process for each request. The decoder received the language explicitly. The engine archive and model matched the SHA-256 digests pinned in the setup script. [Engine release](https://github.com/ggml-org/whisper.cpp/releases/tag/b5907) · [Multilingual model](https://huggingface.co/ggerganov/whisper.cpp/blob/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-base.bin)

The four clips are public read speech from the FLEURS test split, distributed under CC BY 4.0. The fixture mirror re-encoded these WAV files as 16 kHz mono 16-bit PCM without trimming. Reference text comes from the upstream test TSV. The evaluator uses word-level Levenshtein distance divided by the total number of reference words. Text is normalized to NFC, case folded, and split into words, preserving accent marks and internal apostrophes. Written times and phrases such as `11:35` and `once treinta y cinco` can score differently. [FLEURS dataset](https://huggingface.co/datasets/google/fleurs) · [Audio fixture provenance](https://huggingface.co/datasets/podscripter-project/test-fixtures/tree/6e1c1eced6e68bb35b1f1d89c56478229201a2f7)

## Observed results

The API timing measures one authenticated loopback request per clip, from sending the WAV to receiving the response. It includes native process startup and model loading. The Spanish clips ran first, in the order below.

| Language | FLEURS utterance ID | Audio | API | Word edits / reference words |
| --- | --- | ---: | ---: | ---: |
| Spanish (`es_419`) | `10931675615482490825` | 8.64 s | 6.38 s | 5 / 15 |
| Spanish (`es_419`) | `4963359825952343829` | 13.44 s | 2.58 s | 2 / 29 |
| Spanish (`es_419`) | `5047945814639237534` | 9.12 s | 2.23 s | 7 / 19 |
| English (`en_us`) | `3529855487992513201` | 5.64 s | 2.08 s | 0 / 14 |

The aggregate Spanish WER was **22.2%** (14 edits across 63 reference words). The English smoke test matched all **14** reference words. The browser test also passed with the real engine and the second Spanish clip injected as a microphone input. From clicking Stop to seeing the transcript took **4.47 seconds** in that run, including browser encoding, the local request, and rendering. The test checked the recognized phrase and exercised the existing task and Gmail workflows against synthetic data.

The automated checks also covered microphone denial, cancellation without an audio upload, stopping the media tracks, language selection at the start of recording, plain-text rendering, silent and malformed inputs, missing assets, and bounded engine execution. The physical microphone, conversational speech, room noise, and resource use under simultaneous text inference remain unmeasured. The four public clips establish a small baseline and cannot estimate accuracy for daily use.

## Reproduce

Run from the project root using the existing Windows Python environment. The following downloads place evaluation assets under the ignored `.local` directory.

```powershell
& .\scripts\setup-whisper.ps1
$data = '.local/voice-eval'
$clips = @(
    'es/fleurs_es_419_test_10931675615482490825.wav',
    'es/fleurs_es_419_test_4963359825952343829.wav',
    'es/fleurs_es_419_test_5047945814639237534.wav',
    'en/fleurs_en_test_3529855487992513201.wav'
)
$mirror = 'https://huggingface.co/datasets/podscripter-project/test-fixtures/resolve/6e1c1eced6e68bb35b1f1d89c56478229201a2f7'
$fleurs = 'https://huggingface.co/datasets/google/fleurs/resolve/70bb2e84b976b7e960aa89f1c648e09c59f894dd'
New-Item -ItemType Directory -Path $data -Force | Out-Null
foreach ($clip in $clips) {
    Invoke-WebRequest "$mirror/$clip" -OutFile (Join-Path $data (Split-Path $clip -Leaf))
}
foreach ($locale in @('es_419', 'en_us')) {
    Invoke-WebRequest "$fleurs/data/$locale/test.tsv" -OutFile (Join-Path $data "$locale.tsv")
}
& .\.venv\Scripts\python.exe -B -X utf8 -m scripts.evaluate_voice $data
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
node --test tests/browser/dashboard.mjs
```

To repeat the real-model browser check, set `DASHBOARD_VOICE_FIXTURE` to the second Spanish WAV and run the same Node test. The temporary browser profile uses a simulated audio device.

```powershell
$env:DASHBOARD_VOICE_FIXTURE = Join-Path $data 'fleurs_es_419_test_4963359825952343829.wav'
node --test tests/browser/dashboard.mjs
Remove-Item Env:DASHBOARD_VOICE_FIXTURE
```
