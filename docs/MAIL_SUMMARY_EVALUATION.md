# Local email summary evaluation

On December 7, 2026, the extractive summary was evaluated on Windows 11 with CPython 3.12.16. The command uses the local MIME reader and standard-library ranking. Tests use synthetic messages and a temporary task database.

## Dataset and method

The [versioned fixture](../tests/fixtures/mail_summary_es_v1.json) contains 12 synthetic Spanish note bodies with 22 annotated key detail spans, three revisions, and one pair of competing dates. The exploratory notes and [CLI example](../examples/correo-resumen.eml) were excluded from scoring. A detail counts when a selected excerpt covers its entire annotated line range. The evaluator verifies that every excerpt matches its decoded body lines.

Both methods share body filtering, excerpt boundaries, duplicate removal, and a budget of three excerpts and 650 characters. The baseline selects the first complete excerpts. The ranked method orders explicit changes first, followed by a score of up to three points for subject word overlap, three for a request, two for a decision, and two for a recognized date. It uses source order for ties. The ranked method also prints a review notice for potentially competing details. A superseded detail is counted as uncontextualized when the old line is visible and both the correction and a warning about the old line are absent.

## Held-out results

| Metric | First excerpts | Ranked excerpts |
| --- | ---: | ---: |
| Full key detail spans shown | 17/22 | 20/22 |
| Explicit corrections shown | 0/3 | 3/3 |
| Superseded details shown without context | 3 | 0 |
| Annotated competing date pairs flagged | 0/1 | 1/1 |
| Annotated excluded lines shown | 0 | 0 |
| Excerpt characters as a share of current body characters | 72.71% | 76.93% |

Ranked selection missed the prórroga and the policy expiry in one note. Repeated subject terms in later excerpts ranked above those implicit highlights. The observed gains in detail coverage came with slightly longer excerpts across these short synthetic notes.

The measured ranking and selection run took 1.157 ms for all 12 note bodies. The independent CLI example took 214.4 ms including startup and MIME decoding. These are single-run observations.

## CLI and tests

The real CLI displayed a two-line corrected delivery time, the earlier timing with a review notice, and a confirmation request. An HTML-only input displayed the unavailable-body status. The example file and populated synthetic task and reminder database retained their original bytes.

The 10 summary tests passed within 113 application tests. The 5 XOR tests, 8 intent-classification tests, and 5 mail-classification research tests also passed. Summary cases cover literal spans, wrapped paragraphs, late changes, conflicting and independent dates, duplicate excerpts, the fixed budget, and read-only CLI output.

## Reproduce

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m src.assistant mail summarize .\examples\correo-resumen.eml
& .\.venv\Scripts\python.exe -B -X utf8 -m scripts.evaluate_mail_summary
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research/intent
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research/mail
```
