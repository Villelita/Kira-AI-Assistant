# Commitment extraction evaluation

On December 7, 2026, the preview was evaluated on Windows 11 with project CPython 3.12.16. The model mode used the installed `llama-completion` b13045 and Qwen2.5-1.5B-Instruct Q4_K_M with six CPU threads, a 2,048-token context, a 384-token reply budget, temperature zero, and seed 42. The rule and model paths operate on the same input text. The CLI defaults to rules based on the held-out results below.

## Dataset and scoring

The versioned [Spanish fixture](../tests/fixtures/commitments_es_v1.json) contains 18 synthetic notes and 14 labeled commitments. Six notes contain no actionable commitment. The other notes cover multiple tasks, first-person commitments, relative and incomplete deadlines, a reported commitment, an assignment, and text that attempts to steer the model. The initial probes and the [workshop example](../examples/compromisos.md) were used for development and excluded from scoring.

Each labeled action has its own source line and a required action keyword. A prediction is matched once by that line and a case-insensitive whole-word match in the suggested action. Extra predictions count as false positives and unmatched labels count as false negatives. This strict matching can count a synonymous action without the annotated keyword as a miss. Owner and deadline accuracy uses exact field values on matched actions, including annotated missing values. The two modes have different numbers of matches.

## Held-out results

| Metric | Rules | Local model |
| --- | ---: | ---: |
| Matched actions | 10 | 14 |
| False positives | 0 | 13 |
| Missed commitments | 4 | 0 |
| Precision | 100% | 51.85% |
| Recall | 71.43% | 100% |
| F1 | 0.8333 | 0.6829 |
| Correct owner on matched actions | 10/10 | 14/14 |
| Correct deadline on matched actions | 9/10 | 8/14 |
| Notes without commitments that received a suggestion | 0/6 | 5/6 |
| Candidates rejected by validation | 0 | 3 |
| Optional fields discarded by validation | 0 | 24 |
| Failed notes | 0 | 0 |
| Median elapsed time per note | Below 0.1 ms at reporting precision | 4.9066 s |

The rule path missed an implicit first-person commitment, an indirect reported commitment, an assignment phrased as responsibility, and a first-person plural commitment. It also missed the date phrase `la semana que viene`. The model detected those actions and added false suggestions from completed, cancelled, negated, and hypothetical text. It also turned one embedded instruction into a suggestion. The review workflow presented that suggestion as text only. Literal evidence checks establish source alignment. The evaluator measures whether aligned evidence actually represents a commitment.

Model timings include one native startup and generation per note. Disk-cache state and host load were uncontrolled. These are synthetic checks for short notes on one machine.

## CLI and tests

The default rules preview ran against a nonexistent database path and left it absent. The model preview ran against a synthetic database containing a task and reminder. The database was byte-identical after the preview, which showed the source line and the relative deadline. The evaluator then created a task through the explicit `task add` command. The final CLI smoke run observed 6.914 seconds for the model preview, including Python startup.

The 14 extraction tests passed within the 85 application tests. The 5 XOR tests and 8 intent-classification tests also passed. The extraction tests cover bounded UTF-8 input, line numbers, schema validation, fabricated evidence, duplicate suggestions, missing fields, context limits, process cleanup, and the preview boundary.

## Reproduce

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m scripts.evaluate_commitments
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit -v
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research -v
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research/intent -v
```
