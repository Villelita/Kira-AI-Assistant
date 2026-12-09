# Local dashboard evaluation

The evaluation ran on Windows 11 with CPython 3.12.16, Node 24.22.3 for JavaScript syntax validation, and the installed Chrome browser. The dashboard runtime uses the Python standard library and the already configured optional Gmail group. Browser tests used a temporary Chrome profile, a temporary SQLite database, and synthetic Gmail responses with reserved example addresses.

| Check | Observed result |
| --- | --- |
| Windows launcher | Started from a different working directory and handed the loopback URL to the browser. |
| Language switch | Switched Spanish to English, retained English after reload, then switched back to Spanish. |
| Home and Tasks | Loaded real counts from the temporary database, created one task, and marked it complete. |
| Gmail | Listed and selected a simulated message, extracted its HTML text, showed a summary with source lines, and displayed a suggested task. A markup-like subject appeared as plain text. |
| Confirmation | Cancelled a save, confirmed it, and confirmed it again. The database held one copy of the suggestion. Disconnect cleared the review. |
| Layout | Inspected the home screen in Chrome at 1,440 and 390 CSS pixels. The narrower viewport had no horizontal overflow. |

Four HTTP handler tests exercise local asset delivery, session and origin checks, task validation and persistence, and the Gmail review and save boundary. The handlers are tested with in-memory HTTP streams so the tests run in the managed environment. An additional loopback run exercised actual HTTP connections. Across the full suite, 177 application tests and 18 research tests passed.

The first live OAuth consent and Gmail review from the dashboard await owner verification. The browser locale switch translates the interface and date presentation. Email excerpts and saved task titles retain their original content.

## Voice console release

Verified on December 8, 2026, on the [recorded Windows laptop](HARDWARE_ASSESSMENT.md) with Edge 158.0.4370.61, CPython 3.12.16, and Node 24.22.3. The browser test uses the dashboard entry point on an ephemeral loopback port, a clean browser profile, a temporary SQLite database, and an in-memory synthetic Gmail inbox with a reserved sender address. The voice example uses fixed text. The fixtures use no random sampling.

| Check | Observed result |
| --- | --- |
| Voice console | Stepped from standby to listening to the sample response. Switched language while listening, then reloaded to verify the language preference and the initial standby state. Emulated reduced motion and verified the listening ring did not animate. |
| Keyboard and layout | Moved focus and selection to the Tasks tab with the right arrow. Verified no horizontal overflow on any tab at 1,440, 390, and 320 CSS pixels. Inspected screenshots of the summary at 1,440 and 390 CSS pixels. |
| Local tasks | Created and completed a task through the browser. The overview reflected both writes to the temporary database. |
| Gmail shortcut | Opened the Gmail tab while disconnected without authorizing the account. With the synthetic connection, verified the header appeared as plain text and the body was requested only when the shortcut was opened. Cancelled, reopened immediately, and confirmed a local save. The regression check verifies that the earlier close event leaves the reopened confirmation intact. Disconnect cleared the shortcut. |
| Regression suite | All 177 application unit tests and the browser test passed. |

Microphone capture, transcription, synthesis, and voice latency are outside this release. Live Gmail through the browser still awaits owner verification.

## Reproduce

```powershell
node --check src/assistant/dashboard_assets/panel.js
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit -p 'test_dashboard.py' -v
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
node --test tests/browser/dashboard.mjs
& .\scripts\open-dashboard.cmd
```

The browser test requires local loopback access and an installed Chromium browser. It checks the standard Edge and Chrome paths on Windows. Set `DASHBOARD_BROWSER` to use another Chromium executable.
