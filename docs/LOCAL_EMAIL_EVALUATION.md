# Local email inspection evaluation

On December 7, 2026, the local email workflow was evaluated on Windows 11 with project CPython 3.12.16 and the standard-library email parser. All evaluated messages are synthetic and use reserved example addresses. The CLI evaluator uses independent Python processes and a temporary database containing one synthetic task and reminder.

## CLI results

| Scenario | Observed result | Elapsed |
| --- | --- | ---: |
| UTF-8 quoted-printable workshop email | Decoded accented subject and sender. One suggestion from decoded body line 3. | 210.3 ms |
| ISO-8859-1 multipart email | Selected plain text and produced one suggestion from line 3. The HTML alternative, attached text, and forwarded email were absent from the preview. | 213.6 ms |
| UTF-8 Base64 body | Decoded the text and produced one suggestion from line 1. | 209.2 ms |
| HTML-only email | Displayed the headers and missing-plain-body status. Zero suggestions. | 209.9 ms |
| Corrupt Base64 body | Displayed the headers and unreadable-body status. Zero suggestions. | 211.0 ms |
| Multipart message with no boundary | Exited with a MIME structure error. | 215.4 ms |
| Message over 16 MiB | Exited with the size-limit error. | 212.1 ms |

The SHA-256 of every input file was the same after inspection. A preview started without a database left the path absent, and the populated task and reminder database retained its original SHA-256. Timings are single observations and include Python process startup.

## Automated checks

All 10 email tests passed within the 95 application tests. The 5 XOR tests and 8 intent-classification tests also passed. Email checks cover accented headers, two transfer encodings, MIME alternatives and related roots, attachments named without a disposition, forwarded messages, malformed or unreadable input, source-line attribution, and terminal control characters.

## Reproduce

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m scripts.evaluate_mail
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit -v
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research -v
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research/intent -v
```

The task suggestions use the existing rules extractor, with the coverage observed in the [Spanish commitment evaluation](COMMITMENT_EXTRACTION_EVALUATION.md). Inspected headers are the values stated by the file. The supported preview body is plain text.
