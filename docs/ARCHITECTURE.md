# Architecture

The proposed production system is a local-first modular monolith. The CLI gives the first text workflow a direct entry point. FastAPI, a user interface, and audio transports can later call the same application service. Model inference runs behind an adapter so the application can evaluate or replace the runtime independently.

## Components

| Component | Responsibility |
| --- | --- |
| AI core and application service | Accept conversational requests or authorized events with an actor and correlation ID. Return a response, draft, or structured action request. |
| Agent orchestrator | Assemble context, coordinate inference and retrieval, enforce workflow time and tool budgets, and route action requests to the execution boundary. |
| Model inference engine | Load an approved local model, enforce context and generation limits, and stream text. Benchmark small multilingual quantized models with `llama.cpp` as the first candidate. Evaluate Ollama if simplified model management is more useful for the selected workflow. |
| Memory manager | Manage recent context and durable owner-inspectable entries. Track provenance and retention. Apply visibility and deletion rules before returning results. |
| Knowledge retrieval | Ingest authorized documents, retain stable source references, and return access-scoped passages. Compare a lexical baseline with embeddings and semantic retrieval before adopting an index. |
| Tool registry, permissions, and MCP | Describe tool inputs and outputs, validate calls, and enforce authorization at execution. Expose each approved MCP capability through the same boundary. |
| Events, scheduling, and tasks | Persist due times, source identifiers, and job states. Dispatch reminders and approved connector events through the application service. |
| Email, calendar, and web connectors | Use provider-specific adapters to normalize data and errors. Separate account read scopes, draft generation, and authorized writes. |
| Voice processing | Capture or receive audio, detect utterance boundaries, stream transcription and responses, and support interruption. Measure each stage with CPU and GPU contention where relevant. |
| Telephony gateway | Validate provider events and apply contact, disclosure, and consent rules before routing call audio. Track the call and transcription state independently of the model. |
| Data analytics | Transform approved datasets, evaluate predictive models, and export sanitized operational metrics for Power BI. |
| API and user interface | Own client transport, input handling, review surfaces, and presentation. Use application interfaces for business behavior and permission decisions. |
| Observability and audit | Correlate requests, events, model runs, permission decisions, and execution results. Keep operational metrics and action audit records accessible according to their sensitivity. |

## Main flows

1. **Conversation.** A client submits a turn. The orchestrator retrieves scoped context and calls the model adapter. The service streams the response and persists approved history. If a model requests an action, the tool registry validates it and the permission manager returns an allow, deny, or approval-required result.
2. **Proactive event.** A timer or verified connector records an event. A worker claims the event and loads the authorized scope for that workflow. The same application service produces a notification, draft, or action request. A job records attempts and outcome so queued work can resume after restart.
3. **Document retrieval.** Ingestion records source identity and permissions. Queries search visible items and return passages with source references. The response can identify insufficient evidence. Deletion updates the source record and its derived index entries.
4. **Voice or telephone.** An audio adapter converts input to text and routes it through the conversational service. It synthesizes the resulting text for playback. The telephony gateway additionally enforces contact authorization and disclosure and consent state at the relevant stages.

## Phase 1 local text

The first production workflow lets the owner start a Spanish text conversation in PowerShell, save it by choice, and resume it after restarting the CLI. One CLI session uses one inference request at a time.

### Inference and context

A chat template encodes message roles and text as tokens. The model predicts successive tokens conditioned on the input and the tokens it has generated. Quantization stores weight groups at lower precision, reducing the weight footprint and potentially affecting answer quality. The runtime also needs memory for buffers and the attention key-value cache, which grows with active context. The GGUF file size is a storage measurement. Peak memory and response speed will be measured on the laptop.

