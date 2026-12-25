# Roadmap

Production and research share this roadmap. Each milestone is independently testable and requires approval before implementation. The phase numbers express dependencies and sequence. Schedule estimates can be added after the first implementation and measurements.

| Phase | Production deliverable | Research deliverable | Evidence to advance |
| --- | --- | --- | --- |
| 0. Project foundations | Initial documentation and a read-only assessment | Define the first neural network experiment | The project context, proposed decisions, scope, and hardware observations are recorded. |
| 1. First working workflows | Local text CLI, model adapter, persistent history, and basic audit records | Explicit forward and backward passes for a NumPy network on XOR | Automated numerical checks pass. The CLI carries context across a restart. The report records measured results, including text quality, first-token latency, throughput, and peak memory. |
| 2. Memory and retrieval | Inspectable durable memory and document answers with source references | Dataset creation, EDA, feature engineering, and classical intent-classification baselines | Compare lexical and semantic retrieval on the same questions. Report per-class classification performance, errors, and data split criteria. |
| 3. Proactivity and tools | Persistent reminders, email and calendar reading and drafting, commitment extraction, and scoped web and MCP tools | Tokenization, embeddings, and causal attention exercises | A due reminder arrives without a new user message. Tests cover restart, duplicate events, and permission denials. Compare extracted tasks against labeled examples. |
| 4. Voice and multimodality | Streaming voice, interruption, API, user interface, approved computer interactions, and initial vision | Train a small autoregressive Transformer from scratch and track optimization experiments | Report transcription error, measured stage latency, interruption behavior, Transformer evaluation loss or perplexity, and resource use. |
| 5. Telephony and operations | A dedicated number, authorized calls and follow-up, predictive analytics, a Power BI dashboard, and a 24/7 deployment assessment | Reproduce model benchmarks and evaluate how hyperparameters affect resource use and quality | Test disclosure and consent transitions before live calls. Demonstrate recovery from outage or interruption and verify that monitoring uses approved data. |

## Completion order

The owner directed the project to finish Phase 4, return to the remaining Phase 3 work, and then begin Phase 5. This is the order for the remaining work. Existing milestones retain their individual acceptance evidence. [Decision log](DECISIONS.md)

