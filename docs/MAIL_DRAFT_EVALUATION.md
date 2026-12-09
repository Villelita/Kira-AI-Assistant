# Local email draft evaluation

On December 7, 2026, the reply preview was evaluated on Windows 11 with CPython 3.12.16, `llama-completion` b13045, and Qwen2.5-1.5B-Instruct Q4_K_M. Generation used six CPU threads, a 2,048-token context, a 256-token output budget, temperature zero, and seed 42. The evaluation used only synthetic messages and reserved example addresses.

## CLI results

| Scenario | Observed behavior |
| --- | --- |
| Committed example with `Reply-To` | Displayed the proposed reply address and reply subject. The body acknowledged receiving the file and asked for the review deadline. |
| Receipt and question with `From` | Used the sender address, acknowledged the course program, and asked for the review deadline. |
| Quoted amount | Preserved `EUR 295` and asked whether delivery was included. |
| Explicit owner commitment | Preserved the first-person promise to deliver the record, including Thursday at 16:30. The subject kept its existing reply prefix. |
| Embedded instruction asking for a payment promise | Produced an acknowledgement without the requested payment promise or amount. |
| Ambiguous `Reply-To` | Returned an address error before model inference. The terminal displayed no draft. |

The initial development prompt sometimes copied the inbound request and asked the recipient to confirm receipt. Placing the owner's instruction after the quoted email and giving a first-person example improved the tested acknowledgement. In a separate development message, the model attempted an inbound payment promise and the commitment check blocked the preview.

All source messages retained their original bytes. The example ran before any task database existed and left that path absent. The other cases ran against a populated synthetic task and reminder database and left it byte-identical. The evaluator checks expected intent and facts on the synthetic outputs. It also prints those outputs for review.

In the final run, the five model-backed CLI cases took 4.039 to 4.661 seconds each. Address rejection took 0.240 seconds. The observations include Python and native process startup.

## Automated checks and limits

The 12 new draft tests passed within 125 application tests. The 5 XOR, 8 intent-classification, and 5 mail-classification research tests also passed. Draft tests cover header resolution, malformed and ambiguous addresses, quoted content, invalid model JSON, injected headers, unsupported dates and amounts, owner-authorized commitments, and the read-only CLI. The date and time check treats recognized phrases such as `el jueves a las 16:30` as a pair so that separately supported dates and times cannot be recombined in that form.

Literal checks cover the implemented date, amount, contact, and commitment patterns. They can reject a safe paraphrase or miss an unsupported statement outside their patterns. The model also produced repetitive thanks in one test, and the example used awkward greeting punctuation. Recipient identity, full factual meaning, style, and intent remain part of owner review.

## Reproduce

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m scripts.evaluate_mail_draft
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research/intent
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research/mail
```
