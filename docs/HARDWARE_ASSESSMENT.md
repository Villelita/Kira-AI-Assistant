# Hardware assessment

Measured on December 7, 2026, in the project workspace on the owner's Windows laptop. Free memory and disk values are point-in-time observations.

## Measured hardware

| Item | Observation | Evidence |
| --- | --- | --- |
| OS | Windows 11 x64, version 26H2, build 26300.9974 | Windows version registry and runtime architecture |
| CPU | Intel Core i5-12500H, 12 physical cores and 16 logical processors | Processor registry name, `GetLogicalProcessorInformationEx`, and .NET processor count |
| RAM | 31.71 GiB visible to Windows, with 15.72 GiB available in the sample | `GlobalMemoryStatusEx`. The owner reported 32 GB installed. |
| Primary volume | 39.61 GiB free of 475.97 GiB on `C:` | .NET `DriveInfo` |
| GPU | NVIDIA GeForce RTX 3050 Laptop GPU, 4096 MiB VRAM, compute capability 8.6, WDDM | `nvidia-smi` device query |
| GPU memory sample | 2236 MiB free with the display active | `nvidia-smi` memory query |
| NVIDIA driver | 621.14, maximum reported CUDA version 13.5 | `nvidia-smi` and `cuDriverGetVersion` |

## Phase 0 toolchain and compatibility

| Tool or dependency | Observation |
| --- | --- |
| PowerShell | 7.7.0 |
| Git | 2.56.1 for Windows. The folder was empty and outside a Git repository at intake. |
| VS Code | 1.149.0 x64, with Python, Pylance, and OpenAI extensions listed. |
| `uv` | 0.13.7. The interpreter inventory succeeded with cache and downloads disabled. |
| CPython | `uv` found an x64 CPython 3.15.2 interpreter. Its direct executable ran successfully. `python` on the session `PATH` resolved to the WindowsApps alias and failed. CPython 3.12 did not appear in the inventory. |
| Python packages | `pip` 26.2.2 was present in the inspected interpreter. NumPy, Pandas, SciPy, scikit-learn, torch, Transformers, pytest, FastAPI, and MLflow were absent from its inspected package metadata. |
| SQLite | The installed interpreter's standard-library binding used SQLite 3.53.1 and successfully queried an in-memory database. |
| CUDA Toolkit | `nvcc` and CUDA Toolkit environment variables were not found. The default Toolkit location did not show an installation. |
| Other commands | Docker, Ollama, `llama-cli`, Conda, and FFmpeg were absent from the current `PATH`. |

Some Windows management queries were unavailable in the shell context. Win32 APIs, registry queries, and .NET supplied the reported hardware checks. Command discovery and package inventory describe the inspected environment.

### CUDA verification

