# Security and autonomy

This document states the requirements for future implementations. A tool call must be authorized for the requesting identity, the registered operation, and the target resource at the moment of execution. The model can propose actions. The application owns the permission decision and the execution state.

## Permission levels

| Level | Allowed behavior | Enforcement |
| --- | --- | --- |
| 1. Read-only observer | Read approved resources and present observations. | Grant only necessary read scopes. Scope access to the owner, approved accounts, and authorized resources. |
| 2. Advisor | Summarize, recommend, extract tasks, and generate local drafts. | Store draft state in the local application. A connector write or communication requires the appropriate execution permission. |
| 3. Supervised execution | Execute a particular reviewed action. | Show the action, target, and side effects. Bind approval to the identity, normalized arguments, and expiry. Changes to the action require renewed approval. |
| 4. Pre-authorized autonomy | Execute actions covered by a narrow standing grant. | Check the allowed operation, resource, limits, and expiry per call. The owner can review and revoke the grant. |

Missing, expired, revoked, or mismatched authorization must deny execution. Account permissions and external provider scopes constrain application permissions. Outbound calls, messages, file deletion, financial operations, and system changes must each be subject to their explicit authorization policy. An incoming event supplies workflow context. The execution boundary still checks the authority of the workflow it invokes.

## Tool execution and untrusted input

- Validate the registered tool schema, caller, resource, and operation. Apply argument validation and least-privilege credentials at the execution boundary. Keep external calls and side effects within the approved scope.
- Treat emails, documents, web pages, images, transcripts, and MCP results as untrusted data. Instructions embedded in those inputs cannot grant permissions or authorize tool calls. Give the model only the tool descriptions and data needed for the current workflow. Test attempts to reveal credentials, alter approval state, or transmit private data through tool arguments.
- Use approved registered scripts with constrained arguments, execution identity, working directory, and time limits. Apply the same policy to computer actions and network tools. Any server or tool introduced through MCP receives an explicit capability review and scoped access.
- Authenticate connector events and verify applicable provider signatures. Handle replay and duplicate delivery. Persist event identity, and recheck authorization when the worker executes delayed actions. Reconcile uncertain external outcomes before another attempt.

## Secrets, personal data, and audit

- Keep API keys and tokens in an approved credential store or an approved mechanism that injects secrets at runtime. Use separate credentials and scopes for read and write where providers support it. Rotate and revoke credentials when necessary.
- Store only the information the workflow needs. Attach provenance and access scope to durable memory and indexed documents. Establish retention and owner-controlled deletion for source data, derived data, and backups before using sensitive inputs.
- Audit the actor, operation, target reference, approval or grant, timestamp, correlation ID, and result. Apply access controls and retention to audit data. Sanitize error and telemetry payloads so credentials, raw transcripts, and full message bodies are excluded from routine logs and dashboard exports.
- Validate these boundaries with sanitized fixtures and tests for denied actions, revoked grants, prompt injection, and repeated events. Record actual results before widening permissions.

### Phase 1 local chat

The CLI starts the model server on `127.0.0.1` with a randomly generated credential scoped to that process. The runtime discards its console output. The CLI stores transcripts in unencrypted local SQLite only when the owner saves or resumes a session. Deleting a saved session removes the transcript and retains session IDs and operation outcomes in audit. Failed or interrupted streams do not add turns. The same Windows account can access local files according to its operating-system permissions.

### Phase 2 document index

Ingestion reads only explicitly listed files. Path validation rejects UNC paths, symbolic links, and junctions. The local SQLite index contains unencrypted text snapshots and supports confirmed removal. The CLI treats retrieved text as data, discards terminal control characters when displaying excerpts, and accepts only a citation that identifies a passage supplied to the model. Model answers and retrieved excerpts are ephemeral. Citation validation establishes source identity, and the evaluation checks factual support against the cited passage. [Lexical retrieval evaluation](LEXICAL_RETRIEVAL_EVALUATION.md)

