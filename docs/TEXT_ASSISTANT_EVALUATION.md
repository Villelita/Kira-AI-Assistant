# Local text assistant evaluation

Measured on December 7, 2026, on the Windows 11 x64 laptop with an Intel Core i5-12500H. The evaluation used the official Windows CPU build of `llama.cpp` b13045 (commit `330e9e899`), the official `Qwen2.5-1.5B-Instruct` GGUF in `Q4_K_M`, and CPython 3.12.16. The [setup script](../scripts/setup-llama.ps1) records and verifies both publisher checksums. The application uses six CPU threads, a 2,048-token context, up to 256 output tokens, one inference request at a time, temperature zero, and generation seed 42. Cross-request prompt caching is disabled.

## Spanish smoke evaluation

The [evaluation runner](../scripts/evaluate_local_chat.py) sends six synthetic prompts through the same conversation service and inference adapter as the CLI. Each was run once in the measured process. The first-text time includes token counting and ends when the first nonblank text reaches the client. The approximate decode rate divides the completion token count minus one by the time from first text to stream completion. Windows `PeakWorkingSet64` records the peak resident memory of the model server during this run.

| Case | Observed behavior | Result | First text (s) | Decode tokens/s |
| --- | --- | --- | --- | --- |
| Exact word | Returned `NUBE` by itself. | Pass | 0.8178 | 31.87 |
| Strict JSON | Supplied the two requested values, wrapped the object in Markdown, and added an unsupported `mes` field. | Fail | 0.7928 | 32.79 |
| Summary | Preserved the change from Monday to Thursday, the maintenance reason, and the unchanged 10:00 time in one sentence. | Pass | 0.9137 | 34.12 |
| Grounded extraction | Identified the Ónix team and Friday, as stated in the given text. | Pass | 0.9344 | 34.07 |
| Context recall | Returned the supplied `LUNA73` code by itself. | Pass | 0.9945 | 33.92 |
| Missing information | Returned the requested fallback `DESCONOCIDO` for an unstated airport. | Pass | 1.0923 | 34.09 |

The fresh server process was ready in **1.0865 seconds** with a peak working set of **1,694.7 MiB**. Across the six requests, median first text was **0.924 seconds** and median approximate decode rate was **34.00 tokens per second**. File cache state was uncontrolled. These are short smoke cases used during development. They characterize this run and expose a structured-output failure. Longer contexts, workloads, and independent quality estimates require separate evaluation.

## CLI and persistence checks

The real CLI saved a conversation with the synthetic code `MENTA23`. A separate CLI process resumed the saved session and returned `MENTA23`. A fresh ephemeral session responded that it did not know the code. Earlier in development the model returned `DESCONOCIDO` even though the transcript had correctly reloaded. The conversation instruction was revised to tell the model to look for user-provided facts before using a requested fallback. The final measured run verified recall and isolation through the normal CLI entry point.

Ten automated tests cover context limits, streaming and incomplete replies, opt-in persistence, restart and isolation, atomic writes, concurrent modification, and transcript deletion. The five XOR research tests also passed. The Windows host evaluation used an operating context that permits loopback connections. A restricted shell timed out while waiting for the same local engine to become reachable.

From the repository root, run the evaluation in PowerShell after [preparing the local runtime](../README.md#run-the-local-text-assistant).

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m scripts.evaluate_local_chat
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests/unit -v
```
