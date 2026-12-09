# Semantic retrieval evaluation

The comparison ran on the Windows 11 x64 laptop with an Intel Core i5-12500H, CPython 3.12.16, SQLite 3.53.1, and `llama.cpp` b13045. Qwen3-Embedding-0.6B Q8_0 ran on CPU with last-token pooling and six threads. The weights are verified against the publisher's SHA-256 at encoder startup. The [hardware assessment](HARDWARE_ASSESSMENT.md#phase-2-embedding-preflight) records the artifact and dimensions.

## Comparison method

The [runner](../scripts/evaluate_semantic_retrieval.py) creates two temporary indexes. The original suite reuses the original 12 questions and 14 passages. The additional suite adds three synthetic files to the same corpus and runs eight more questions against 23 passages. The additional questions were written before measurement and cover paraphrases, names without accents, similar identifiers, and missing facts. Both suites were used as development checks. The measured quality applies to these synthetic documents.

Each question runs against the lexical and semantic modes with the same passage boundaries, top-three limit, and answer model. The semantic mode encodes the filename stem with each passage to provide context. The application keeps the original source text and line range for citations. Query and passage embeddings are normalized, stored as float32, and compared by dot product.

Hit@3 counts answerable queries for which the labeled passage appears among the first three results. Cited answers were checked against their source for both relevance and factual support. An explicit abstention and a fallback to excerpts are tracked as separate outcomes. Retrieval time excludes model startup and answer generation. Semantic retrieval includes query encoding, SQLite reads, and cosine ranking.

## Results

Measured on December 7, 2026. The original and additional suites include eight and six answerable questions respectively. The numerator and denominator in the cited answer column count supported answers and all generated answers.

| Suite | Mode | Hit@3 | Supported cited answers | Answerable excerpt fallbacks | Explicit abstentions on missing facts | Excerpt fallbacks on missing facts |
| --- | --- | --- | --- | --- | --- | --- |
| Original | Lexical | 7/8 | 7/7 | 0/8 | 2/4 | 2/4 |
| Original | Semantic | 8/8 | 7/7 | 1/8 | 0/4 | 4/4 |
| Additional | Lexical | 4/6 | 4/4 | 0/6 | 2/2 | 0/2 |
| Additional | Semantic | 6/6 | 3/3 | 3/6 | 2/2 | 0/2 |

Across both suites, semantic ranking increased Hit@3 from 11 of 14 to 14 of 14. Lexical search produced 11 direct cited answers and semantic search produced 10. Each direct answer in the final run was supported by its passage. The extra semantic hits include backup, overnight shipping, and contract retention. The semantic answer path returned `21:30` for overnight shipping and `cinco años` for contract retention. For the original short backup question, it showed the relevant excerpt as a fallback. The separate CLI check explicitly requested both day and time and returned `viernes a las 18:00 [1]`, citing `resguardo.md:3-3`.

During development, embeddings from passage text alone put the backup passage seventh. A timing query also got the date of an unrelated operations report. Evaluating the filename stem as document context and a wording-aware query instruction moved the backup passage to first place. The final run still showed excerpts on four of six questions with missing facts when using semantic retrieval. Higher ranking recall and the choice to produce an answer are distinct results. These observations support keeping both modes available.

| Suite and mode | Median query encoding | Median lexical retrieval or semantic ranking | Median total retrieval | Median answer stage with matches |
| --- | --- | --- | --- | --- |
| Original lexical | — | 0.510 ms | 0.510 ms | 2.454 s |
| Original semantic | 226.017 ms | 1.396 ms | 227.434 ms | 2.504 s |
| Additional lexical | — | 0.533 ms | 0.533 ms | 2.698 s |
| Additional semantic | 236.359 ms | 2.032 ms | 238.417 ms | 2.651 s |

The encoder started in 1.4787 seconds including checksum verification and reached a Windows peak working set of 1,430.9 MiB. Building vectors took 1.924 seconds for 14 passages and 3.034 seconds for 23 passages after encoder startup. Thirteen semantic-specific tests passed alongside 24 existing assistant tests and five XOR tests. The real CLI check used a temporary index and the original source text for citations.

## Reproduce

Use ordinary PowerShell from the repository root with the [local models prepared](../README.md#search-by-meaning).

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m scripts.evaluate_semantic_retrieval
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests/unit -v
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests/research -v
```