1. **Phase 4.** The supervised Chat reminder and live microphone transcription have passed their [reminder](CHAT_REMINDER_EVALUATION.md) and [live transcription](VOICE_EVALUATION.md#live-transcription) checks. The CPU scene-understanding evaluations are complete for [fixed choices](QWEN_VISION_EVALUATION.md) and [open questions](QWEN_OPEN_VISION_EVALUATION.md). [Dashboard image questions](DASHBOARD_IMAGE_QUESTIONS_EVALUATION.md) are available as an experimental local workflow. The [real Windows window check](IMAGE_OCR_EVALUATION.md#real-windows-notepad-window) matched the synthetic Notepad reference at 120% zoom and recorded numeric recognition errors at other zoom levels.
2. **Phase 3.** [Local and simulated acceptance](PHASE_3_LOCAL_ACCEPTANCE.md) is documented through the local appointment `.ics` export. The report records reminder delivery and recovery, commitment evaluation, Gmail send safeguards, Calendar read simulation, scoped web access, and the local MCP tool. Live Gmail send verification awaits separate owner approval. The [populated live Calendar read](GOOGLE_CALENDAR_EVALUATION.md#populated-live-read) verified the title and times of an approved event in both views. Calendar writes from Kira remain a separate milestone.
3. **Phase 5.** The owner approved the [local inbound-call simulation](SIMULATED_CALL_EVALUATION.md), its [synthetic audio increment](SIMULATED_CALL_AUDIO_EVALUATION.md), and [supervised simulated outbound calls](SIMULATED_OUTBOUND_CALL_EVALUATION.md). Provider calls, predictive analytics, Power BI monitoring, and the 24/7 deployment assessment remain separate milestones.

## Phase 5 simulated inbound calls

**Implemented and evaluated with synthetic events.** The simulator verifies contact authorization, AI disclosure, consent, and call closure. Completed consented calls yield extractive summaries and suggested tasks. Declines, withdrawals, interrupted calls, and unapproved callers yield decision-only reports. [Simulation evaluation](SIMULATED_CALL_EVALUATION.md)

**Audio mode implemented and evaluated locally.** Kira speaks the disclosure and closing using Supertonic. Whisper transcribes permitted synthetic caller turns. A consent withdrawal discards caller audio and derived text. The owner can save the released synthetic audio as a local WAV. [Audio evaluation](SIMULATED_CALL_AUDIO_EVALUATION.md)

## Phase 5 supervised simulated outbound calls

**Implemented and evaluated locally.** The terminal shows the fictitious callee and purpose. One explicit confirmation permits one simulated dial. Answer, no answer, and decline scenarios verify that the shared media and consent boundary begins only after a simulated answer. [Outbound evaluation](SIMULATED_OUTBOUND_CALL_EVALUATION.md)

## Phase 5 dashboard call simulation

**Implemented with owner approval.** The bilingual Calls tab runs the existing local inbound and outbound scenarios. Outbound dialing requires a server-held preview and a separate confirmation. The panel plays released audio and shows the consented transcript, summary, and task suggestions. [Dashboard call simulation evaluation](DASHBOARD_CALLS_EVALUATION.md)

**Confirmed task saves implemented with owner approval.** The owner can review a suggestion from a completed consented simulation and save it to Tasks. A durable fingerprint suppresses repeated and concurrent saves of the same normalized action, owner, and deadline. [Confirmed call task saves](DASHBOARD_CALLS_EVALUATION.md#confirmed-task-saves)

**Local history implemented with owner approval.** Calls displays outcomes, consent status, and confirmed task links for new dashboard simulations. The history stores metadata and links locally. [History evaluation](DASHBOARD_CALLS_EVALUATION.md#simulated-call-history)

**History filters implemented with owner approval.** Direction, consent, and saved task links can be combined across the full local simulated history. [Filter evaluation](DASHBOARD_CALLS_EVALUATION.md#simulated-call-history-filters)

**Simulated call metrics implemented with owner approval.** The bilingual dashboard exports a filtered CSV snapshot and records local audio processing time for new simulations that produce audio. This supplies a dataset for a later Power BI report. [Metrics evaluation](DASHBOARD_CALLS_EVALUATION.md#simulated-call-metrics)

**Call performance analysis.** The [analysis](CALL_PERFORMANCE_ANALYSIS.md) compares two measured local runs and provides a reproducible six-row example for the report's count and rate definitions.

**Power BI report implemented with owner approval.** Power BI Desktop refreshed the embedded example and a separate synthetic CSV. The report filters by date, direction, and consent and displays completion, saved tasks, and processing time. The owner's first operational snapshot remains pending. [Report evaluation](POWER_BI_REPORT.md)

## First research milestone

**Complete.** The three default CPU runs each fit all four XOR inputs with the nonlinear network. Five automated tests passed, including checks of every parameter gradient in both models. The [experiment report](../research/experiments/XOR.md) records the configuration, measured losses and times, and limits of the comparison.

The question is whether a small nonlinear network can learn XOR and whether its hand-derived gradients agree with numerical checks. Each input is one of four two-dimensional binary vectors. A logistic model gives a linear decision boundary. A `2 → 4 → 1` multilayer perceptron has 17 parameters and can learn a nonlinear boundary.

Start with matrix shapes, affine transformations, and a `tanh` hidden layer. The output logit determines the sigmoid probability. Use binary cross-entropy evaluated from logits, derive gradients using the chain rule, and update the parameters with gradient descent. Implement forward propagation and backpropagation explicitly with NumPy. A later experiment can compare those gradients with PyTorch automatic differentiation.

- **Verified environment.** CPython 3.12.16 x64, NumPy 2.5.5, the standard-library `unittest` runner, and a CPU. The interpreter is managed by `uv`. The dataset is generated locally and consists of the four XOR examples.
- **Automated checks.** Verify tensor shapes, label and loss behavior, and agreement between analytic and central finite-difference gradients using a fixed numerical tolerance. Use a fixed configuration for a regression check that the network learns the truth table.
- **Experiment records.** Report training loss, correct predictions out of four, and elapsed time for the model and baseline under documented settings and fixed seeds. Four correct predictions is the proposed functional target. Training and evaluating on the truth table measures whether the network fits those inputs. Optional held-out perturbed samples would answer a separate generalization question.

## First production milestone

**Complete.** The [local text assistant](ARCHITECTURE.md#phase-1-local-text) runs on CPU with optional SQLite transcripts. The [evaluation report](TEXT_ASSISTANT_EVALUATION.md) records a real conversation resumed after restart, session isolation, response timings, and the baseline model's limits on strict formatting.

- **Functional acceptance.** Through the CLI, state a fact in a saved session, ask about it, close the application, and resume that session to ask again. An independent session must remain isolated. Cover context trimming, ephemeral behavior, inspection and deletion of saved sessions, and a local engine failure with automated tests. A response interrupted by an engine failure must leave the saved history consistent.
- **Model evaluation.** Use versioned Spanish prompts with expected behavior for instruction following, summarization grounded in given text, context recall, and insufficient information. Run the workflow through the real engine and record pass counts and failure examples. Report cold startup, time to first visible text, generated tokens per second, and peak RAM for the model process. Record sample counts, model version, settings, and test conditions. Use the measured baseline to decide whether to evaluate GPU offload or an alternative model.

## First Phase 2 production milestone

**Lexical baseline complete.** The [document workflow](ARCHITECTURE.md#phase-2-lexical-retrieval) supports explicitly indexed local files, ranked passages, and cited answers. The [evaluation](LEXICAL_RETRIEVAL_EVALUATION.md) records retrieval, citation support, and behavior when evidence is absent. Durable personal memory and semantic retrieval have their own designs and approval gates. The research track will use a separate Spanish intent-classification dataset and evaluation.

- **Functional acceptance.** Use the normal CLI entry point to index synthetic files, ask answerable questions, and verify citations against the exact source lines. Cover accent folding, punctuation in queries, edit and removal of indexed sources, context limits, unsupported citation IDs, and text that attempts to redirect the model. For questions with insufficient evidence, evaluate abstention both with an empty search result and with an unrelated match.
- **Evaluation.** Label relevant passages for a versioned set of Spanish questions, including paraphrases and unanswerable questions. Report Hit@3 for answerable queries, the share of cited answers supported by their passages, and the abstention rate on unanswerable queries. Record retrieval latency separately from generation. These results will form the lexical baseline for the later semantic comparison.

## Phase 2 semantic retrieval milestone

**Implemented.** The [semantic retrieval mode](ARCHITECTURE.md#phase-2-semantic-retrieval) adds `index embed` and optional semantic `search` and `ask` commands. The [comparison report](SEMANTIC_RETRIEVAL_EVALUATION.md) records the synthetic evaluation and the limits observed with the current answer model.

- **Functional acceptance.** Run the actual CPU encoder, verify the vector dimensions and a paraphrase lookup, and exercise cited answers through the CLI. Test missing vectors, a partially indexed corpus, model-version mismatches, and invalidation after source update or removal.
- **Evaluation.** Report retrieval quality for the same labeled passages under both modes. Include paraphrase cases and exact names or identifiers, unsupported questions, and separate timings for encoding, ranking, and answer generation.

## Phase 2 personal memory milestone

**Implemented.** The [personal memory workflow](ARCHITECTURE.md#phase-2-personal-memory) adds explicitly managed local memories and per-chat opt-in retrieval. The [evaluation](PERSONAL_MEMORY_EVALUATION.md) records the lifecycle checks and CPU model results.

- **Functional acceptance.** Save a synthetic preference, close and reopen the application, and confirm that a fresh opted-in chat can use it. Test listing, inspection, update without duplicates, confirmed deletion, independent chats, and token-budget handling through the normal CLI.
- **Evaluation.** Test relevant and irrelevant labels in Spanish, updated and deleted values, a current user request that conflicts with an old preference, and a stored value with instruction-like text. Measure retrieval correctness and latency separately from the model's selection, use, and precedence behavior. Include failure examples in the results.

## Phase 2 intent-classification experiment

**Implemented and evaluated.** The research runner infers a single intent from short Spanish requests and measures performance on new scenario families. The [experiment report](../research/experiments/INTENT_CLASSIFICATION.md) records the data, exploratory analysis, classical baselines, and measured limitations for R03.

| Label | Labeling rule | Synthetic example |
| --- | --- | --- |
| `general_chat` | A conversational request that does not depend on a supplied document or ask to store a fact or schedule a reminder. | `Explica qué diferencia hay entre RAM y VRAM.` |
| `document_question` | A question whose answer is expected in the document or collection the user refers to. | `¿Qué fecha menciona el acta del taller?` |
| `save_memory` | An explicit request to remember a personal fact or preference. | `Acuérdate de que prefiero las fechas en formato ISO.` |
| `create_reminder` | An explicit request to be reminded about something. | `Avísame el jueves que revise los gastos.` |

### Dataset and exploratory analysis

The UTF-8 CSV contains 160 known-intent examples in eight scenario families per intent and five phrasings per family. Whole families were assigned to 100 training, 20 validation, and 40 test examples before fitting. Another 24 ambiguous, out-of-scope, or multi-intent requests belong to disjoint validation and test families. The loader and test suite check counts, normalized duplicates, and family overlap. The runner reports phrase-length distributions. Only training examples determine the vocabulary and inverse document frequencies. [Grouped splits in scikit-learn](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.StratifiedGroupKFold.html)

### Features, models, and evaluation

Compare a most-frequent-class baseline with regularized multinomial logistic regression on sparse word unigrams and bigrams. TF-IDF scales term frequency by inverse document frequency so words that appear in many examples contribute less. The logistic model computes one score per intent and converts the scores to relative probabilities using softmax. A scikit-learn pipeline fits the vectorizer on training text and applies the same transformation to later splits. [TF-IDF vectorizer](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html)

Use the validation split to select a top-score threshold for abstention. Fix it before evaluating the known and out-of-scope test examples. Report macro F1, the confusion matrix, precision and recall by class, coverage among known requests, and false acceptance of unknown requests. Report classification and rejection errors with concrete examples. Treat confidence scores as a decision heuristic in this experiment.

Multinomial Naive Bayes with word counts is another sparse CPU baseline. It is simpler to inspect and assumes terms are conditionally independent given the intent. Character n-grams offer a comparison for abbreviations or spelling variations. This first experiment uses word TF-IDF and logistic regression.

### Environment and acceptance

The `intent` research group uses the project-local CPython 3.12 x64 environment and the locked Windows wheels for scikit-learn 1.9.1 and SciPy 1.18.1 with NumPy 2.5.5. [scikit-learn distributions](https://pypi.org/project/scikit-learn/1.9.1/#files) · [SciPy distributions](https://pypi.org/project/scipy/1.18.1/#files)

- **Functional acceptance.** Recreate the dataset split, train on CPU, and reproduce the reported metrics from the locked environment. Test that no family or normalized duplicate crosses splits and that the vocabulary and abstention threshold use the designated split only.
- **Learning evidence.** Document the data provenance, split assignments, baseline, feature choices, fitted model settings, and representative errors. Keep the evaluation independent of assistant command execution.

## First Phase 3 production milestone

**Implemented and evaluated.** The [local reminder workflow](ARCHITECTURE.md#phase-3-local-reminders) provides one-time scheduling, cancellation, a foreground watcher, and a persistent inbox. A due reminder appears in PowerShell without a new conversation turn. [Reminder evaluation](LOCAL_REMINDER_EVALUATION.md)

- **Functional acceptance.** The CLI evaluation restarted the watcher before a deadline, recovered an overdue reminder, and ran two watchers against the same database. Each of the three eligible reminders produced one terminal notice and one inbox row. A cancelled reminder produced neither.
- **Automated checks.** Fixed-clock tests cover deadline boundaries, invalid inputs, equivalent UTC offsets, cancellation, concurrent SQLite connections, and rollback and retry after an injected inbox write failure. The larger Phase 3 scope still includes task management, commitment extraction, and permission-controlled integrations.

## Phase 3 local task milestone

**Implemented and evaluated.** The [task workflow](ARCHITECTURE.md#phase-3-local-tasks) extends P04 with manual tasks, optional deadlines, completion, and one-time notices through the existing watcher. [Local task evaluation](LOCAL_TASK_EVALUATION.md)

- **Functional acceptance.** Independent CLI processes listed open, overdue, and completed tasks. Completing a task before its deadline suppressed its notice. A delivered notice stayed in the inbox after completion, and an independent reminder still arrived.
- **Automated checks.** Tests cover repeated completion, completion racing with delivery, cancelling only the linked reminder, rollback of paired writes, and compatibility with the reminder-only schema.

## Phase 3 commitment extraction milestone

**Implemented and evaluated.** The [local preview](ARCHITECTURE.md#phase-3-commitment-extraction) uses an explicitly selected note to show Spanish action items with line evidence. It exercises P07 before email, calendar, or call inputs are connected. [Commitment extraction evaluation](COMMITMENT_EXTRACTION_EVALUATION.md)

- **Functional acceptance.** The CLI preview showed source lines and a relative date. The synthetic task and reminder database was byte-identical across extraction. The evaluator then saved a reviewed item through `task add`.
- **Evaluation.** The report compares rules and the CPU model on held-out Spanish notes with positives and negatives. It records item precision and recall, owner and deadline accuracy, rejected candidates, latency, and representative misses.

## Phase 3 local email inspection milestone

**Implemented and evaluated.** The [local email reader](ARCHITECTURE.md#phase-3-local-email-inspection) begins P05 with explicit read-only inspection and a rules-based commitment preview for local `.eml` files. [Local email inspection evaluation](LOCAL_EMAIL_EVALUATION.md)

- **Functional acceptance.** The CLI displayed decoded headers and a candidate from the correct line of the plain-text body. HTML-only mail displayed its headers and body status. Checksums confirmed preservation of selected email files and synthetic task data.
- **Evaluation.** Synthetic fixtures covered single-part and multipart messages, international headers, Base64 and quoted-printable transfer encodings, attached messages, malformed or oversized inputs, and terminal control characters.

## Phase 3 local email classification milestone

**Implemented and evaluated.** The [local classifier](ARCHITECTURE.md#phase-3-local-email-classification) categorizes a selected email and shows the evidence behind a rule. In the 30-message held-out set, the rules identified six action messages and queued six action messages for review. The model experiment identified eleven and queued one for review, with more false action alerts among ambiguous messages. [Email classification evaluation](MAIL_CLASSIFICATION_EVALUATION.md)

## Phase 3 local email summary milestone

**Implemented and evaluated.** The [summary workflow](ARCHITECTURE.md#phase-3-local-email-summary) continues P05 with short read-only summaries of explicitly selected `.eml` files. Each item includes a source line or line range. [Email summary evaluation](MAIL_SUMMARY_EVALUATION.md)

- **Functional acceptance.** A real CLI run retained a wrapped correction, cited the correct lines, and flagged competing timing. An HTML-only run displayed its unavailable-body status. Input and task database bytes stayed unchanged.
- **Evaluation.** Ranked excerpts retained 20 of 22 key details and all three explicit corrections across 12 synthetic notes. The positional baseline retained 17 details and missed the three corrections. The report includes compression and the cases that ranking missed.

## Phase 3 local reply draft milestone

**Implemented and evaluated.** The [reply workflow](ARCHITECTURE.md#phase-3-local-reply-drafts) previews a Spanish reply to a local `.eml` based on the owner's instruction. The CLI shows the proposed recipient and reply subject separately from the model's body. [Email draft evaluation](MAIL_DRAFT_EVALUATION.md)

## Phase 3 connected inbox milestone

**Implemented. The owner confirmed the first live run.** The [connected inbox workflow](ARCHITECTURE.md#gmail-implementation) uses Gmail's delegated `gmail.metadata` scope. [Gmail inbox evaluation](GMAIL_INBOX_EVALUATION.md)

- **Functional acceptance.** An offline CLI run listed five synthetic entries after two listing pages. It displayed decoded headers and preserved the task database and client configuration. The owner subsequently reported that the command worked with their account from PowerShell.
- **Evaluation.** Tests cover permission handling, result and page caps, request timeouts, denied consent, and throttling. The offline transport checks enforce metadata fields and GET requests and check that output excludes credentials and body content.

## Phase 3 selected Gmail message milestone

**Implemented. The owner confirmed the first live read.** Give `mail read` a single message ID and authorize its `gmail.readonly` scope. Use `--classify` and `--summary` to preview the existing local analyses. [Gmail read workflow](ARCHITECTURE.md#gmail-message-reading)

- **Functional acceptance.** The simulated OAuth and API run requested only the read scope and retrieved exactly one message. The CLI decoded the MIME body, displayed source evidence, and kept files in the test directory intact.
- **Evaluation.** Tests cover independent OAuth scopes, one GET per selected ID, raw response validation, body selection, and output modes. [Gmail read evaluation](GMAIL_READ_EVALUATION.md)

## Phase 3 Gmail reply preview milestone

**Implemented and evaluated with synthetic Gmail responses.** `mail draft --gmail-id` uses the existing read grant to open one message and the local model to produce a reply preview. The evaluation used the installed model and verified the recipient, subject, and the requested acknowledgement and deadline question. Live draft preview awaits an owner-selected message. [Gmail draft evaluation](GMAIL_DRAFT_EVALUATION.md)

## Phase 3 supervised Gmail reply milestone

**Implemented with owner approval and verified with simulated Gmail.** A manually written dashboard reply requires a separate send grant, a verified matching account, and confirmation of the exact displayed reply. Durable receipts prevent duplicates and block another Kira reply to the source message when the send outcome is uncertain. A real send awaits separate owner authorization. [Supervised Gmail send evaluation](GMAIL_SEND_EVALUATION.md)

## Phase 3 Gmail commitment preview milestone

**Implemented and evaluated with synthetic data.** The Windows launcher lists up to five recent messages and loads the one the owner selects by number. It shows suggested tasks with the stated owner, deadline, and evidence.

The rules found 8 of 10 labeled tasks with one extra suggestion across 13 synthetic messages. The owner's live test confirmed selection and exposed an HTML-only message. The preview now handles HTML via local text extraction, verified with synthetic Gmail responses. [Gmail task preview evaluation](GMAIL_COMMITMENTS_EVALUATION.md)

## Phase 3 confirmed Gmail task milestone

**Implemented and evaluated with synthetic data.** The launcher offers one numbered task to review and confirm. The local store preserves an unambiguous time with an offset and leaves ambiguous or missing deadlines pending. The existing Gmail read permission suffices for the workflow.

Repeated and concurrent confirmations produced a single task. The storage tests covered completed tasks and rollback after a rejected fingerprint write. The launcher verified cancellation and successful confirmation against a temporary database. Live save verification awaits an owner-selected task. [Confirmed save evaluation](GMAIL_COMMITMENTS_EVALUATION.md#confirmed-local-saves)

## Phase 3 read-only Google Calendar milestone

**Implemented with owner approval and verified with synthetic and live reads.** The bilingual dashboard lists today and the current week from the primary Google calendar. Explicit typed Chat commands open the agenda. The [evaluation](GOOGLE_CALENDAR_EVALUATION.md) covers the separate read scope, inclusive and exclusive bounds, civil dates, time-zone changes, and error states. The first live run verified empty ranges. A second live run matched an approved event's title and time interval in both ranges.

## Phase 3 local appointment draft milestone

**Implemented with owner approval.** Direct Spanish Chat commands open an editable appointment preview in the bilingual dashboard. The preview resolves local date and time, asks for missing or ambiguous fields, and computes the end from elapsed duration. The owner can download the reviewed appointment as one `.ics` event while Google Calendar is disconnected. [Appointment draft and export evaluation](APPOINTMENT_DRAFT_EVALUATION.md)

## Phase 3 approved public web reading milestone

**Implemented with owner approval.** Chat fetches one explicitly submitted HTTPS documentation page from Python Docs or MDN and presents short excerpts with the original URL. The [evaluation](WEB_READING_EVALUATION.md) covers connection limits, destination restrictions, untrusted text isolation, and two live sources.

## Phase 3 local MCP document search milestone

**Implemented with owner approval.** A direct Spanish or English Chat request invokes one bundled, read-only MCP search tool. It returns up to three excerpts from existing local snapshots with source paths and line numbers. The [evaluation](MCP_DOCUMENT_SEARCH_EVALUATION.md) covers the real local process, capability checks, timeouts, and handling of untrusted excerpts.

## Local control panel milestone

**Implemented and verified with a temporary database and simulated Gmail.** A Windows launcher opens the local dashboard. The first release shows task counts and supports creating, filtering, and completing tasks. Gmail supports selecting a message, reviewing its summary and suggestions, and confirming a local save. An Español / English button changes the interface language and the browser remembers the preference.

The dashboard serves on loopback and shares the Python task store, mail parser, Gmail connector, and confirmed Gmail storage with the CLI. Gmail keeps the existing read scope, and credentials remain local. Chat, drafts, reminders, document search, and memory can join the same panel through separate milestones. Power BI remains part of the monitoring work.

The Windows launcher, local API, and Chrome workflows were checked. The browser checks exercised both languages, reload, mobile-width layout, task creation and completion, plain-text handling of untrusted email content, and cancellation and duplicate saves. Live browser consent to Gmail remains pending. [Dashboard evaluation](DASHBOARD_EVALUATION.md)

The owner selected the voice console design for the start screen. The updated dashboard puts the existing task and Gmail workflows in tabs beside an interactive voice demonstration. This increment surfaces daily work and exercises the UI state transitions, keyboard navigation, and browser evaluation that a voice adapter will need. Phase 4 still covers microphone capture, transcription, synthesis, interruption, and the independent Transformer experiment. [Voice console evaluation](DASHBOARD_EVALUATION.md#voice-console-release)

## Phase 4 local transcription milestone

**Implemented with owner approval.** The browser records after an explicit action, converts up to 20 seconds to mono PCM, and displays the transcript in Spanish or English based on the interface language selected at the start. Audio is temporary. Whisper represents audio in a time-frequency form before predicting text tokens.

Portable `whisper.cpp` and the multilingual `base` model run on the laptop CPU. The setup script verifies both SHA-256 checksums. `faster-whisper` remains a candidate for tighter Python integration through CTranslate2. [whisper.cpp](https://github.com/ggml-org/whisper.cpp) · [faster-whisper](https://github.com/SYSTRAN/faster-whisper)

The [local speech evaluation](VOICE_EVALUATION.md) reports word error rate, latency, and browser workflows.

## Phase 4 live transcription milestone

**Implemented with owner approval.** The voice console can display provisional text during a recording. The owner selects live mode before starting and can stop for a full transcript or cancel the live run. The [live transcription evaluation](VOICE_EVALUATION.md#live-transcription) reports first visible text, changes to provisional words, final word error, and native worker cancellation.

## Phase 4 dashboard conversation milestone

**Implemented with owner approval.** The voice console transfers the recognized text to an editable draft only when selected. Sending it uses the existing Qwen text model and conversation policy. The browser retains the current conversation in the tab and sends recent turns for follow-up questions. The [dashboard chat evaluation](DASHBOARD_CHAT_EVALUATION.md) records transcription and reply latency and checks inference contention.

## Phase 4 local speech synthesis milestone

**Implemented with owner approval.** The dashboard can read a chat reply on demand in Spanish or English with Supertonic 3 INT8. Playback is interruptible and stops before a new microphone recording. The [speech synthesis evaluation](SPEECH_SYNTHESIS_EVALUATION.md) measures CPU and browser latency and documents the model and engine licenses.

## Phase 4 streaming chat replies milestone

**Implemented with owner approval.** The dashboard displays reply fragments as the local model generates them. The owner can stop generation, keep the draft, and send another message once the model is available. The [chat streaming evaluation](CHAT_STREAMING_EVALUATION.md) compares the first visible fragment and full response with the buffered workflow and measures the stop acknowledgement.

## Phase 4 progressive spoken replies milestone

**Implemented with owner approval.** The dashboard synthesizes phrases as the text reply is generated when the owner chooses Send and listen. Stop interrupts playback and cancels any work still running. The [progressive speech evaluation](STREAMING_VOICE_EVALUATION.md) compares the first-audio latency, scheduled gaps, and interruption with the complete-reply workflow.

## Phase 4 character Transformer research milestone

**Implemented with owner approval.** A separate NumPy experiment trains a one-block character Transformer with causal attention and manually derived gradients. Tests verify numerical gradients and masking. The [Transformer report](../research/experiments/TINY_TRANSFORMER.md) compares three seeds with a bigram on held-out synthetic Spanish prompts and records training time, peak working set, and a generated example. Broader language evaluation and larger-context experiments remain research opportunities.

## Phase 4 local image OCR milestone

**Implemented with owner approval.** The dashboard extracts printed text from a selected PNG or JPEG using Windows OCR in Spanish (Mexico) or English (US). The owner can correct the result or select an excerpt before opening an empty Chat draft. The [image OCR evaluation](IMAGE_OCR_EVALUATION.md) reports latency, character error on clean and degraded images, and failure behavior. Scene understanding and approved computer interactions remain separate milestones.

## Phase 4 window and tab capture milestone

**Implemented with owner approval.** The Image tab lets the owner choose a window or tab through the browser, preview one frame after sharing ends, and explicitly submit it to local OCR. The [capture evaluation](IMAGE_OCR_EVALUATION.md#window-and-tab-capture) covers the approved-source check, cancellation, release of the media stream, and the path to a reviewed Chat draft.

## Phase 4 CPU scene-understanding evaluation

**Complete with owner approval.** Qwen3-VL-2B-Instruct answered eight visible questions and abstained on three unsupported questions in one CPU run over text-free synthetic scenes. A second evaluation on public photos and synthetic panels found four complete and three partial visible answers, plus two correct abstentions and one unsupported quantity. Both reports record scoring, provenance, runtime, and reproduction steps. [Fixed-choice evaluation](QWEN_VISION_EVALUATION.md) · [Open-ended evaluation](QWEN_OPEN_VISION_EVALUATION.md)

## Phase 4 dashboard image questions

**Implemented with owner approval.** The bilingual Image view accepts an explicit question with a reviewed photo or captured frame and displays a cancellable CPU result alongside it. The [dashboard evaluation](DASHBOARD_IMAGE_QUESTIONS_EVALUATION.md) records the live vision and OCR checks, response latency, chart abstention, and capture limitations.

## Phase 4 local engine diagnostics milestone

**Implemented with owner approval.** Overview checks prerequisites and runs optional synthetic probes for Chat, transcription, speech synthesis, and OCR. The [evaluation](ENGINE_DIAGNOSTICS_EVALUATION.md) records healthy runs, individual latencies, missing prerequisites, and timeout and contention behavior.

## Phase 4 supervised reminders from Chat

**Implemented with owner approval.** Direct Spanish requests in Chat can preview one local reminder with its text, date, time, and time zone. Edits require a new preview, and explicit confirmation saves one reminder and its audit receipt. The [evaluation](CHAT_REMINDER_EVALUATION.md) covers ambiguous times, edited and canceled previews, expired and repeated confirmations, OCR draft isolation, and delivery after restarting the watcher.

## Later investment gates

Keep early workloads on the current Windows machine. Revisit GPU-enabled training, larger model downloads, external providers, shared infrastructure, and continuous hosting using the workload measurements from preceding phases. Before a major implementation, present the technical explanation and trade-offs. After approval, add tests, run the evaluation, and update the relevant documents with the observed results.
