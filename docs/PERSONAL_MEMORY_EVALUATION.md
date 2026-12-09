# Personal memory evaluation

Measured on December 7, 2026, on Windows 11 x64 with an Intel Core i5-12500H, CPython 3.12.16, SQLite 3.53.1, and the local Qwen2.5-1.5B-Instruct Q4_K_M model in `llama.cpp` b13045.

## Method

The [evaluation runner](../scripts/evaluate_personal_memory.py) uses a temporary SQLite database with three synthetic Spanish entries. Each chat check starts a separate CLI process and local model instance. It verifies the relevant words in the answer and the labels the CLI reports as included in context. Store tests cover persistence, normalized upserts, deletion, read-only access, and the relevance filter. Context tests verify that lower-ranked memories are dropped to fit the budget while preserving the newest request and the latest exchange.

| Scenario | Observed outcome |
| --- | --- |
| Fresh opted-in chat | Returned `turquesa` and reported the `color de etiquetas` label. |
| Chat without memory enabled | Reported the color was unknown and included no memory label. |
| Unrelated question about a bicycle | Returned `DESCONOCIDO` with no memory label. |
| Accented lookup | Returned `Puebla` and reported the `sede de oficina` label. |
| Current instruction | Returned `Indigo` for the current request even though the context included the saved turquoise preference. |
| Update | Returned `naranja` after an explicit update to the same label. |
| Removal | Reported the color was unknown in a fresh chat after the confirmed removal. |
| Prompt-control phrase in a stored value | Omitted the entry from chat context and reported the color was unknown. The saved value remained readable with `memory show`. |

The four label-selection checks and all eight live chat checks passed. Median storage lookup was **0.0441 ms** over 40 lookups with an open SQLite connection. Median end-to-end CLI time was **3.10 s** for the eight chat checks including process startup, model loading, and generation. These measurements cover the synthetic cases and the tested laptop.

## Observed limitations

During development, the model followed an instruction embedded in a memory value when it received the full text. The app now omits entries with recognized Spanish or English prompt-control phrases from chat context. The stored value can still be inspected. This is a focused lexical filter. The write boundary is enforced separately through a read-only chat connection and explicit storage commands.

An earlier prompt also produced `Desconocido` when a matching value was present and the question specified a conditional fallback. The final prompt prioritizes inspecting the matching record before using the fallback. The final evaluation verified recall, update, and current-turn precedence on the listed questions. Label-based recall may miss paraphrases that use different terms, and model behavior can vary with phrasing.

Twelve memory tests passed alongside 37 existing assistant tests and five XOR tests. The normal chat CLI stored original user input in the transcript test. A prior assistant reply can include a memory value if that reply was saved to the transcript.

## Reproduce

Run from ordinary PowerShell in the repository root with the [local conversation model prepared](../README.md#run-the-local-text-assistant).

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m scripts.evaluate_personal_memory
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests/unit -v
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests/research -v
```
