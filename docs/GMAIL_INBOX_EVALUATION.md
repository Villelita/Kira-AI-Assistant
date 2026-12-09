# Gmail inbox evaluation

On December 7, 2026, the metadata-only Gmail command was validated offline on Windows 11 with CPython 3.12.16, `google-auth-oauthlib` 1.5.0, and `google-auth` 2.63.3. The optional `gmail` group was added to the project lockfile, installed in `.venv`, and verified with `uv pip check`. The existing XOR and intent environments remained available.

## Simulated command result

The real `main` CLI entry point used an installed OAuth library with the browser consent result replaced by a synthetic in-memory token. The Gmail network transport returned synthetic JSON. The command requested five results. Two listing pages supplied duplicate and excess IDs. The CLI displayed five distinct rows after seven GET requests, including five individual metadata fetches. It decoded an accented subject, displayed UTC timestamps, and omitted a body marker and the synthetic token from terminal output. The local client JSON and populated synthetic task database retained their original bytes.

The simulated CLI run took 10.19 ms inside Python. The timing measures local parsing and mocked I/O. Live OAuth and API latency have yet to be measured.

## Verification

The 16 Gmail tests passed within 141 application tests. The 5 XOR, 8 intent-classification, and 5 mail-classification research tests passed as well. Tests cover:

- The exact `gmail.metadata` scope, PKCE challenge and state, bounded browser configuration, denied consent, and mismatched grants.
- ASCII and MIME-encoded headers, UTC conversion, missing fields, disappearing messages, repeated page tokens, and bounded result and page counts.
- HTTPS GET-only request shape, header-only field selection, redirect rejection, timeouts, throttling, and sanitized errors.
- Terminal rendering, OAuth log suppression, and unchanged task storage.

## Owner-confirmed live run

A local socket preflight returned a permission error for loopback in the managed Codex session. After setting up the Google desktop client JSON, the owner reported that `mail inbox` worked with their account from PowerShell. The live result is based on the owner's report. The recorded timings and message counts above come from the synthetic run. The project retains no live message samples or tokens from this check.

## Reproduce

```powershell
$env:UV_PYTHON_INSTALL_DIR = Join-Path (Get-Location) '.uv-python'
$env:UV_CACHE_DIR = Join-Path (Get-Location) '.uv-cache'
uv sync --locked --no-python-downloads --managed-python --group xor --group intent --group gmail --no-build
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit -p 'test_gmail.py' -v
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
```

Run the [desktop setup](../README.md#list-gmail-inbox-headers) for live verification. Gmail's metadata scope covers headers and labels. Reading message bodies requires a separate scope. [Gmail scopes](https://developers.google.com/workspace/gmail/api/auth/scopes)
