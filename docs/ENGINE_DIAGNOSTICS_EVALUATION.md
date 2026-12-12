# Local engine diagnostic evaluation

## Workflow

In Overview, Check local engines verifies the presence of executable and model files, optional Python components, or the Windows OCR worker, as applicable. Run tests exercises the detected engines with fixed English inputs. This verifies that native dependencies load and that the OCR worker can recognize the sample in English. The browser shows a separate outcome and elapsed time for each engine.

| Engine | Probe and acceptance |
| --- | --- |
| Chat | Complete a fixed prompt in at most 16 generated tokens. The reply must contain exactly the words in “Local test passed.” after case and punctuation normalization. |
| Transcription | Transcribe a 2.03-second mono, 16 kHz, 16-bit PCM WAV. Compare the recognized words against the reference phrase. |
| Speech synthesis | Synthesize the phrase and inspect the returned waveform. Accept an audible mono PCM WAV with 16-bit samples and a duration from 0.25 to 6 seconds. |
| OCR | Read the phrase from a 420 × 100 PNG in English (US). Compare the recognized words against the reference phrase. |

A single inference slot covers the four sequential probes. Each native process has a 12-second deadline. The status check can still run while the slot is busy. The measurements cover a short functional check. Speech synthesis checks waveform validity and signal level. General model accuracy and peak memory were outside this evaluation.

## Data provenance

The repository bundles two synthetic assets and generates no diagnostic samples from the owner's data. The fixture script used PowerShell 7.7.0, the installed Microsoft Zira Desktop voice, and Segoe UI on Windows 11 x64. The two file digests identify the exact evaluated inputs.

| Fixture | Bytes | SHA-256 |
| --- | ---: | --- |
| `speech.wav` | 65,006 | `46ad20b459e1794bde17b2652758f3340dc4664f93aaee4287b64c61cc56db4c` |
| `notice.png` | 2,013 | `6c84ed234a1f6283c7c800fd4cea9a391403cb444a0bc784b96c007047b8c950` |

## Measured results

On the Intel Core i5-12500H with Windows 11, CPython 3.12.16, Node.js 24.22.3, and Edge 159.0.4402.55, all four probes passed through the dashboard. The run used the existing Qwen2.5-1.5B-Instruct Q4_K_M, multilingual Whisper base, Supertonic 3 INT8, and Windows OCR runtimes. Durations include native process startup. The browser measurement from Run tests to visible results was 9.63 seconds.

| Engine | Measured probe time |
| --- | ---: |
| Chat | 2.744 s |
| Transcription | 1.341 s |
| Speech synthesis | 3.296 s |
| OCR | 2.227 s |

211 assistant unit tests, 27 research tests, and the simulated and real-engine Edge runs passed. The diagnostic checks covered authentication and origin rejection, unexpected input, missing prerequisites, unavailable OCR recognition, timeout classification, silent audio, contention, and release of the inference slot. Edge verified both interface languages, displayed mixed outcomes, and suppressed duplicate clicks during a run. The failures and timeouts were injected in tests.

## Reproduce

Use the existing local engine setup and the bundled files from the repository root. The fixture script writes regenerated samples under the ignored `.local/engine-diagnostics` directory.

```powershell
& .\scripts\make-diagnostic-fixtures.ps1
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
node --test tests/browser/dashboard.mjs
$env:DASHBOARD_REAL_DIAGNOSTICS = '1'
node --test tests/browser/dashboard.mjs
Remove-Item Env:DASHBOARD_REAL_DIAGNOSTICS
```