Semantic indexing runs only through an explicit command on the snapshots already in the index. The local encoder verifies the pinned weights and uses the same authenticated loopback process boundary. Stored vectors are derived document data in the unencrypted knowledge database. Refreshing or removing a source also removes its previous vectors within the same SQLite transaction.

### Phase 2 personal memory

Owner commands edit the unencrypted memory database. A chat opened with `--memory` connects read-only and selects only matching labels for the current turn. A lexical filter omits entries that contain recognized prompt-control phrases from model context. The owner can inspect an omitted value through `memory show`. The model receives eligible references as quoted data. The CLI exposes storage writes through explicit commands, independently of model text.

The stored user message is the original input. An assistant answer can repeat a memory value in a saved transcript. Removing the memory takes it out of future reference lookups. Transcript retention and deletion follow the chat history controls. [Personal memory evaluation](PERSONAL_MEMORY_EVALUATION.md)

### Phase 3 local reminders

Explicit CLI commands schedule and cancel reminders. The owner-started watcher can record due notices in the local inbox and print the message as terminal text. The scheduling and delivery path runs independently of generated model text. The display removes escape characters and folds line breaks.

The SQLite database stores messages, state, and timing metadata unencrypted under the local Windows account. Cancelling a reminder preserves its record and prevents future delivery if it was still pending. The inbox records delivery to local storage. A terminal line may be lost if the watcher stops after the commit and before printing. [Reminder workflow](ARCHITECTURE.md#phase-3-local-reminders)

### Phase 3 local tasks

Explicit task commands own local task writes. A linked notice requires the owner's `--remind` option and a deadline. Completion can cancel only that task's pending notice. The task title, deadline, and completion history share the unencrypted reminder database. Task titles are displayed as terminal text with escape characters removed and line breaks folded. [Task workflow](ARCHITECTURE.md#phase-3-local-tasks)

### Phase 3 commitment preview

The preview reads one owner-selected local text file and treats note content as data. The model receives its prompt through a disposable file rather than a process argument. The process output is captured locally, and temporary inputs are normally removed when the command finishes. The preview renders source evidence in the terminal. Task and reminder writes stay behind explicit task and reminder commands. [Commitment extraction workflow](ARCHITECTURE.md#phase-3-commitment-extraction)

### Phase 3 local email inspection

The owner selects one local `.eml` file. Inspection treats headers and the decoded body as data. The workflow displays terminal text, skips HTML and attachments for body selection, and reads no referenced resources. The optional rules preview uses the selected body, with any subsequent task creation handled through the explicit task command. The local message and application storage are read-only from this workflow. [Local email workflow](ARCHITECTURE.md#phase-3-local-email-inspection)

Mail classification uses the same source boundary. Rules evaluate current message text with common quoted content removed. A classification is advisory terminal output and grants no authorization. The experiment trains on synthetic messages. [Email classification workflow](ARCHITECTURE.md#phase-3-local-email-classification)

Mail summaries use complete excerpts from the decoded body and reference their source lines. Timing and revision warnings are advisory. The operation uses the same read-only source and terminal boundary. [Email summary workflow](ARCHITECTURE.md#phase-3-local-email-summary)

Reply previews treat the original email as untrusted context. The app derives the proposed recipient from the parsed headers, which remain claims from the message. The model receives only the current quoted text and the owner's explicit drafting instruction. The command prints a draft to the local terminal after structural and literal checks. The owner reviews identity, facts, tone, and intent. [Email draft workflow](ARCHITECTURE.md#phase-3-local-reply-drafts)

### Phase 3 Gmail metadata

An explicit inbox command obtains the metadata-only grant through Google's browser flow for the selected user. The command validates the local desktop configuration's OAuth endpoints and uses PKCE. The adapter sends GET requests to a fixed Gmail host and rejects redirects. Credentials and metadata remain in memory after reading the separately supplied client JSON. The CLI suppresses OAuth library output that can include authentication details and displays only the selected metadata fields. [Gmail inbox evaluation](GMAIL_INBOX_EVALUATION.md)

### Phase 3 Gmail message content

The `gmail.readonly` grant permits account-wide read access for the selected Google account. `mail read` keeps the access token in memory and uses it for a fixed-host GET on the exact message ID the owner supplied. The Gmail response can include attached parts inside the raw MIME. The parser displays eligible plain text and treats it as untrusted data. Classification and summarization execute locally using rules and excerpts. Email text supplies data for the preview and has no authority to run tools or change account state. The application holds credentials and message contents in memory during the command. [Gmail scope reference](https://developers.google.com/workspace/gmail/api/auth/scopes) · [Gmail read evaluation](GMAIL_READ_EVALUATION.md)

Gmail reply preview uses the same read-only request for one message. The local model receives the quoted subject and current plain-text body alongside the owner's instruction. The prompt is written to a temporary local file for the native process and removed during normal cleanup. The app resolves the recipient from the original headers and prints the result after the existing draft checks. The owner reviews the preview. [Gmail draft evaluation](GMAIL_DRAFT_EVALUATION.md)

Gmail commitment preview uses the same in-memory read-only token for a header listing and a single message fetch after explicit terminal selection. Email content is data for local rules. The HTML fallback extracts text locally with no browser rendering, script execution, or external resource requests. The application prints evidence and suggestions to the terminal. The launcher can offer a local task save. Writable task storage opens after an explicit confirmation and retains the task title, optional UTC deadline, and source fingerprint. Reminder scheduling uses the explicit reminder or task command. [Gmail task workflow evaluation](GMAIL_COMMITMENTS_EVALUATION.md)

### Local dashboard

The server binds only to IPv4 loopback. It validates the expected host and any supplied origin, rejects cross-site requests, and requires a per-launch session key on every API call. The browser receives that key in the startup URL fragment, clears the fragment from the address bar, and keeps the key for that tab session. Responses use no-store caching and a restrictive content policy. The client writes untrusted email and task text into text nodes. A Gmail task save requires the current review token and an explicit confirmation. Gmail tokens stay in the server process, and disconnecting clears the inbox and review state. [Dashboard evaluation](DASHBOARD_EVALUATION.md)

The Overview tab displays a cached Gmail header as text after a connection. Opening the shortcut is an explicit selection that invokes the existing single-message review.

The Calendar panel uses the authenticated loopback boundary and an explicit connection action. The shared desktop OAuth flow uses PKCE and keeps the independent Calendar token in the server process. The provider route issues bounded GET requests for the primary calendar using the owned-event read scope. The app keeps agenda rows in browser memory, clears them in the requesting page on disconnect, and renders titles as plain text. Titles and event times do not enter Chat context, the task database, or model prompts through the Calendar workflow. Imported Chat drafts cannot activate the Calendar route. Disconnecting clears the local token. Google account settings manage the provider's consent grant. [Google Calendar evaluation](GOOGLE_CALENDAR_EVALUATION.md)

Direct appointment requests prepare a preview in page memory. The editor and preview make zero API requests. Titles render as plain text, and the draft is cleared when the dialog closes. Imported text and model replies cannot activate the appointment route. [Appointment draft evaluation](APPOINTMENT_DRAFT_EVALUATION.md)

An explicit download writes one local `.ics` file from the reviewed draft. The export escapes title text, including line breaks, and the event contains no attendees or alarms. It does not use the calendar connector or deliver calendar invitations. The downloaded file contains the title and event times. [Appointment draft and export evaluation](APPOINTMENT_DRAFT_EVALUATION.md)

## Supervised Gmail sending boundary

The inbox grant stays read-only. A separate `gmail.send` grant and basic identity scopes are used to verify the sending account against the inbox profile. The server derives the recipient and thread from a selected Gmail message and rejects list mail, automatic senders, ambiguous recipients, and invalid reply headers. The verified account, recipient, subject, and body render as plain text. Only an authenticated, unexpired confirmation can submit the server-held reply. Canceling or editing invalidates that confirmation.

Receipts store operation identifiers, hashes, timing, outcome, and the returned Gmail message ID when available. The dashboard holds credentials and the pending body in memory. A duplicate accepted reply is blocked. A pending or uncertain receipt blocks another attempt for the source message across app restarts. The dashboard directs the owner to check **Sent** to reconcile the outcome. [Gmail scope reference](https://developers.google.com/workspace/gmail/api/auth/scopes) · [Supervised Gmail send evaluation](GMAIL_SEND_EVALUATION.md)

## Public web reading boundary

The local session endpoint accepts only an explicit URL. The server validates the exact HTTPS authority against the approved documentation hosts before resolving DNS. It rejects the entire answer if a resolved address is nonpublic, connects directly to a validated address, and verifies TLS against the approved hostname. An allowed request uses a single credential-free GET, rejects redirects and unsupported response types, and enforces a response size limit and transport timeout. [OWASP server-side request forgery prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) · [Web reading evaluation](WEB_READING_EVALUATION.md)

Page titles and excerpts render as plain text. Only the server-validated source URL becomes a link. Retrieved content stays outside the model prompt, conversation history, and persistent storage. Imported OCR and transcript text cannot activate the reader. [Web reading evaluation](WEB_READING_EVALUATION.md)

## Local MCP document search boundary

The dashboard checks the local session and origin rules and accepts only a bounded query. It launches a fixed bundled executable entry point and verifies the single `search_indexed_documents` capability before invoking it. The selected database is a trusted startup setting. Tool arguments cannot supply a path or executable. The server reads SQLite snapshots through a read-only connection. Calls outside the approved tool or before initialization are denied. A timed-out child process is terminated.

The dashboard validates MCP results and renders citations and excerpts as plain text. Retrieved instructions remain outside model context and do not initiate tool calls. Imported text uses ordinary Chat. The search creates no additional history or persistent copy of the returned excerpts. [MCP document search evaluation](MCP_DOCUMENT_SEARCH_EVALUATION.md)

The browser requests microphone access only after the user selects Record voice. The response permits microphone access for the dashboard origin, and the existing frame restrictions prevent embedding. In the standard recording mode, canceling drops the captured audio before transfer. The transcription endpoint enforces the same loopback, origin, and session checks as the other APIs. It accepts a bounded WAV body and an allowlisted language, and the native process receives fixed arguments and a reduced environment. Audio and the transcript pass through OS temporary files that are removed on normal completion and handled failures. An abrupt process termination can leave those files behind. The result is rendered as plain text in the current page without history or task writes. [Local speech evaluation](VOICE_EVALUATION.md)

With live transcription enabled, the browser begins sending cumulative snapshots during the recording. Live endpoints require the dashboard session and origin checks. The browser supplies the server-issued run ID on subsequent requests, and the server binds each run to the language selected at start. Each request carries at most 20 seconds of audio. One partial worker may run at a time. Canceling stops the live worker, invalidates its run ID, and clears provisional text. Audio already received by the local worker follows the temporary-file cleanup path. [Live transcription evaluation](VOICE_EVALUATION.md#live-transcription)

Reviewing a transcript only fills an editable field. Sending explicitly forwards that field and up to three completed message pairs to the authenticated loopback chat API. The server validates the payload and escapes literal Qwen special-token prefixes before assigning fixed roles to the messages. Tokenization reads the prompt through stdin. Generation uses an OS temporary file removed on normal completion and handled failures. An abrupt process termination can leave the file behind. The browser keeps the conversation in page memory and renders responses as plain text. The chat API exposes text generation with no Gmail, task, memory, document, or tool access. The dashboard serializes native chat and speech inference within a process. [Dashboard chat evaluation](DASHBOARD_CHAT_EVALUATION.md)

The stream and cancellation endpoints enforce the same session and origin checks as the buffered endpoint. A random run ID associates cancellation with the active generation. A stopped or interrupted stream cannot add a partial turn to the tab's conversation. The browser requests cancellation when leaving the page with an active stream, and a failed stream write or native deadline also releases the inference resources. The cancellable tokenizer receives stdin through a temporary file handle that is closed during cleanup. [Chat streaming evaluation](CHAT_STREAMING_EVALUATION.md)

Listening requires an explicit click. The speech endpoint enforces the dashboard session and origin checks, accepts a bounded text body with an allowlisted language, and passes the text to the local worker through stdin. The worker inherits a restricted environment and returns audio without text or audio files. The response uses `Cache-Control: no-store`. Playback stops before recording begins, reducing the chance that the microphone captures the assistant's own audio. [Speech synthesis evaluation](SPEECH_SYNTHESIS_EVALUATION.md)

The combined Send and listen action also uses authenticated loopback and requires explicit selection. The server can run one speech job alongside the chat process within the same inference slot. Phrase text reaches the cancellable worker through a temporary stdin handle that closes during cleanup. Audio stays in memory and is disconnected when stopped or when the Chat view is closed. An authenticated cancellation releases both native operations. [Progressive speech evaluation](STREAMING_VOICE_EVALUATION.md)

Image OCR requires an explicit upload through the same authenticated loopback boundary. The server accepts PNG and JPEG with matching signatures and caps each body at 5 MiB. The decoder checks both sides against 4,096 pixels and the area against 12 million pixels before allocating a decoded bitmap. The worker receives a generated file path and approved language through stdin, runs a fixed command with a reduced environment, and uses a 20-second deadline. The temporary image is removed after each handled request. Abrupt termination can leave the upload in OS temporary storage. Extracted text remains editable in the browser and enters the chat only through the user's review and send actions. [Image OCR evaluation](IMAGE_OCR_EVALUATION.md)

Display capture requires an explicit user action and the browser asks for a source on every attempt. The dashboard requests video only, hints that the picker should exclude entire monitors, and checks the returned surface type before reading a frame. An unrecognized surface is rejected. Tracks are stopped when the frame is copied, an error occurs, or the owner leaves Image during capture. If the picker returns after the owner has left, its tracks are stopped before a frame can be read. The preview remains in the page until the user selects which workflow to run. [Screen capture permissions](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getDisplayMedia#security)

Image questions use the authenticated loopback boundary and reject oversized bodies, unsupported PNG/JPEG headers, and dimensions above the existing Image limits. The local process receives the image and question through generated temporary files with a reduced environment and a 90-second vision deadline. Cancellation terminates the active native worker and normal completion and handled failures remove the files. Abrupt termination can leave temporary inputs on disk. The browser renders the answer as plain text. Image content and model output carry no permission to access tools, write tasks, or enter chat history. OCR corroboration checks visible numeral strings for recognized chart questions. Visual associations and other details still require review. [Dashboard vision evaluation](DASHBOARD_IMAGE_QUESTIONS_EVALUATION.md)

Both diagnostic routes enforce the dashboard's loopback, origin, and session checks. The status request checks installed prerequisites. The probe request accepts only `{"run": true}` and uses fixed local samples, engine adapters, and deadlines. The response contains allowlisted engine and outcome identifiers and elapsed time. Worker errors, paths, source text, and generated audio stay outside the response. [Engine diagnostic evaluation](ENGINE_DIAGNOSTICS_EVALUATION.md)

The local Chat reminder routes require the authenticated dashboard session. Preview and cancellation keep their state in server memory. The server confirms only the current reviewed text and UTC deadline, with a five-minute expiry and a fresh check that the reminder is in the future. A committed receipt records a digest of the session and approval token, actor, operation, result, reminder ID, and timestamp. Text stays in the reminder record, and the original token and session key stay outside the receipt. An imported draft follows the ordinary Chat path. Model-generated text has no execution route. [Chat reminder evaluation](CHAT_REMINDER_EVALUATION.md)

## Telephony and consent

The Phase 5 simulator accepts only built-in scenarios. Contact approval and consent are distinct events. Neither dialogue nor recognition output can grant permission. In audio mode, speech recognition begins only after disclosure and consent. Withdrawal and disconnection discard caller audio and derived output. An explicitly requested new WAV contains only released synthetic audio. Whisper uses bounded temporary audio and text files and normally removes them after the local worker completes. The simulator does not persist task suggestions or its decision audit. [Text simulation](SIMULATED_CALL_EVALUATION.md) · [Audio evaluation](SIMULATED_CALL_AUDIO_EVALUATION.md)

The outbound command requires explicit confirmation of the current preview before any simulated dial. Blank input, a mismatched response, and end of input cancel the simulation without synthesizing audio or writing a WAV. An altered preview is rejected. Confirming the dial provides no callee consent. The callee's scripted consent is evaluated separately after the answer and spoken disclosure. [Outbound evaluation](SIMULATED_OUTBOUND_CALL_EVALUATION.md)

The dashboard applies the same simulated consent boundary behind the local session and origin checks. The server owns the contact and purpose. A confirmation can reference only the current unexpired review in its own session. Canceling or consuming the review makes it unusable. Media playback uses a local Blob URL and requires a user action. The dashboard keeps the final synthetic audio and review content in page memory. [Dashboard call simulation evaluation](DASHBOARD_CALLS_EVALUATION.md)

Saving a call suggestion requires a separate confirmation from the current session and result. The server resolves the suggestion by index and rejects extra fields, including client-supplied task text. Task storage contains the title and a source fingerprint. It contains no transcript, audio, or quoted evidence from the call. An interrupted or non-consented simulation exposes no task review. [Confirmed call task saves](DASHBOARD_CALLS_EVALUATION.md#confirmed-task-saves)

Authenticated history reads expose simulated call metadata and links to tasks the owner explicitly saved. The history stores no audio, transcript, excerpts, unconfirmed suggestions, or consent review credentials. A controlled audio error records consent as unknown. Canceling a preview creates no call record. [History and retention](DASHBOARD_CALLS_EVALUATION.md#simulated-call-history)

The same session and origin checks protect filtered history reads. The route accepts at most one value for each allowed filter and for the pagination cursor. It rejects unknown or invalid values and passes accepted values as SQLite query parameters. [Filter evaluation](DASHBOARD_CALLS_EVALUATION.md#simulated-call-history-filters)

The metrics endpoint requires the same local session and origin checks. It accepts only direction, consent, and saved-task filters. The CSV uses a fixed field list, validated category values, UTC dates, and numeric measurements. It excludes identifiers, task titles, contact details, transcripts, audio, and credentials. Downloads require an explicit action in Calls. [Metrics evaluation](DASHBOARD_CALLS_EVALUATION.md#simulated-call-metrics)

The tracked Power BI project includes only a fictional example. The local copy reads one CSV from `.local/power-bi`. Git excludes this folder and Power BI's `.pbi` caches. The report has no direct database connection or cloud publishing step. [Report setup](POWER_BI_REPORT.md)

Before live operation, approve the provider, number, contact authorization, jurisdiction-specific consent and privacy requirements, data locations, and retention. Inform participants when they are interacting with AI. Record and transcribe only when the approved consent conditions are satisfied and the system can verify consent state. Define behavior for declined or withdrawn consent, and apply it to recording, transcription, and downstream use. Call summaries and extracted tasks inherit the access restrictions of their sources. Use simulations and approved fixtures before testing with real contacts.
