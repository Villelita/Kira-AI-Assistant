# Qwen3-VL CPU evaluation

## Objective

Measure whether a small local vision-language model can answer Spanish questions about visible features in images without printed text. This Phase 4 evaluation uses an independent terminal command. It covers a possible input for Kira's Image tab and provides a reproducible exercise in visual grounding, negative controls, and inference measurement.

## Model and runtime

The model consumes visual tokens from the companion `mmproj` file alongside the text prompt. The visual encoder turns image patches into embeddings and the projector maps them into the language model's input space. The language model uses four-bit `Q4_K_M` weights and the visual companion uses `Q8_0`. The two official files total 1,552,463,168 bytes and were checked against the SHA-256 digests at the pinned source revision. [Qwen GGUF revision](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF/commit/d38d39f5972e27cd58023f9b1e9f994b0c85ca47)

| File under `.local/models/` | Bytes | SHA-256 |
| --- | ---: | --- |
| `Qwen3VL-2B-Instruct-Q4_K_M.gguf` | 1,107,409,952 | `089d75c52f4b7ffc56ba998ffc50aae89fcafc755f9e7208aacca281dca6c2ae` |
| `mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf` | 445,053,216 | `f9a68fabba69c3b81e153367b2c7521030b0fa8bb0de400c9599c8e6725f9c82` |

The test host ran Windows 11 on an Intel Core i5-12500H with 31.71 GiB of RAM visible to Windows. The project used its existing CPython 3.12.16 and portable `llama-mtmd-cli.exe` from llama.cpp `b13045` (`330e9e899`). The run set GPU layers to zero and disabled visual offload. [llama.cpp multimodal support](https://github.com/ggml-org/llama.cpp/blob/b13045/docs/multimodal.md)

## Protocol

- The runner generates seven text-free 448 × 336 RGB PNGs using the Python standard library. The scenes include swapped positions for a red circle and a blue square, two and three green circles, a blue mug and a red apple in swapped positions, and a blank control. A separate Windows OCR spot check on the left-hand shape scene, the left-hand mug scene, and the blank scene returned `imageNoText` in all three cases.
- The eleven fixed Spanish questions cover eight visible facts and three unavailable facts. In the paired position and count questions, only the image changes. The blank control repeats the circle position question. Each question has two concrete options and an explicit third option, `No se puede determinar`. The scorer accepts the letter alone or a matching label and flags conflicting or ambiguous output as invalid. The fixed option ordering and phrasing are part of this baseline.
- Each case starts a fresh CPU subprocess with six generation threads and six batch threads, a 2,048-token context, a 1,024-token minimum and maximum image budget, temperature zero, seed 42, a 24-token output cap, and warmup disabled. Wall time includes subprocess startup, model loading, image processing, and answer generation. Windows filesystem cache state was uncontrolled. The runner samples Windows' per-process peak working set counter every 50 ms while the process is active. This measures the peak resident memory reported for the native process, including shared pages.

## Results

The December 13, 2026 run answered all eight visible questions correctly and selected `No se puede determinar` on all three unsupported questions. There were zero unsupported guesses and zero invalid answers. In all three paired tests, the prediction changed as expected when the image changed. Median elapsed time was **33.802 seconds**, with a range of **32.863–34.525 seconds**. The highest reported working set was **2,769.9 MiB** (2.71 GiB).

| Case | Expected | Model output | Seconds | Peak MiB |
| --- | --- | --- | ---: | ---: |
| Circle left of square | A | A. A la izquierda | 33.599 | 2,769.9 |
| Circle right of square | B | B. A la derecha | 32.863 | 2,769.2 |
| Red circle color | B | B. Rojo | 33.827 | 2,769.7 |
| Two circles | A | A. Dos | 33.340 | 2,769.6 |
| Three circles | B | B. Tres | 33.300 | 2,769.1 |
| Mug left of apple | A | A. A la izquierda | 33.972 | 2,769.7 |
| Mug right of apple | B | B. A la derecha | 34.327 | 2,769.7 |
| Identify blue mug | A | A | 34.525 | 2,769.1 |
| Identify unseen drink | C | C | 33.577 | 2,769.1 |
| Identify unseen object under table | C | C | 33.923 | 2,769.7 |
| Identify circle position on blank input | C | C | 33.802 | 2,769.6 |

The benchmark establishes a CPU baseline for synthetic scenes and fixed-choice answers in Spanish. A [follow-up](QWEN_OPEN_VISION_EVALUATION.md) evaluates open-ended answers on public photographs and synthetic application panels. Real Windows captures, repeated-run variability, and inference with a model already loaded are pending evaluation. The dashboard workflow and GPU execution have separate acceptance checks.

All 222 application unit tests and 27 research unit tests passed. Three application tests exercise answer parsing, paired fixture geometry, and score aggregation. The independent eleven-case terminal run exercises the installed model.

## Reproduction

Place both verified GGUF files under `.local/models/` and use the existing Windows llama.cpp package under `.local/llama.cpp/b13045/`. From the repository root in PowerShell, run:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath '.local/models/Qwen3VL-2B-Instruct-Q4_K_M.gguf', '.local/models/mmproj-Qwen3VL-2B-Instruct-Q8_0.gguf'
& .\.venv\Scripts\python.exe -B -X utf8 -m scripts.evaluate_qwen_vision
```

The command reports JSON Lines and writes its synthetic images under `.local/vision-eval/`. Use `--case shape-left` for a single inference or `--fixtures-only` to generate the images without loading the model. The generated images, model files, and local results are ignored by Git.
