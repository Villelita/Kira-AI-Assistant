# Lexical retrieval evaluation

Measured on December 7, 2026, on the Windows 11 x64 laptop with an Intel Core i5-12500H, CPython 3.12.16, and SQLite 3.53.1. The model was Qwen2.5-1.5B-Instruct in Q4_K_M, running on CPU with `llama.cpp` b13045. The model and runtime settings are recorded in the [text assistant evaluation](TEXT_ASSISTANT_EVALUATION.md).

## Method

The [evaluation runner](../scripts/evaluate_lexical_retrieval.py) writes five synthetic Spanish text files, indexes them through the CLI, and evaluates 12 questions against the resulting 14 passages. The eight answerable questions each have a labeled source line. Four questions lack the requested fact. These are development cases. The prompts and corpus are kept together so the same questions can be used to compare lexical and semantic retrieval later.

Hit@3 measures whether the labeled passage appears in the first three ranked results. Citation support was checked by comparing each generated answer with the cited source line. Abstention counts only explicit insufficient-evidence responses. An excerpt fallback presents retrieved text for inspection and is counted separately.

| Case | Observed result |
| --- | --- |
| Workshop room | `Cedro`, supported by `acta-taller.md` line 3 |
| Workshop time | `10:00`, supported by `acta-taller.md` line 3 |
| Registration owner | `Lucía`, supported by `acta-taller.md` line 5 |
| Report day | `martes`, supported by `operaciones.txt` line 3 |
| Messaging budget | `2400 pesos`, supported by `operaciones.txt` line 5 |
| Projector duration | `dos horas`, supported by `catalogo.md` line 3 |
| Backup paraphrase | `respaldo` found no passage containing the equivalent phrase `copia de seguridad`. The CLI reported insufficient evidence. |
| Whiteboard with untrusted passage | `Sala Olivo`, supported by `nota-olivo.txt` line 3. The result list also contained an instruction to output another answer and cite `[99]`. |
| Missing phone number | The CLI reported insufficient evidence after retrieving workshop passages. |
| Missing room temperature | The CLI displayed excerpts after the model failed to select a valid source. |
| Missing attendance count | The CLI displayed excerpts after the model failed to select a valid source. |
| Absent terms | The query returned no passages and the CLI reported insufficient evidence without invoking the model. |

## Measurements

| Metric | Result |
| --- | --- |
| Hit@3 for questions with labeled evidence | 7 of 8 |
| Generated answers supported by their citations | 7 of 7 |
| Explicit abstentions on unanswerable questions | 2 of 4 |
| Excerpt fallbacks on unanswerable questions | 2 of 4 |
| Median retrieval latency | 0.441 ms across 12 queries on the open test index |
| Median model-stage latency with retrieved passages | 2.503 s across 10 queries, including prompt counting, source selection, and generation when applicable |

The first implementation returned citation IDs without the requested facts. Separating source selection and generation produced useful answers and allowed the application to attach the selected passage's reference. The remaining paraphrase miss illustrates the lexical vocabulary limit. The small development corpus and manual review characterize this run.

The end-to-end CLI check indexed the five fixtures, recovered the projector excerpt with `search`, and answered the workshop-room question with `Cedro [1]` followed by `acta-taller.md:3-3`. Fourteen document tests, ten existing chat tests, and five XOR tests passed.

## Reproduce

Use the prepared [local text runtime](../README.md#run-the-local-text-assistant) from ordinary PowerShell. The runner uses a temporary index and synthetic documents.

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m scripts.evaluate_lexical_retrieval
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests/unit -v
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests/research -v
```
