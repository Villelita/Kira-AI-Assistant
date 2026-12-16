# Approved public web reading evaluation

## Scope and method

In the local dashboard, paste a direct HTTPS URL from `docs.python.org` or `developer.mozilla.org` into Chat and select **Send**. Spanish `Resume este enlace` and English `Summarize this link` before the URL take the same route. A successful result displays a title, up to three distinct excerpts, and the approved source link. A failed read keeps the draft available for editing or retry.

The extractor uses Python's standard library. It reads UTF-8 HTML, prefers paragraphs inside `main` or `article`, excludes common navigation, script, and collapsible panels, and selects the first three distinct sentence-length excerpts between 40 and 360 characters. Selection is deterministic and favors introductory content. Excerpts retain the source language, and the bilingual controls follow the selected dashboard language. This workflow requires no model, Google account, or additional package. [Python HTTP client documentation](https://docs.python.org/3.12/library/http.client.html)

The current allowlist uses exact hostnames. Requests use the standard HTTPS port and omit credentials. A URL can contain a section fragment, which is preserved for the source link and omitted from the network request. The reader rejects query parameters, redirects, compressed responses, and content other than direct HTML. It reads at most 1 MiB and uses an eight-second transport budget beginning before DNS. OS DNS resolution can return after that deadline. The reader does not run page scripts or download dependent resources. Short, complex, or script-rendered pages may yield few or no excerpts.

## Verification

The synthetic tests use fixed HTML and mocked network responses designed for this feature. No account data is needed. Unit coverage includes session and origin checks, strict URL validation, DNS answers containing nonpublic addresses, address pinning, TLS errors, a single outbound GET, redirects, content type and size, missing text, timeout, and retry. The Edge dashboard test covers both languages, the source URL and 320 and 390 pixel layouts, status and retry behavior, and the path for links imported from OCR or voice. HTML-like and instruction-like excerpts stayed plain text and generated no model request or additional tool action.

On the Windows project machine, Python 3.12.16 passed 246 application tests and 27 research tests. Node 24.24.0 passed all six appointment tests and the integrated Edge dashboard test.

Two public page reads used the authenticated loopback `POST /api/chat/web` endpoint on December 15, 2026. Both returned HTTP 200, the original URL, and three excerpts. Times are single observations from request start to received result.

| Public source | Observed result | Elapsed |
| --- | --- | ---: |
| [Python `zoneinfo`](https://docs.python.org/3.12/library/zoneinfo.html) | The first excerpt describes Python's implementation of IANA time zones. | 258 ms |
| [MDN `URL`](https://developer.mozilla.org/en-US/docs/Web/API/URL) | The returned excerpts include availability in Web Workers and introductory material about the URL API. | 457 ms |

Run the application suite and integrated dashboard check from the repository root to reproduce the synthetic evaluation.

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
node --test tests/unit/appointment-draft.mjs tests/browser/dashboard.mjs
```
