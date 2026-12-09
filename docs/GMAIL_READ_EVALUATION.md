# Gmail reading evaluation

The `mail read` command was evaluated offline on Windows 11 with CPython 3.12.16, `google-auth-oauthlib` 1.5.0, and `google-auth` 2.63.3. The existing Gmail dependency group covers both Gmail commands.

## Simulated command result

The CLI entry point used the real OAuth library to prepare a desktop authorization request with `gmail.readonly` as the sole scope. The test replaced browser consent and provider transport with a synthetic token and response. The command made one GET request for the selected ID. The response contained an accented subject, a quoted-printable Spanish plain-text body, an HTML alternative, an attachment, and a quoted previous line. The output showed an `action_required` label and the associated body evidence, alongside one extractive summary line with its source number. The HTML, attachment contents, quoted previous line, and synthetic token were absent from the output. The client JSON and populated task database remained byte-for-byte identical and the test directory gained no files.

All 24 Gmail tests passed, including eight added for message reading and its scope handling. The full application suite passed 149 tests. The research suites passed 5 XOR, 8 intent-classification, and 5 mail-classification tests.

The new cases also verify independent classification and summary views, the default plain-text view, HTML-only messages, mismatched grants, invalid IDs before authorization, missing or wrong messages, invalid Base64URL, and wire and decoded size limits. The tests measure command behavior and request count with synthetic data.

## Owner-confirmed live run

The managed session's Google sign-in timed out. The owner then confirmed that the reading step worked from their local PowerShell. The reproduction path lists inbox metadata, selects the first result, and requests `gmail.readonly` to open that message. The live result is based on the owner's report. The project recorded neither live message content nor live performance measurements. [Live setup](../README.md#read-a-selected-gmail-message)

## Reproduce offline

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit -p 'test_gmail.py' -v
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research/intent
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research/mail
```
