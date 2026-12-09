# Local email classification evaluation

On December 7, 2026, the rule-based triage and TF-IDF logistic-regression experiment were evaluated on Windows 11 using CPython 3.12.16, scikit-learn 1.9.1, NumPy 2.5.5, and SciPy 1.18.1. The experiment used one numerical-library thread and seed 42. [Hardware assessment](HARDWARE_ASSESSMENT.md#phase-3-email-classification)

## Labels and dataset

| Label | Annotation rule |
| --- | --- |
| `action_required` | The text clearly requests a response, confirmation, or action from the recipient. |
| `informational` | The text shares an update and establishes no current action for the recipient. |
| `review` | The current text has conflicting or insufficient evidence, including uncertain assignment. |

The [versioned Spanish dataset](../research/data/mail_es_v1.csv) contains 90 authored synthetic emails. Entire scenario families were assigned to one partition. The loader validates labels, rejects normalized duplicates, and enforces family isolation. The median length after filtering and text normalization was 13 words in each partition. The recorded data SHA-256 was `024a350dcb6e2340a350444a92907e5370c15362d075032073984c20af2795be`.

| Partition | Families | Action required | Informational | Review |
| --- | ---: | ---: | ---: | ---: |
| Training | 14 | 21 | 21 | 0 |
| Validation | 6 | 6 | 6 | 6 |
| Held-out test | 10 | 12 | 12 | 6 |

## Method

The rule baseline looks for explicit decision signals in the subject and current body. The research model uses the same filtered body and fits normalized Spanish word unigrams and bigrams on training text. TF-IDF multiplies term frequency by inverse document frequency, then L2-normalizes each message vector. Regularized logistic regression maps a weighted sum of features through a sigmoid to estimate the action score. The shared pipeline also supports the separate intent experiment. [TF-IDF term weighting](https://scikit-learn.org/stable/modules/feature_extraction.html#tfidf-term-weighting) · [Logistic regression](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.LogisticRegression.html)

Only the training split determines the 674-entry vocabulary and model weights. The validation objective assigns five penalty points to an action mail labeled informational, two to giving a definitive label to an ambiguous mail, and one to other errors. It selected an informational cutoff of 0.4604 and an action cutoff of 0.5136. Scores between them go to review. The cutoffs were applied unchanged to the held-out split. Scores are model estimates from synthetic data.

## Held-out results

| Metric | Rules | TF-IDF and logistic regression |
| --- | ---: | ---: |
| Action messages labeled action | 6/12 | 11/12 |
| Action messages left for review | 6/12 | 1/12 |
| Action messages labeled informational | 0/12 | 0/12 |
| Action precision | 100% | 64.7% |
| Action recall | 50.0% | 91.7% |
| Informational precision | 100% | 100% |
| Informational recall | 58.3% | 66.7% |
| Ambiguous messages left for review | 6/6 | 1/6 |
| Review precision | 35.3% | 20.0% |
| Review recall | 100% | 16.7% |
| Macro F1 | 0.642 | 0.580 |

The rules left an implicit licensing request and a request to vote in the review queue. The fitted model caught those and labeled five ambiguous messages and one informational message as requiring action. The CLI uses the rules to retain traceable evidence and avoid those false action alerts on this fixture. Requests sent to review still need owner attention. The dataset is synthetic and small, and thresholds should be reassessed with authorized representative examples before deployment.

One measured run took 17.7 ms to fit the model on 42 examples. Classification of the 30 test messages took 0.55 ms for rules and 3.79 ms for the model. Those timings exclude imports, MIME parsing, and CLI process startup.

## CLI and tests

Four real CLI cases used synthetic `.eml` files to confirm an action label, an informational label, a review label after quote filtering, and a review label for conflicting evidence. Checks confirmed that classification left each source file and the populated synthetic task and reminder database byte-identical. The committed sample shows the action evidence at decoded body line 3.

The suite passed 103 application tests, 5 XOR tests, 8 intent-classification tests, and 5 mail research tests. The 13 new tests cover rule behavior, CLI boundaries, the frozen dataset, train-only vocabulary, validation-only threshold tuning, and held-out score accounting.

## Reproduce

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m src.assistant mail classify .\examples\correo-accion.eml
& .\.venv\Scripts\python.exe -B -X utf8 -m research.experiments.mail_classification
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research/intent
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research/mail
```
