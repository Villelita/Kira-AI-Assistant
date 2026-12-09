# Spanish intent classification

## Dataset and exploratory analysis

This experiment identifies one of four known intents in a short Spanish request. The [version 1 corpus](../data/intent_es_v1.csv) contains 184 examples written from fictional scenarios. Families group phrasings of one scenario, such as requests about contract documents or household reminders. Split assignments were fixed before fitting. The loader checks normalized duplicates and requires each family to belong to one label and one partition.

| Split | Known examples per intent | Unknown examples | Scenario families | Words per phrase, min/median/max |
| --- | ---: | ---: | ---: | --- |
| Training | 25 | 0 | 20 | 7 / 10 / 15 |
| Validation | 5 | 12 | 7 | 2 / 9.5 / 12 |
| Test | 10 | 12 | 11 | 5 / 10 / 15 |

The four known intents are balanced within each split. Unknown examples cover incomplete requests, workflow combinations, and operations outside the four intended labels. Unknown families for validation and test are distinct. The dataset checksum is `f654eca99a816d689a406d2bd264d76b509e09e5bae9fcc62b253da29553977c` (SHA-256).

## Features and models

The [model pipeline](../models/intent.py) normalizes case, diacritics, and punctuation while retaining `ñ`. It uses word unigrams and bigrams and fits TF-IDF on the 100 training rows. TF-IDF multiplies term frequency by a weight that grows as document frequency falls, then the vectorizer scales each row to unit Euclidean norm. The fitted vocabulary had **1,198** features. All 40 known test examples activated at least one training feature.

The majority baseline uses `DummyClassifier(strategy="most_frequent")`. Training classes tied, and the baseline chose `create_reminder` for all test inputs. The classifier uses L2-regularized multinomial logistic regression with `C=1.0`, `lbfgs`, at most 1,000 iterations, and seed 42. Its softmax transforms class scores into relative probabilities.

For abstention, the [evaluation runner](intent_classification.py) tests score midpoints from validation predictions. The objective averages the fraction of known examples accepted with the correct label and the fraction of unknown examples rejected. It breaks ties by the number of correctly accepted known examples and then by the higher threshold. The chosen top-score threshold was **0.3759292312** and was fixed before evaluating the test split. The score is used as a decision heuristic.

## Measured test results

Measured on December 7, 2026, on Windows 11 x64 with an Intel Core i5-12500H, CPython 3.12.16, scikit-learn 1.9.1, NumPy 2.5.5, SciPy 1.18.1, and threadpoolctl 3.8.0. Training and scoring used one CPU thread. In the measured run, fit took **14.37 ms** and scoring the 52 test requests as one batch took **1.3935 ms**. Both times exclude startup and package imports.

The majority baseline had macro F1 **0.100** and classified **10 of 40** known requests correctly. Logistic regression had macro F1 **0.897** and classified **36 of 40** correctly before applying the abstention threshold.

| Intent | Precision | Recall | F1 | Support |
| --- | ---: | ---: | ---: | ---: |
| `general_chat` | 1.000 | 0.700 | 0.824 | 10 |
| `document_question` | 0.833 | 1.000 | 0.909 | 10 |
| `save_memory` | 0.833 | 1.000 | 0.909 | 10 |
| `create_reminder` | 1.000 | 0.900 | 0.947 | 10 |

Confusion matrix for logistic regression before abstention. Rows are actual intents and columns are predicted intents.

| Actual intent | `general_chat` | `document_question` | `save_memory` | `create_reminder` |
| --- | ---: | ---: | ---: | ---: |
| `general_chat` | 7 | 1 | 2 | 0 |
| `document_question` | 0 | 10 | 0 | 0 |
| `save_memory` | 0 | 0 | 10 | 0 |
| `create_reminder` | 0 | 1 | 0 | 9 |

| Split with abstention | Correct among accepted known | Known requests accepted | Unknown requests incorrectly accepted |
| --- | ---: | ---: | ---: |
| Validation | 14/14 | 14/20 | 4/12 |
| Test | 25/25 | 25/40 | 4/12 |

### Error analysis

- The canica arithmetic question was classified as `document_question` without abstention. Three of ten general-chat examples were mislabeled, and the threshold withheld six general-chat examples altogether.
- The query about returning a loan had the correct top intent `document_question`, with a score of 0.28332. The threshold withheld it. Across all known test requests, the threshold withheld 15, including the four that the closed-set model mislabeled.
- The classifier accepted `Dime qué formato de fecha tienes en mi memoria.` as `save_memory` with a score of 0.37908. This is a read request outside the four trained intents. The classifier also accepted a mixed document and memory request as `save_memory` and assigned `document_question` to a calendar cancellation and a purchase request.

These results describe performance on synthetic requests from held-out scenario families. The unknown false-acceptance rate was **33.3%** in the test set. The experiment produces research predictions and metrics independently of assistant command execution.

## Reproduce

Prepare the optional `intent` dependency group as shown in the [README](../../README.md#run-the-spanish-intent-experiment). The runner prints model settings, data summaries, metrics, and error examples as JSON. Its dataset, settings, predictions, and metrics matched when repeated from the locked environment. CPU timings vary across runs. Eight intent tests, five XOR tests, and 49 application tests passed.

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m research.experiments.intent_classification
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests/research/intent -v
```