A process loaded the NVIDIA driver, initialized CUDA, and enumerated one device. It acquired a context, allocated 4096 bytes on the device, verified a host-to-device-to-host copy, and released its resources. This establishes device access and basic driver memory operations. Kernel execution, PyTorch GPU compatibility, and model capacity require further measurements. `nvidia-smi` reports the maximum CUDA version the driver supports. [NVIDIA driver and toolkit matrix](https://docs.nvidia.com/datacenter/tesla/drivers/latest/cuda-toolkit-driver-and-architecture-matrix.html)

## Implications for the design

- Use CPU for the first NumPy training experiment. A CPython 3.12 Windows x64 NumPy wheel is published and was installed for the Phase 1 experiment. [NumPy distributions](https://pypi.org/project/numpy/#files)
- Start inference measurements with a multilingual instruct model in the 1–3 billion parameter range, 4-bit quantization, a bounded context, and one request at a time. Compare CPU and partial GPU offload. Track peak RAM and VRAM, time to first token, throughput, and model quality on representative Spanish prompts. Budget memory for the model, attention cache, runtime buffers, and the active desktop. [llama.cpp](https://github.com/ggml-org/llama.cpp)
- Verify Python, the Windows wheel, and compute capability 8.6 before selecting a PyTorch GPU build. Confirm CUDA can execute a tensor operation and record the actual package and CUDA runtime versions. Evaluate a Toolkit only if a selected workflow requires local compilation. [PyTorch installation selector](https://pytorch.org/get-started/locally/)
- Budget disk for models, caches, dependencies, and experiment artifacts together. Test voice stages separately and then with inference running. Measure resource contention before enabling concurrency.

## Verified Phase 1 research environment

The approved XOR environment uses CPython 3.12.16 x64 in `.uv-python`, a project virtual environment in `.venv`, and NumPy 2.5.5 from PyPI locked in `uv.lock`. The installation used `uv` without adding an executable to the user binary directory or registering Python in Windows. The CPU experiment and its five automated tests ran successfully from the locked environment. [XOR experiment report](../research/experiments/XOR.md)

## Phase 1 text runtime preflight

The laptop reports AVX2 support and the project interpreter includes SQLite 3.53.1. The system drive had 39.35 GiB free before preparing the engine and model. The 4096 MiB GPU had 2171 MiB free at the time of the check. The verified portable `llama-server` b13045 runs from `.local` under Windows x64 and passed a CPU conversation smoke test. [Local text design](ARCHITECTURE.md#phase-1-local-text)

With the selected Qwen model, the CPU server reached readiness in 1.0865 seconds and peaked at 1,694.7 MiB of resident memory in the measured run. Across six short Spanish requests, the median time to first visible text was 0.924 seconds. [Evaluation method and results](TEXT_ASSISTANT_EVALUATION.md)

## Phase 2 embedding preflight

The system drive had 37.94 GiB free during the check. The installed `llama.cpp` b13045 reports support for embeddings and last-token pooling. The official candidate weighs 639 MB. A 1,024-dimensional float32 vector occupies 4,096 bytes before database overhead. [Official Qwen embedding model](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF)

A standard-library probe unpacked and scored synthetic vectors already resident as byte strings. Median times across five scans were 25.63 ms for 1,000 vectors and 288.27 ms for 10,000 vectors. The larger scan reused the same bank of 1,000 synthetic vectors ten times. These observations cover unpacking and dot products in memory. Encoder latency, SQLite reads, and end-to-end search latency still need measurement. [Semantic retrieval proposal](ARCHITECTURE.md#phase-2-semantic-retrieval-proposal)

The official Q8_0 model was downloaded to `.local/models/Qwen3-Embedding-0.6B-Q8_0.gguf`. The file is 639,150,592 bytes and its SHA-256 matches the published value `06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439`. The installed `llama.cpp` loaded the file on CPU using last-token pooling. Its local embeddings endpoint returned two finite, L2-normalized vectors of 1,024 dimensions from synthetic Spanish inputs. [Official file and checksum](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF/blob/main/Qwen3-Embedding-0.6B-Q8_0.gguf)

The integrated encoder started in 1.4787 seconds including checksum verification and peaked at 1,430.9 MiB of working-set memory. Median query encoding was 226.017 ms across the 12 original questions and 236.359 ms across the eight additional questions. The exact SQLite vector scan and ranking took a median of 1.396 ms and 2.032 ms respectively. [Semantic retrieval measurements](SEMANTIC_RETRIEVAL_EVALUATION.md)

## Phase 3 commitment extraction

The extracted portable package also contains `llama-completion` b13045. The commitment preview runs it directly on CPU with the existing model. The evaluation session could not connect to the chat server on loopback. Direct inference completed all 18 synthetic held-out notes with a median elapsed time of 4.9066 seconds per note, including native startup. [Commitment extraction evaluation](COMMITMENT_EXTRACTION_EVALUATION.md)

## Phase 3 email classification

The existing research environment ran the TF-IDF and logistic-regression experiment on CPU with CPython 3.12.16, scikit-learn 1.9.1, SciPy 1.18.1, and NumPy 2.5.5. A one-thread run fit 42 short synthetic emails in 17.7 ms. The CLI rules run on the standard library. [Email classification evaluation](MAIL_CLASSIFICATION_EVALUATION.md)

## Phase 4 local speech transcription

Portable Windows x64 `whisper.cpp` b5907 transcribed the public evaluation inputs on the Intel Core i5-12500H with six CPU threads. The multilingual Whisper `base` file is 147,951,465 bytes, and the verified engine archive is 9,168,428 bytes. Four transcription requests took 2.08–6.38 seconds each, including native process startup and model load. Measure memory and simultaneous load with `llama.cpp` before enabling conversational voice. [Local speech evaluation](VOICE_EVALUATION.md)

## Phase 4 dashboard conversation

Windows application control blocked the `llama-server-impl.dll` library in the b13045 distribution on this host. The bundled `llama-tokenize` and `llama-completion` programs ran without a policy change. Edge displayed two short Qwen replies after 2.56 and 2.80 seconds on the six-thread CPU configuration. The dashboard rejects overlapping chat and transcription requests within its process. Peak memory and concurrent engine resource use remain unmeasured. [Dashboard chat evaluation](DASHBOARD_CHAT_EVALUATION.md)

## Phase 4 local speech synthesis

The Sherpa ONNX 2.0.4 Windows x64 package loaded with CPython 3.12.16. The 128,774,318-byte Supertonic 3 INT8 archive produced 44,100 Hz mono audio on two CPU threads. In one Edge run, Listen started browser playback after 2.84 seconds in Spanish and 2.99 seconds in English. The dashboard shares its inference slot between synthesis, transcription, and chat. [Speech synthesis evaluation](SPEECH_SYNTHESIS_EVALUATION.md)

## Phase 4 streaming chat replies

On the existing six-thread CPU configuration with Qwen2.5-1.5B-Instruct Q4_K_M, Edge showed the first fragment of one long reply in 2.39 seconds. The full streamed reply arrived in 12.47 seconds, compared with 12.27 seconds for the same buffered prompt. The cancellation status appeared 0.23 seconds after Stop in that test. [Chat streaming evaluation](CHAT_STREAMING_EVALUATION.md)

## Phase 4 progressive spoken replies

On the Intel Core i5-12500H, Edge scheduled the first audio clip 10.29 seconds after Send and listen with six Qwen threads and two Supertonic threads. For the same long answer, buffered text followed by full synthesis took 34.96 seconds before playback, excluding review time. The progressive run produced seven clips. Cancellation was acknowledged in 0.23 seconds. Peak memory for the paired processes remains unmeasured. [Progressive speech evaluation](STREAMING_VOICE_EVALUATION.md)

## Phase 4 NumPy Transformer experiment

CPython 3.12.16 and NumPy 2.5.5 trained a 12,876-parameter character Transformer on the Intel Core i5-12500H with one OpenBLAS thread. The 500-update training loops for seeds 42, 43, and 44 took 1.908, 2.029, and 1.885 seconds. Windows reported lifetime peak process working sets of 44.0, 43.3, and 43.5 MiB, including the interpreter, NumPy, and the baseline model. [Transformer experiment](../research/experiments/TINY_TRANSFORMER.md)

## Phase 4 local image OCR

The Windows OCR runtime reported `es-MX` and `en-US` available and a maximum side length of 10,000 pixels. The dashboard caps each side at 4,096 pixels and total area at 12 million pixels. On the Intel Core i5-12500H, the six synthetic API cases took 1.88–1.96 seconds with a fresh Windows PowerShell 5.1 worker per request. The corresponding clean Spanish and English images displayed editable text after 2.72 and 2.02 seconds in Edge. [Image OCR evaluation](IMAGE_OCR_EVALUATION.md)

For the capture increment, Edge 158.0.4370.61 displayed a preview of the synthetic tab in 0.14 seconds and displayed its Windows OCR text 1.15 seconds after Read image. A simulated window took 0.06 and 1.00 seconds in the respective stages. In the later Chrome 158.0.8127.108 run, a real 1,430 × 748 Notepad frame at 120% zoom reached preview in 0.78 seconds and the reference text in 0.81 seconds after Read image. Peak memory remains unmeasured. [Capture evaluation](IMAGE_OCR_EVALUATION.md#window-and-tab-capture)

## Phase 4 local engine diagnostics

Sequential CPU probes on the Intel Core i5-12500H took 9.63 seconds from Run tests to results in Edge 159.0.4402.55. Chat, transcription, speech synthesis, and OCR passed the fixed samples. The diagnostic run occupies the dashboard's single inference slot and uses the existing engine files. Peak memory remains unmeasured. [Engine diagnostic evaluation](ENGINE_DIAGNOSTICS_EVALUATION.md)

## Phase 4 supervised Chat reminders

Edge 159.0.4402.55 resolves local times with the browser's time-zone data, and CPython 3.12.16 with SQLite 3.53.1 stores the confirmed UTC instant. Two synthetic runs on the Intel Core i5-12500H displayed the preview in 54 ms and 56 ms. The restarted terminal watcher displayed one notice per run, at 629.1 ms and 959.2 ms after the respective deadlines. [Chat reminder evaluation](CHAT_REMINDER_EVALUATION.md)

## Phase 4 live transcription

On the Intel Core i5-12500H, Edge 159.0.4402.55 displayed the first Whisper partial after 3.96 seconds and the final transcript after 1.95 seconds from Stop on the simulated Spanish input. The runtime used six CPU threads and a fresh process for each decode. A separate native cancellation probe released the inference slot after 2.8 ms. Peak working set remains unmeasured. [Live transcription evaluation](VOICE_EVALUATION.md#live-transcription)

## Phase 4 Qwen3-VL CPU evaluation

The verified Qwen3-VL-2B-Instruct Q4_K_M model and Q8_0 visual companion total 1.45 GiB on disk. In eleven fresh-process runs on the Intel Core i5-12500H, llama.cpp `b13045` used six CPU threads, a 2,048-token context, a 1,024-token image budget, and zero GPU offload. Median elapsed time was 33.802 seconds (32.863–34.525 seconds), with a maximum native process working set of 2,769.9 MiB. These measurements include startup for each question. [Qwen vision evaluation](QWEN_VISION_EVALUATION.md)

With open-ended questions and a 72-token answer cap on public photos and synthetic panels, ten fresh-process CPU runs took a median of 35.64 seconds (34.810–37.319 seconds). The native process peak working set reached 2,782.0 MiB. Startup, model loading, image encoding, and answer generation are included in elapsed time. [Open-ended vision evaluation](QWEN_OPEN_VISION_EVALUATION.md)

The dashboard prototype uses the same Qwen vision assets and six CPU threads with a 96-token answer cap. In Chrome 158.0.8127.108, one uploaded photo produced a visible answer in 45.13 seconds, and one native tab frame took 44.20 seconds. Edge 159.0.4402.55 measured 53.67 seconds on the photo and 61.80 seconds on a simulated window frame. Cancellation was acknowledged in 0.06 seconds in both browser runs. Peak dashboard memory and repeated-run latency remain unmeasured. [Dashboard vision evaluation](DASHBOARD_IMAGE_QUESTIONS_EVALUATION.md)

## Phase 3 Google Calendar

CPython 3.12.16 reused the existing `google-auth-oauthlib` 1.5.0 package for Calendar authorization. The agenda uses the browser's time-zone data and the Python standard library. An isolated Edge test measured 50 ms from synthetic Connect to Today and 54 ms from a typed Chat query to the synthetic week list. Network and live consent latency remain unmeasured. [Google Calendar evaluation](GOOGLE_CALENDAR_EVALUATION.md)

The local appointment preview uses JavaScript and browser time-zone data. Edge 159.0.4402.55 displayed one synthetic preview 7 ms after Review. The preview required zero API calls. [Appointment draft evaluation](APPOINTMENT_DRAFT_EVALUATION.md)