| Boundary | Implementation |
| --- | --- |
| Command-line client | Start an ephemeral conversation or explicitly create or resume a saved session. Display the response as it arrives. Keep terminal prompts and slash commands in the client layer. |
| Conversation service | Assemble the selected session's messages and system instruction. Start with a 2,048-token context and reserve up to 256 tokens for the reply. Validate the token budget using the selected model's rendered prompt, omit the oldest complete turns from inference as needed, and surface a clear error when the newest input alone exceeds the budget. Preserve saved history independently of prompt trimming. |
| Inference adapter | Call the HTTP streaming chat endpoint of a project-local `llama-server` process bound to `127.0.0.1`. Start it with the CLI and shut it down when the CLI exits. Use a per-process credential passed at runtime and explicit startup and request timeouts. Keep the client unaware of model-specific HTTP details. [llama.cpp server documentation](https://github.com/ggml-org/llama.cpp/blob/b13045/tools/server/README.md) |
| Conversation store | Use Python's standard-library `sqlite3` with separate session and turn identities. Save completed exchanges atomically. Provide owner-controlled inspection and deletion of saved sessions. Ephemeral conversation bodies stay out of SQLite. |
| Audit and data handling | Store saved text in a local, unencrypted database excluded from version control. Keep it until the owner deletes the session. Audit saved-session operations with outcome, time, and session identifier while keeping message text and runtime credentials out of audit records. |

### Baseline and alternatives

The baseline uses the official `llama.cpp` b13045 Windows x64 CPU package and the official `Qwen2.5-1.5B-Instruct` GGUF in `Q4_K_M`. The offered CPU package is about 24 MB and the weights are about 1.1 GB. The model card lists Spanish and the Apache 2.0 license. The [setup script](../scripts/setup-llama.ps1) pins the published checksums and verifies the files before use. [Windows CPU release package](https://github.com/ggml-org/llama.cpp/releases/expanded_assets/b13045) · [Qwen model card](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) · [GGUF file and checksum](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/main/qwen2.5-1.5b-instruct-q4_k_m.gguf)

CPU gives a reproducible starting point with the existing Python environment and avoids contention with the Windows desktop for VRAM. Partial GPU offload adds backend and memory variables to measure and can be compared against the CPU baseline if latency calls for it. Ollama provides a local API and manages model downloads for the user. The `llama.cpp` package gives the project direct control over the chosen GGUF, version, and runtime options. [Ollama for Windows](https://docs.ollama.com/windows)

<a id="phase-2-lexical-retrieval-proposal"></a>

## Phase 2 lexical retrieval

The first document workflow lets the owner explicitly index local UTF-8 `.txt` and `.md` files, ask a question from the CLI, and inspect the exact source passage behind each citation. It establishes a lexical baseline for the semantic retrieval comparison planned for P03.

| Boundary | Implementation |
| --- | --- |
| Ingestion | Read explicitly selected UTF-8 files and preserve filenames, line ranges, and a hash of the indexed revision. Split within paragraph boundaries into passages of up to 1,200 characters. Reindexing replaces an updated file's passages in a single transaction. A removal command clears the selected file's copies and entries from the index. |
| Local index | Use a SQLite database under `.local` distinct from the conversation store. Use FTS5 with `unicode61 remove_diacritics 2`. Convert question terms into quoted FTS5 terms, bind the query, and rank eligible passages with BM25. Break score ties deterministically. [SQLite FTS5](https://sqlite.org/fts5.html) |
| Grounded answer | Use the `ask` command to give the model up to three ranked passages as untrusted data. Verify the rendered prompt fits the token budget. The model selects a passage or abstains. A second request uses only the selected passage to generate the answer. If retrieval returns no passages, report insufficient evidence directly. |
| Citation validation | Accept the selection only if it resolves to a passage actually sent to the model. Buffer the answer and attach the selected passage's filename and line range. If the selection is invalid or the generated answer has an incompatible reference, display retrieved excerpts. Evaluate factual support separately from identifier validity. |

BM25 gives more weight to uncommon matching terms, limits the effect of repetition, and adjusts for passage length. Accent folding helps queries typed without accents and can also collapse distinct Spanish words. A substring scan is easy to inspect on a tiny corpus and offers limited ranking. Embeddings can match paraphrases with different vocabulary. They add an encoder and vector storage and will be evaluated against the same labeled questions after the lexical baseline. [SQLite tokenization and BM25](https://sqlite.org/fts5.html#the_bm25_function)

The SQLite 3.53.1 installed in the project successfully created an in-memory FTS5 table and ranked sample passages. The [lexical retrieval evaluation](LEXICAL_RETRIEVAL_EVALUATION.md) records the measured end-to-end behavior and the limitations of ranked lexical matches.

<a id="phase-2-semantic-retrieval-proposal"></a>

## Phase 2 semantic retrieval

The `search` and `ask` commands expose an opt-in semantic mode. BM25 is the default and serves as the comparison baseline. Both modes use the existing passage boundaries and citation pipeline.

An embedding is a fixed-length vector that represents a question or passage. Normalize both vectors to unit length. Their dot product then equals cosine similarity, which measures how closely their directions align. Rank the existing passages by this score with deterministic tie-breaking. Related vocabulary can improve retrieval, and a high similarity score can occur even when a passage lacks the fact the user asked for.

| Boundary | Implementation |
| --- | --- |
| Local encoder | Use the official `Qwen3-Embedding-0.6B` Q8_0 GGUF with `llama.cpp` b13045 in embeddings mode and last-token pooling. Verify its SHA-256 before launch. The encoder returns 1,024 dimensions, applies a retrieval instruction to the query, and receives the filename stem with each passage to provide document context. Start it on loopback and close it before launching the answer model for a semantic `ask`. |
| Embedding lifecycle | `index embed` builds missing vectors for existing indexed snapshots in batches. SQLite stores normalized little-endian float32 vectors with source revision, passage identity, and a key for the pinned model and settings. Source refresh and removal invalidate vectors atomically. The write revalidates the source revision and text after embedding work outside the transaction. |
| Ranking and answers | Compare current vectors by exact cosine similarity and return up to three passages. Report empty or partial coverage so the owner can rebuild. Use the same source selection, citation validation, and excerpt fallback as lexical answers. |
| Evaluation | Run both modes on the original development cases and an additional labeled Spanish set prepared before measurement. Measure retrieval separately from encoder startup and answer generation, and check generated claims against their cited lines. |

The official 639 MB GGUF is available in `.local/models` with the publisher's SHA-256 verified. The installed `llama.cpp` b13045 produced 1,024-dimensional vectors on CPU with last-token pooling in a standalone compatibility check. [Hardware assessment](HARDWARE_ASSESSMENT.md#phase-2-embedding-preflight) · [Qwen GGUF model card](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF) · [Query format](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) · [llama.cpp b13045 server](https://github.com/ggml-org/llama.cpp/blob/b13045/tools/server/README.md#post-v1embeddings-openai-compatible-embeddings-api)

`multilingual-e5-small` offers 384-dimensional vectors and a smaller vector footprint. Its published ONNX or PyTorch path adds a runtime to validate. With Qwen, the existing CPU engine can serve both model roles in separate processes. A separate approximate index can reduce scan time at larger scales and adds indexing and tuning work. Revisit it or a hybrid lexical-semantic ranking after measuring both retrieval modes. [Multilingual E5 model card](https://huggingface.co/intfloat/multilingual-e5-small)

<a id="phase-2-personal-memory-proposal"></a>

## Phase 2 personal memory

The first durable-memory workflow lets the owner store a short preference or fact and reuse it in a new chat. This addresses the durable-memory portion of P02. The CLI provides explicit `memory set`, `memory list`, `memory show`, and confirmed `memory remove` operations. The `chat --memory` flag opts the current chat into reading relevant entries.

| Boundary | Implementation |
| --- | --- |
| Storage and ownership | Store a normalized label, its value, creation and update timestamps, and manual provenance in `.local/memory.sqlite3`. Labels are up to 80 characters and values are up to 700 characters. Updating a label replaces its current value in one transaction. Removal targets one specified label. |
| Retrieval | Normalize labels and the current question into case-insensitive, accent-tolerant terms while preserving the distinction between `ñ` and `n`. Require all meaningful label terms. Rank an exact label mention first, then prefer labels with more matching terms. Return up to three entries that pass the prompt-control filter. |
| Conversation | Attach selected labels and values as reference data before the current request. Apply the existing rendered token count and reply reserve. Drop lower-ranked memory before older turns and preserve the latest exchange before dropping the highest-ranked entry. The prompt gives the current instruction priority over stored preferences. The CLI shows the labels included in context. |
| Permission and retention | Explicit owner commands write to memory. Opted-in chats open memory read-only. Commands such as `memory show` preserve access to entries filtered out of model context. A prior saved transcript may contain messages or replies that already repeated a removed value. |

An exact label lookup offers predictable behavior and can miss paraphrases. A semantic index could improve paraphrase coverage and introduces embedding cost and the risk of retrieving unrelated personal facts. The first implementation uses narrow lexical matching so selection is cheap and inspectable. Automatic extraction from conversations would require its own approval and evaluation of which facts are worth keeping.

The [evaluation](PERSONAL_MEMORY_EVALUATION.md) records the retrieval rules, response outcomes with Qwen, and limits of the focused lexical filter.

<a id="phase-3-local-reminder-proposal"></a>

## Phase 3 local reminders

The first proactive workflow schedules a one-time reminder and presents it through a foreground terminal watcher. A reminder becomes due when the current UTC time reaches or exceeds its stored deadline. `reminder add` accepts a short relative duration such as `--in 5m` or an explicit date-time with a UTC offset via `--at`. Both forms produce the same UTC representation. The CLI also provides `reminder list`, `reminder cancel`, `reminder watch`, and `reminder inbox`. [Python date and time types](https://docs.python.org/3.12/library/datetime.html#aware-and-naive-objects)

| Boundary | Implementation |
| --- | --- |
| Scheduling | `ReminderStore` stores a stable ID, text, UTC deadline, and state in `.local/reminders.sqlite3`. It uses `pending`, `notified`, and `cancelled` states. Here `notified` means the local notification was recorded in the inbox. |
| Watcher | The foreground CLI checks the pending deadline index immediately and once a second between polls. It samples the UTC wall clock at each poll and processes overdue pending reminders on startup. Idle polls read the index. |
| Atomic notification | A guarded update claims due pending reminders under the SQLite write lock. In the same transaction, the store inserts one inbox row per reminder ID. Cancellation can update only a pending reminder. Transactions serialize the outcomes when cancellation competes with a watcher. [SQLite transactions](https://sqlite.org/lang_transaction.html) |
| Presentation and recovery | Print a newly committed notification in the watcher terminal. The inbox provides a durable record after restart, including a notification whose transaction committed just before the process stopped. The uniqueness guarantee applies to the persisted record. |

A foreground polling loop and SQLite are enough for one local worker and one-time deadlines. A dedicated scheduler becomes useful for recurrence and more complex scheduling policies. A Windows startup task could start a watcher at login and would be a separate system change. The first watcher runs while the user has it open and the computer is active. The model and the intent-classification experiment are outside the reminder execution path.

### Environment check

The existing Python 3.12.16 environment normalized equivalent offset-qualified timestamps to the same UTC instant. It lacked IANA data for `America/Mexico_City`, so the CLI uses explicit numeric offsets and relative durations. The [reminder evaluation](LOCAL_REMINDER_EVALUATION.md) records real CLI process restarts, concurrent watchers, terminal delivery timings, and a transaction rollback test.

<a id="phase-3-local-task-proposal"></a>

## Phase 3 local tasks

The workflow tracks manual commitments that can remain open, become overdue, and be marked complete. `task add` creates a task with an optional deadline. It accepts either a relative duration through `--due-in` or an ISO date-time with a numeric UTC offset through `--due-at`. The explicit `--remind` option requires a deadline and schedules one notice at that instant. `task list` shows open tasks, including overdue tasks. `task list --all` includes completed tasks, and `task done <TASK_ID>` records completion.

| Boundary | Implementation |
| --- | --- |
| State and time | `TaskStore` records an ID, title, creation instant, optional deadline, optional completion instant, and optional reminder ID using the same UTC clock and fixed-width timestamps as reminders. Listing computes whether an open task is overdue. A repeat completion returns the existing record and preserves its timestamp. |
| Storage and validation | Task writes initialize an additional table in the existing reminder database. A nullable, unique foreign key links a task to its optional reminder. Task lists open the database read-only and handle the earlier schema as an empty task list. The existing reminder and inbox tables serve the delivery path. [SQLite foreign keys](https://sqlite.org/foreignkeys.html) |
| Creation and completion | Task creation and insertion of its optional reminder share one transaction. Completing a task and cancelling its pending reminder share another. The watcher and completion command compete for the SQLite write lock. Completion committed first suppresses the pending notice. A notice recorded first stays in the inbox. An explicitly cancelled reminder leaves its task and deadline available to the owner. [SQLite transactions](https://sqlite.org/lang_transaction.html) |
| Execution scope | Explicit CLI commands own task writes. The existing foreground watcher handles delivery. The first task workflow uses the local standard-library runtime and one-time reminders. |

A separate task database would give tasks an independent storage lifecycle and require coordination with reminder writes. Sharing the current database keeps this relationship transactional with one connection, at the cost of a shared backup and retention boundary. Keeping reminders and tasks in separate tables gives each its own lifecycle and preserves standalone reminder commands.

The [local task evaluation](LOCAL_TASK_EVALUATION.md) records compatibility with a database initialized by the reminder workflow, persistence across processes, and the outcomes of completing tasks before and after delivery.

<a id="phase-3-commitment-extraction-proposal"></a>

## Phase 3 commitment extraction

The first P07 workflow reviews Spanish notes from a selected local UTF-8 `.txt` or `.md` file. `task extract <FILE>` presents a suggested action, the source line, a literal evidence quote, and any stated owner and deadline. A reviewed candidate can be entered through the existing `task add` workflow. The extraction command ends at the terminal preview and runs independently of task, reminder, and conversation storage.

| Boundary | Implementation |
| --- | --- |
| Source and context | A bounded reader accepts up to 8 KiB. The model sees numbered nonblank lines with Markdown headings omitted and original line numbers retained. A conservative UTF-8 byte bound checks the rendered prompt with 384 tokens reserved for a reply in the 2,048-token context. The runner returns an error when the prompt exceeds this budget. |
| Candidate generation | The default rules use anchored Spanish commitment phrases and a small set of deadline patterns. `--mode model` starts the installed `llama-completion` executable with the Qwen2.5-1.5B-Instruct CPU model and a JSON grammar. The one-shot native process receives a prompt and schema in a temporary directory and runs independently of the chat server. |
| Validation and review | Validate JSON shape and field types. Require a cited source line containing the evidence quote. Retain owner and deadline values that occur on that line and mark missing fields as unknown. Omit duplicate actions on the same line and candidates without a valid quote. Present the original line and evidence alongside the suggestion for review. |
| Deadline and owner | Preserve literal due phrases. Only an offset-qualified ISO time can be parsed to UTC for display. Relative dates and dates without a time or offset appear for confirmation. The owner's explicit `task add` command remains the scheduling boundary. |
| Permissions | The document enters the prompt as data with literal ChatML marker prefixes escaped. The command has advisory output and reads neither chat history nor task storage. |

Hand-written rules are a small, inspectable baseline for common Spanish commitment phrases and exact spans. Their coverage depends on language variants represented in the rules. The local model can handle more phrasing variants and can also misread negation, intent, or dates. Schema-constrained generation aids parsing. Independent source validation and owner review address different parts of extraction quality.

### Initial model check

The session received a permission error connecting to the model server on loopback. A direct `llama-completion` probe used the same installed build b13045 and Qwen2.5-1.5B-Instruct Q4_K_M model on six CPU threads, with temperature zero, seed 42, and a schema constraint. It processed four synthetic notes in 3.69 to 4.81 seconds each, including model startup per invocation. All four outputs contained structured JSON. The model identified Ana and the explicit date but paraphrased the action, proposed two false tasks from completed or negated statements, and copied a relative date while missing the stated owner. In the embedded-instruction case it emitted a candidate with a literal `"null"` action for the instruction line and a separate candidate for the genuine commitment.

The preview separates the suggestion from the literal source quote. A quote check can reject fabricated spans. Completed and negated actions can still contain literal evidence, so the [held-out evaluation](COMMITMENT_EXTRACTION_EVALUATION.md) measures extraction errors independently. The four exploratory notes and the README example were used for development.

<a id="phase-3-local-email-inspection-proposal"></a>

## Phase 3 local email inspection

The first P05 workflow opens a user-selected local `.eml` file through `mail inspect <FILE>`. It displays the subject, sender and recipient headers, date header, and the decoded plain-text body. The `--actions` flag runs the existing rules-based commitment preview on that body and displays candidates with evidence. The owner can record a reviewed candidate through `task add`.

| Boundary | Implementation |
| --- | --- |
| File and MIME parsing | Read one local regular file up to 16 MiB. The standard-library `BytesParser` with `policy.default` parses headers and MIME structure. Transfer decoding recovers the body bytes and the declared character set maps those bytes to text. Structural errors produce a CLI error. [Python email parser](https://docs.python.org/3.12/library/email.parser.html#email.parser.BytesParser) |
| Body selection | Use `get_body` with a plain-text preference. Treat named file parts as attachments and leave attached messages out of the body. A missing part or a failed body decode leaves the headers available alongside a body status. [Python email body selection](https://docs.python.org/3.12/library/email.message.html#email.message.EmailMessage.get_body) |
| Output and provenance | Display header values as claims from the file. Render the body as numbered terminal text and remove escape sequences' control characters. Candidate evidence uses the decoded body line number. |
| Execution boundary | Inspect the selected file on demand and print to the terminal. The optional commitment preview runs the existing rules on the decoded body. The workflow does not open attachment payloads, fetch remote content, or open application databases. |

Parsing `.eml` first makes message decoding and action provenance testable with synthetic inputs using the current Python environment. Adding HTML-to-text handling would cover more messages and require separate decisions about quoting, text conversion, and resource loading. A provider connector would support live folders and synchronization. It also introduces account authorization, token handling, and provider-specific behavior. The output of this local reader can inform the message representation for that later connector.

The [local email evaluation](LOCAL_EMAIL_EVALUATION.md) verifies international headers, Base64 and quoted-printable bodies, attachment isolation, and unchanged input and database files across independent CLI processes.

## Phase 3 local email classification

`mail classify <FILE>` reuses the local `.eml` inspection boundary. It receives subject and decoded plain-body lines. Triage strips common quoted lines, stops at recognized reply or forwarding separators, and preserves source line numbers for review.

| Boundary | Implementation |
| --- | --- |
| Decision | Explicit requests yield `action_required`. Information-only markers yield `informational`. Conflicting or absent signals and missing readable body text yield `review`. |
| Evidence | The CLI prints the subject, category, reason, and the matched source line or subject when one exists. |
| Evaluation | A research pipeline uses the same filtered text to fit TF-IDF and logistic regression on the synthetic training split. Validation selects an abstention interval. The held-out split measures action coverage, action messages marked informational, and ambiguous cases routed to review. |
| Execution | The CLI performs local inspection and terminal output using the standard library. The experimental model is run through the research entry point. |

The rules shipped in the CLI keep the decision traceable and routed all six ambiguous test samples to review. The experimental model detected more actions and promoted five ambiguous test samples into action. [Email classification evaluation](MAIL_CLASSIFICATION_EVALUATION.md)

<a id="phase-3-local-email-summary-proposal"></a>

## Phase 3 local email summary

`mail summarize <FILE>` shows the subject and a short extractive summary of a selected local `.eml` message. Each excerpt identifies its line or line range in the decoded plain-text body. This supports review of decisions, requests, dates, and changes before drafting a response.

| Boundary | Implementation |
| --- | --- |
| Source | Reuse the MIME reader and current-body filtering. Common quoted lines, recognized reply sections, signatures, and standalone greetings stay outside the candidate excerpts. Original decoded body line numbers are preserved. |
| Selection | Group contiguous body lines while retaining wrapped paragraphs and separating list items and explicit update headings. Score subject overlap, request and decision cues, and dates. Omit duplicates and whole excerpts that exceed the budget of three excerpts and 650 source characters. |
| Corrections | Put selected explicit changes first. Check selected excerpts for overlapping topics with differing dates, and for potentially superseded details around an explicit update. Display a review notice with the affected line numbers. |
| Execution | Print original excerpt text through the existing terminal formatter. The command uses the read-only local email boundary. |

Selecting the first excerpts provides a positional baseline. Ranking can surface facts later in the message and can miss paraphrased or implicit details. Generative summarization can produce smoother prose and requires checking factual claims against the source. The [summary evaluation](MAIL_SUMMARY_EVALUATION.md) compares ranked and positional excerpts at the same budget. [Maynez et al., faithfulness in abstractive summarization](https://aclanthology.org/2020.acl-main.173/)

### Initial comparison

Two synthetic Base64 emails were decoded through the existing reader. In both, the first two visible lines missed a correction on decoded body line five. Prioritizing an explicit change cue included both corrections while retaining an earlier excerpt. The installed CPU model recognized both changes in one-sentence summaries and added an unsupported technical reason to the cancellation. These development cases were excluded from the held-out evaluation.

## Phase 3 local reply drafts

`mail draft <FILE> --instruction <TEXT>` opens a selected local `.eml` and prints a proposed recipient, reply subject, and Spanish body. The owner's explicit instruction supplies the reply goal. The incoming message supplies contextual data.

| Boundary | Implementation |
| --- | --- |
| Recipient and subject | Parse one valid reply address from `Reply-To` when present, with `From` as the fallback when it is absent. Reject missing, malformed, duplicate, or ambiguous address headers. Derive the subject from the original subject and add `Re:` when needed. [RFC 5322 originator fields](https://www.rfc-editor.org/rfc/rfc5322#section-3.6.2) |
| Context and generation | Reuse the plain-text MIME reader and current-body filter. Quote the external message as data with escaped role markers. Use the installed Qwen CPU model and constrain output to a JSON object with one body field. Reserve space for the complete owner instruction and model output. For large messages, fit a prefix of complete lines and sentences to the serialized UTF-8 prompt budget, display an excerpt notice, and use the included source for the generated body's factual checks. |
| Validation and review | Reject unexpected output fields, mail headers in the body, and terminal escape characters. Check recognized dates and amounts for literal support in the instruction or current message. Check recognized promises and new links or addresses against the owner's instruction. A successful result is a terminal preview for review. |
| Execution | The draft workflow reads one local file and invokes the current native model adapter with temporary inputs. Its public entry point ends at terminal output. |

A template could provide predictable acknowledgements or questions. Local generation supports more varied owner instructions and can misinterpret the requested action or introduce unsupported facts. Structured decoding constrains the response shape, while deterministic header handling and literal checks protect specific boundaries. The [email draft evaluation](MAIL_DRAFT_EVALUATION.md) records the observed behavior and remaining quality limits.

<a id="phase-3-connected-inbox-proposal"></a>

## Phase 3 connected inbox

`mail inbox --limit 5` lists subject, sender, received time, and message ID for the account selected in Google's consent flow. `mail read MESSAGE_ID` opens a selected message with a separate read-only grant and supports local classification and summaries.

| Provider | Initial delegated scope | Body access for a later milestone |
| --- | --- | --- |
| Microsoft Graph | `Mail.ReadBasic` for the signed-in user's message metadata. It is available for supported personal Microsoft and work or school accounts. The account type determines registration and consent options. [Graph list permissions](https://learn.microsoft.com/en-us/graph/api/user-list-messages?view=graph-rest-1.0#permissions) | `Mail.Read` to read message content. Graph can provide MIME for an individually selected message. [Graph delegated mail permissions](https://learn.microsoft.com/en-us/graph/permissions-reference#mailread) · [Graph message retrieval](https://learn.microsoft.com/en-us/graph/api/message-get?view=graph-rest-1.0) |
| Gmail API | `gmail.metadata` for message headers and labels. The inbox list returns IDs, and individual metadata requests supply headers. Google classifies this scope as restricted. [Gmail scope reference](https://developers.google.com/workspace/gmail/api/auth/scopes) · [Gmail list response](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/list) | `gmail.readonly` for message content. The raw format supplies Base64URL-encoded email bytes and is unavailable with metadata scope. [Gmail scope reference](https://developers.google.com/workspace/gmail/api/auth/scopes) · [Gmail message formats](https://developers.google.com/workspace/gmail/api/reference/rest/v1/Format) |

| Boundary | Proposed design |
| --- | --- |
| Authorization | Use the chosen provider's official desktop OAuth library and user consent in the provider browser. A delegated token limits the operations the application can perform on behalf of the selected user. Use PKCE for a desktop authorization-code flow to bind the returned code to the requesting process. Keep credentials and tokens out of terminal output, logs, and version history. [Google desktop OAuth](https://developers.google.com/identity/protocols/oauth2/native-app) · [MSAL Python interactive flow](https://learn.microsoft.com/en-us/entra/msal/python/getting-started/acquiring-tokens) |
| Session and retention | Begin with an explicit run for one account and bounded results. Authentication tokens and returned records stay in memory for the command. Durable authentication would use a Windows-backed credential store and a tested logout or revocation path. |
| Operations | List inbox metadata and read one explicitly selected message per command. Retain provider IDs for display during the run. Handle empty inboxes, missing messages, expired or denied consent, paging, throttling, and bounded timeouts. Use synthetic mocked provider responses before a live smoke test with an approved test account or test message. |

Implementing a single provider first keeps the runtime and OAuth setup small. The metadata command uses the narrower grant. Local `.eml` inputs continue to provide reproducible fixtures for the shared parsing path.

### Gmail implementation

The owner selected Gmail as the first provider. `mail inbox --limit 5` uses the authenticated account's `INBOX` label and collects up to five distinct IDs. The adapter fetches each selected ID with `format=metadata` and partial fields for the `From` and `Subject` headers, message ID, and `internalDate`. The CLI converts epoch milliseconds to UTC and sorts the returned entries by timestamp. Query text is unavailable with `gmail.metadata`, so this listing uses label and page parameters. [Gmail inbox listing](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/list) · [Gmail metadata request](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/get) · [Gmail message fields](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages)

Each command uses the Google Auth Platform desktop client and requests a single scope. Inbox listing requests `https://www.googleapis.com/auth/gmail.metadata`. Message reading requests `https://www.googleapis.com/auth/gmail.readonly`. Personal mode is an option when the owner is the only person who needs to authorize the account that created the project. Its audience setting is permanent for that project, so choose it at registration with the owner. Workspace-managed accounts may depend on organization controls. [Google Auth Platform personal setup](https://support.google.com/cloud/answer/15544987)

The optional `gmail` dependency group pins `google-auth-oauthlib` 1.5.0. The browser consent flow uses PKCE, a dynamic loopback port, and in-memory tokens for the current command. The Gmail transport uses fixed HTTPS GET endpoints, five listing pages at most, time and response size limits, and sanitized errors. A message removed between listing and retrieval is skipped. The current CLI takes an explicit local client JSON or the default `.local/gmail-client.json`. The standard-library CLI runs local workflows independently. [Google Python quickstart](https://developers.google.com/workspace/gmail/api/quickstart/python) · [OAuth library release](https://pypi.org/project/google-auth-oauthlib/1.5.0/)

### Gmail message reading

`mail read MESSAGE_ID` validates the supplied ID before authorization and requests `format=raw` with `fields=id,raw` on `users.messages.get`. It checks the returned ID, decodes the Base64URL payload, and passes the MIME bytes to the same parser used by `mail inspect`. A decoded message can occupy up to 16 MiB. Gmail's raw format can carry attached parts inside the MIME. Using Gmail's parsed JSON payload would require its own traversal and body selection logic. The shared parser selects plain text and skips HTML and attachments. [Gmail get request](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/get) · [Gmail message resource](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages)

The default preview shows headers and decoded body lines. `--classify` and `--summary` reuse the deterministic triage rules and extractive summary with numbered source evidence. The raw data and displayed results are held in memory by the application. [Gmail read evaluation](GMAIL_READ_EVALUATION.md)

### Gmail reply preview

`mail draft --gmail-id MESSAGE_ID --instruction TEXT` validates the owner's instruction and retrieves one message through the read-only adapter. The shared MIME parser prepares the current plain-text body and resolves a single proposed recipient. The same generator used for local `.eml` drafts derives the subject, quotes the message for the local Qwen model, validates the generated body, and prints a preview. Only the subject and current plain text from the message enter the prompt. The llama.cpp adapter uses a temporary prompt file and removes the temporary directory on normal exit from inference. [Gmail draft evaluation](GMAIL_DRAFT_EVALUATION.md)

The automatic acknowledgement launcher uses `mail acknowledge`. The metadata adapter requests `From`, `Subject`, `Reply-To`, `Auto-Submitted`, `List-Id`, and `List-Unsubscribe` for up to five recent entries. It excludes mailing lists, messages marked as automatically submitted, and entries with malformed or ambiguous reply addresses. It also screens the effective reply address for no-reply markers, including labels that accompany the marker, such as `updates-noreply`. The terminal displays one standard acknowledgement for the newest eligible message. [Gmail metadata header selection](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/get) · [Gmail draft evaluation](GMAIL_DRAFT_EVALUATION.md)

### Gmail commitment preview

`mail commitments` starts one read-only session for both selection and retrieval. It lists up to five senders and subjects, then uses the selected index to retrieve that message's raw MIME. A cancelled selection ends after the header listing. It prefers usable plain text and can extract lines from an eligible HTML body through Python's local parser. The parser skips attachments, scripts, styles, and recognized quote and signature containers. The shared email filter preserves the line numbers from the decoded or extracted text for the Spanish extractor. The preview renders the action, owner, deadline, and evidence. Multiple recognized dates on one action line remain together for review. [Gmail task preview evaluation](GMAIL_COMMITMENTS_EVALUATION.md)

The Windows launcher requests `--save` to offer one numbered task after preview. The owner reviews the proposed title and date and explicitly confirms the save. The same SQLite task store records a valid offset-aware deadline in UTC or leaves the date pending. A SHA-256 fingerprint includes the provider ID, candidate line, and a digest of the selected MIME bytes. A unique source table created on the first confirmed save associates the fingerprint with a task. One `BEGIN IMMEDIATE` transaction checks the source and inserts the task and reference, so retries and concurrent confirmations return the existing task, including completed tasks. [Confirmed save evaluation](GMAIL_COMMITMENTS_EVALUATION.md#confirmed-local-saves)

### Preflight

The initial Python environment lacked the Google OAuth libraries. The approved Gmail group is now installed in the project `.venv`. A synthetic loopback socket check returned a permission error in the managed session. The owner reported a successful live inbox run from their regular Windows terminal. Synthetic MIME bytes and their Base64URL round trip both passed the existing email reader, classifier, and summary checks.

A Gmail metadata fixture verified an `INBOX` label filter, repeated metadata header parameters, an accented MIME subject, and conversion of the provider timestamp including milliseconds. The [evaluation](GMAIL_INBOX_EVALUATION.md) records the simulated OAuth and Gmail run and the owner's live confirmation.

## Phase 3 Google Calendar reading

The dashboard connects the selected Google account with the desktop OAuth client already configured for Gmail. The Calendar adapter requests only `calendar.events.owned.readonly` and keeps its access token in process memory. Its fixed GET endpoint lists events in `primary`, expands recurring instances, requests partial fields, and limits pages, response bytes, and returned rows. A narrow owned-event scope and the fixed primary path reduce access compared with reading every subscribed calendar. [Calendar scopes](https://developers.google.com/workspace/calendar/api/auth) · [Event listing](https://developers.google.com/workspace/calendar/api/v3/reference/events/list)

The browser calculates local midnight boundaries and transmits both civil dates and UTC instants. Timed events overlap the selected range when their start precedes its end and their end follows its start. All-day events use the same inequality on civil dates and keep the provider's exclusive end date. The provider query margin covers possible calendar time zones for all-day matching. The adapter applies the exact range before returning the agenda. The browser displays timed events locally and labels all-day events without UTC conversion. [Google Calendar time zone semantics](https://developers.google.com/workspace/calendar/api/concepts/events-calendars) · [Google Calendar evaluation](GOOGLE_CALENDAR_EVALUATION.md)

An explicit typed query in Chat selects the agenda period. The browser navigates to Calendar and uses the same authenticated endpoint as the period controls. Imported text follows the ordinary Chat path. Calendar entries never enter the model prompt through this workflow.

## Phase 3 local appointment draft

A bounded Spanish parser recognizes direct appointment commands in Chat. The browser reuses the reminder formatter and civil-time resolver to validate the selected start. The resolver checks that the requested clock time round-trips and has one UTC interpretation. The form holds a title, date, local start time, and whole-minute duration. It displays the browser's time zone.

The preview calculates the end instant by adding duration to the start timestamp, then formats both instants locally with their UTC offsets. A reviewed draft returns to the editable form before a new preview is calculated. Browser state owns the draft and discards it when the dialog closes. [Appointment draft evaluation](APPOINTMENT_DRAFT_EVALUATION.md)

Download is an explicit browser action on the reviewed draft. The serializer creates a UTF-8 iCalendar file with one `VEVENT`, an event ID, a timestamp, the reviewed start and end in UTC, and an escaped text title. Each reviewed version retains its own identity for repeated downloads. The browser creates and releases a temporary object URL for the download. The destination calendar imports the resulting file at the owner's discretion. [iCalendar specification](https://www.rfc-editor.org/rfc/rfc5545.html) · [Appointment draft and export evaluation](APPOINTMENT_DRAFT_EVALUATION.md)

## Simulated inbound calls

`call simulate` replays a built-in sequence of synthetic events through a state machine. The simulator verifies an allowlisted fictitious contact, emits the AI disclosure, and waits for a separate consent event before collecting dialogue. Sequence numbers discard duplicate or stale deliveries and reject gaps until the missing event is delivered. A normal hangup releases transcript and summary excerpts for review. Denied consent, withdrawal, and disconnection end the simulated call with its dialogue buffer discarded. The existing Spanish commitment rules produce source-linked suggestions. The report and decision audit stay in memory or terminal output. [Simulation evaluation](SIMULATED_CALL_EVALUATION.md)

The optional audio adapter synthesizes spoken disclosure with Supertonic speaker 0. Once the separate consent event is accepted, speaker 1 produces each fictitious caller turn. A bounded PCM converter averages source samples over each 16 kHz output interval, and Whisper transcribes the resulting mono WAV. The state machine receives recognition output under the same transition rules as text mode. On normal completion, the renderer adds the spoken closing and exposes the synthetic audio for optional local WAV export. Denials and interrupted calls release only the disclosure audio, when present. [Audio evaluation](SIMULATED_CALL_AUDIO_EVALUATION.md)

`call simulate-outbound` shows an immutable preview containing the fictitious callee and purpose. The CLI accepts `MARCAR` for the current run. The state machine then permits one simulated dial event and requires an answer before handing off to disclosure and the shared consent and audio path. A no-answer outcome ends the simulation before any audio is synthesized. [Outbound evaluation](SIMULATED_OUTBOUND_CALL_EVALUATION.md)

The Calls tab runs the same state machine and audio renderer through authenticated loopback routes. Inbound accepts an allowlisted scenario. Outbound preview, confirmation, and cancellation use a separate five-minute, single-use review linked to the local session. The adapter holds the dashboard inference slot while synthesizing and transcribing. It encodes the released WAV into the current response. The browser builds an object URL for explicit playback and releases it when a subsequent simulation replaces the result. [Dashboard call simulation evaluation](DASHBOARD_CALLS_EVALUATION.md)

Completed call suggestions can use the shared task confirmation dialog. A server-side review binds the current result and suggestion index to the local session. The confirmed save calls `TaskStore.add_from_source` with a call-specific fingerprint of the normalized action, owner, and deadline. The same transaction reserves the fingerprint and creates the task. The title includes the owner and scripted deadline when present. [Confirmed call task saves](DASHBOARD_CALLS_EVALUATION.md#confirmed-task-saves)

`CallHistory` records the direction, scripted scenario, UTC start, outcome, and consent in the local Tasks database. Authenticated history reads page backward by call ID. A task confirmation records an idempotent call-to-task link inside the source receipt transaction. A deduplicated task can be linked to more than one call, and each link records whether that call first created the task. [History evaluation](DASHBOARD_CALLS_EVALUATION.md#simulated-call-history)

History filters combine direction, consent state, and the presence of a task link in the same SQLite query. The query applies all selected criteria before its page limit, and the dashboard sends the same criteria when it requests the next page. Changing a filter starts at the first matching page and supersedes any history request already in progress. [Filter evaluation](DASHBOARD_CALLS_EVALUATION.md#simulated-call-history-filters)

The dashboard measures audio rendering with a monotonic clock and saves nullable `render_ms` alongside each call. The first new record upgrades an older schema inside the recording transaction. The read-only metrics query shares the history filters and aggregates task links by call before joining them. It returns a CSV snapshot and row count to the browser. A filter change invalidates any pending download. [Metrics evaluation](DASHBOARD_CALLS_EVALUATION.md#simulated-call-metrics)

The Power BI project imports one versioned CSV into a single Calls table. Power Query checks the header, types, and category values. DAX measures respond to date, direction, and consent filters. The setup script binds the local copy to the CSV through `SnapshotPath`. Refresh replaces the data in the model. [Report evaluation](POWER_BI_REPORT.md)

## Supervised Gmail replies

The Gmail panel routes preview, cancellation, and confirmation through separate session-protected endpoints. The server reads reply metadata with the existing inbox grant, resolves one eligible target, and checks that the separately authorized send account matches the inbox account. The server holds an immutable reply and an expiring one-time confirmation. It reserves a SQLite receipt before the provider call, serializes the confirmed reply as plain-text MIME, and submits it with the original thread ID. Responses update the receipt to accepted, rejected, or uncertain. A pending receipt also blocks another send after a crash. [Gmail threaded replies](https://developers.google.com/workspace/gmail/api/guides/threads) · [Supervised Gmail send evaluation](GMAIL_SEND_EVALUATION.md)

## Approved public web reading from Chat

A directly typed or pasted link, optionally prefixed with a short Spanish or English request, routes to the dashboard's session-protected `POST /api/chat/web` endpoint. The reader validates one approved HTTPS destination before network access, connects to a validated public address with TLS for the approved hostname, and reads a bounded HTML response. An independent extractor prioritizes paragraphs in the main article, keeps up to three distinct excerpts, and returns them with the title and source URL. The browser renders the result alongside Chat, outside the conversation passed to the language model. [Web reading evaluation](WEB_READING_EVALUATION.md)

## Local MCP document search from Chat

A directly submitted search request routes to the session-protected `POST /api/chat/documents` endpoint. The dashboard validates the query, starts the bundled MCP server as a short-lived Python process, and uses stdio to initialize it, verify the published tool, and call the approved search. The server opens the configured SQLite index in read-only mode and shares `KnowledgeIndex.search` with the CLI. The dashboard validates the returned structure and renders file paths, line numbers, and excerpts as a separate Chat result. [MCP stdio transport](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports#stdio) · [MCP document search evaluation](MCP_DOCUMENT_SEARCH_EVALUATION.md)

## Local browser dashboard

`scripts/open-dashboard.cmd` starts `src.assistant.dashboard`. The Python standard-library server serves local HTML, CSS, and JavaScript on `127.0.0.1:8765` by default. The client adapts to narrow windows, translates interface labels and messages between Spanish and English, formats dates with the active locale, and stores the language preference for the dashboard origin in browser storage. The header and the local SQLite database drive status and item counts.

The voice console advances through standby, microphone permission, recording, transcription, and a result or error. It announces status changes to assistive technology and animates during recording when the browser permits motion. An `AudioWorklet` collects one channel, an offline audio context resamples it to 16 kHz, and the browser encodes it as 16-bit PCM WAV. Stopping, canceling, or leaving the page releases the microphone. The capture lasts at most 20 seconds and uses the selected interface language at the start.

Live transcription is an opt-in recording mode. After microphone access, the dashboard creates a local run and fixes its language. The browser sends a copy of the accumulated PCM after the first 2.5 seconds of audio and when another 2.5 seconds have accumulated and the preceding partial request has settled. The view replaces its provisional transcript only while the matching recording is active. Each partial uses the existing inference slot and has an eight-second process timeout.

The final request closes the partial stage, signals any active partial worker to stop, and waits for it to release the inference slot before processing the full recording. Cancellation signals the partial or final worker and invalidates the run. The worker terminates the CLI process on cancellation and removes its temporary files. [Live transcription evaluation](VOICE_EVALUATION.md#live-transcription)

The browser posts the finished WAV to the authenticated loopback API. The voice adapter validates the format and length, rejects near-digital silence, and starts `whisper.cpp` on six CPU threads with a 45-second timeout. It reads the result from the same temporary directory that contains the normalized WAV. [Local speech evaluation](VOICE_EVALUATION.md)

The voice review action copies the transcript into the tab's editable chat composer. Sending makes an authenticated request carrying the edited message and at most three completed user–assistant pairs from that tab. The adapter uses the same Qwen model and conversation policy as the terminal. It formats the ChatML prompt with fixed roles and uses `llama-tokenize` to count its tokens. Of 2,048 context tokens, 256 are reserved for generation and up to 1,792 are available for the formatted prompt. The policy drops the oldest whole pairs until the input fits. [Dashboard chat evaluation](DASHBOARD_CHAT_EVALUATION.md)

The browser reads a newline-delimited JSON response from the streaming chat endpoint. The stream starts when the request owns the inference slot, sends text fragments decoded incrementally from the console, and ends with a complete, cancelled, or error event. The final reply reconciles the preview and becomes conversation context. The buffered JSON chat endpoint supports callers that need one complete response. A second authenticated request can signal cancellation for the active stream ID. The runner polls for that signal while reading native stdout and terminates and reaps the active console process before releasing the slot. [Chat streaming evaluation](CHAT_STREAMING_EVALUATION.md)

Voice and chat share one local inference slot per dashboard process. Each chat reply runs the bundled `llama-completion` executable with a 45-second generation timeout. That frees model memory after the request and adds startup and model load time to every reply. The one-shot tools passed the Windows application control policy on the test host, where the policy blocked the HTTP runtime's implementation DLL. A permitted warm server would amortize startup with higher idle memory and a longer-lived process. [Dashboard chat evaluation](DASHBOARD_CHAT_EVALUATION.md)

The Listen button sends the selected reply and an explicit language to the authenticated loopback API. Synthesis uses the same inference slot as transcription and chat. The adapter launches a one-shot Python worker with a 60-second deadline and the pinned Sherpa ONNX package. Supertonic 3 INT8 predicts durations and estimates acoustic features, and its vocoder produces audio samples. The worker encodes mono 16-bit PCM WAV in memory. The browser decodes the complete WAV with Web Audio and releases the playback context when the owner stops, starts recording, leaves Chat, or closes the page. A running synthesis request can still finish on the server after the browser stops waiting for it. [Speech synthesis evaluation](SPEECH_SYNTHESIS_EVALUATION.md)

An explicit Send and listen request adds a speech language to the chat stream. One inference slot owns the turn. Within it, Qwen can generate text while a single Supertonic worker synthesizes phrases in order. The segmenter preserves common abbreviations and decimal points and bounds each synthesis chunk. Phrases that arrive while synthesis is busy accumulate in one pending string. The existing NDJSON response carries ordered WAV events alongside text events, and Web Audio schedules each clip after the preceding one. The session-bound cancellation signal reaches both native processes and the browser disconnects active and queued sources immediately. A synthesis error leaves the text stream usable. [Progressive speech evaluation](STREAMING_VOICE_EVALUATION.md)

The Image tab sends one selected PNG or JPEG and a recognition language to the authenticated loopback API. One 20-second Windows OCR worker reads the image inside the shared inference slot. The worker validates dimensions before requesting decoded BGRA pixels, then calls Windows OCR with `es-MX` or `en-US` and returns the detected lines as text. The selected image bytes remain separate from the chat payload. The browser's review action places the edited text or selected excerpt in an empty chat draft. [Image OCR evaluation](IMAGE_OCR_EVALUATION.md)

The capture action uses the browser's display picker and accepts a window or tab. It requests an ideal capture size of 1,920 × 1,080 to preserve small text. `ImageCapture.grabFrame()` supplies one decoded frame to a canvas. The dashboard scales it proportionally when either side would exceed 4,096 pixels or the area would exceed 12 million pixels. It stops the media tracks before encoding the frame as PNG, with JPEG as a fallback when PNG exceeds the 5 MiB request limit. The browser previews the canvas and holds the encoded image in memory until the owner discards or replaces it or leaves the page. [Screen Capture API](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getDisplayMedia) · [Capture evaluation](IMAGE_OCR_EVALUATION.md#window-and-tab-capture)

Read image and Ask about the image are separate actions on the same source. The experimental question endpoint accepts one image body, a bounded question, a language, and a run ID. It takes the shared inference slot and acknowledges the run before launching the portable Qwen vision process. The visual projector maps the image to tokens that the model receives with the question. A terminal stream event returns one plain-text answer, cancellation, or error. An authenticated request for that run ID stops the active worker before returning the inference slot. For recognized chart-value questions, the workflow asks Windows OCR for visible numerals before attempting generation and checks reported numerals against that evidence. [Dashboard vision evaluation](DASHBOARD_IMAGE_QUESTIONS_EVALUATION.md)

Overview calls `GET /api/diagnostics` to inspect local runtime prerequisites and sends `POST /api/diagnostics` to request the fixed probes. The diagnostics service reuses the four engine adapters and runs available probes sequentially in the dashboard's shared inference slot. Each native process has a 12-second probe deadline. The response carries an engine identifier, an outcome, and a duration when a probe ran. [Engine diagnostic evaluation](ENGINE_DIAGNOSTICS_EVALUATION.md)

A direct Spanish reminder command in the Chat composer uses a bounded browser parser. Calendar phrases resolve in the browser's time zone, and elapsed durations resolve from the current instant. The browser converts an unambiguous local date and time to an offset-qualified timestamp, and the local API validates and normalizes it to UTC. The Chat form routes reviewed reminders through preview, confirm, and cancel endpoints. Imported OCR or voice drafts follow the ordinary Chat path.

The server holds one pending preview per dashboard instance, bound to the dashboard session and valid for five minutes. Editing cancels the previous preview before requesting a new one. Confirmation inserts the pending reminder and its audit receipt in one SQLite transaction. A retry in the same session returns the stored reminder. The existing terminal watcher delivers due reminders and persists the inbox record. [Chat reminder evaluation](CHAT_REMINDER_EVALUATION.md)

The Overview, Tasks, and Gmail panels share the current task and Gmail state in memory. Tab changes only update presentation and focus. The latest-email shortcut displays the first cached header and requests the body through the existing review action when clicked.

The task API uses `TaskStore` for reads, creation, and completion. The Gmail API opens an in-memory read-only session on explicit connection, lists recent headers, and only retrieves a body selected from that listing. MIME decoding, summary ranking, and the rules extractor are shared with the CLI. A review token links the selected candidate to its source message and expires when the message is replaced or the session disconnects. The confirmed save reuses the CLI's fingerprint and transaction. [Dashboard evaluation](DASHBOARD_EVALUATION.md)

## Storage and execution boundaries

Start with SQLite for one local application. Persist conversations, durable memory, tasks, events, and audit records according to their retention rules. Use database transactions when saving an event and its local state change together. Design durable job claims, bounded retries, and stable idempotency keys. For external changes, use provider idempotency when available and reconcile an ambiguous outcome before retrying a side effect.

Move to PostgreSQL and consider `pgvector` when tests or deployment requirements show a need for concurrent writers, shared access, or larger retrieval workloads. Evaluate a dedicated scheduler or queue when jobs need separate workers and deployment. Keep model weights, databases, and other large generated artifacts outside Git history.

## Repository layout

```text
AI-Assistant/
├── AGENTS.md
├── README.md
├── docs/
├── pyproject.toml
├── uv.lock
├── src/
│   └── assistant/
├── research/
│   ├── experiments/
│   └── models/
└── tests/
    ├── unit/
    ├── integration/
    └── research/
```

Production lives under `src/assistant/`. Research has independent entry points under `research/` and uses feature-specific dependency groups. For example, NumPy is part of the `xor` group and is absent from the base project dependencies. Shared utilities can be extracted when both tracks have a demonstrated need and the shared behavior can be tested. Create runtime directories and tooling when their milestones are approved.

The character Transformer experiment reuses the locked NumPy environment. Its model implements causal multi-head attention and explicit gradients, the corpus generator owns grouped synthetic splits, and the experiment runner trains, evaluates, and samples through a separate entry point. The runner uses in-memory weights and prints data provenance and metrics. Its project imports stay within `research/`, and its data comes from the synthetic corpus generator. [Transformer experiment](../research/experiments/TINY_TRANSFORMER.md)
