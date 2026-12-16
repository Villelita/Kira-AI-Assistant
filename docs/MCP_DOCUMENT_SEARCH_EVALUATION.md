# Local MCP document search evaluation

## Scope

The owner approved one read-only MCP search over the local document index. The dashboard accepts an explicit `Busca en mis documentos …` or `Search my documents for …` request from Chat. It displays up to three excerpts with the original file path and line range. The default index already used by the CLI is `.local/knowledge.sqlite3`. Searches use the stored snapshots. Run `index add` to refresh an edited source before searching its updated text. [Index setup](../README.md#index-and-ask-about-local-documents)

The dashboard starts a fresh local stdio process per search using Python's standard library. A limited MCP 2025-11-25 implementation handles initialization, tool discovery, and invocation of a single approved tool. The approved capability is fixed in the application. SQLite FTS5 tokenizes the query, combines terms with OR, ranks matching passages with BM25, and returns the best three. Ranking is lexical and can miss synonyms. The workflow requires no model, account, new package, or network connection. [MCP lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle) · [MCP tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)

The application caps the query at 512 characters, protocol messages at 64 KiB, and the protocol exchange at four seconds. It allows one search per dashboard instance at a time, distinguishes an absent index from a search with no matches, and discards an invalid tool response. The server reads the selected SQLite index with `mode=ro`. Document text and paths are displayed as plain text in Chat and stay outside inference context.

## Results

On December 15, 2026, the Windows environment ran Python 3.12.16 and Node.js 24.24.0. All 254 application tests, 27 research tests, six JavaScript unit tests, and the integrated Edge dashboard test passed. Only synthetic documents were used for evaluation.

| Check | Observed result |
| --- | --- |
| Real stdio process with a synthetic snapshot | Returned the stored excerpt and lines 3–4 after the original file changed. A search for text present only in the live file returned no matches. |
| Read-only access and no index | The SQLite database bytes were unchanged after search, SQLite denied a write on the read-only connection, and a missing index produced a distinct error without creating a directory. |
| Authorization and protocol | Session and origin checks denied unauthorized requests. The server denied tool calls before initialization, unknown tools, and queries with a path argument. Invalid replies were rejected. An unresponsive child process was terminated. |
| Full Edge workflow | The Spanish query returned `notas.md` with lines 3–4. The English query with no matches reported that outcome. Results fit at 320 and 390 pixels. Instruction-like text rendered as an excerpt without model inference or additional tool calls. Imported text did not activate MCP. |

The Edge run measured **475 ms** from **Send** to visible citations for one Spanish query against the temporary index. This is a single timing that includes starting the local process and rendering the result.

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
node --test tests/unit/appointment-draft.mjs tests/browser/dashboard.mjs
```
