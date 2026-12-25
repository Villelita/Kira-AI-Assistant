# Kira

Kira is a local-first, proactive personal assistant paired with an independent applied machine learning research track. The assistant will respond to conversations and authorized events, retain useful context, and assist with work through permission-controlled tools. The research track builds and evaluates small models from scratch so their mathematics, behavior, and limitations can be understood and reproduced.

## Project status

Phase 0 recorded the project plan and measured the development environment. Phase 1 includes the first NumPy research experiment and a Spanish-capable local text CLI with optional saved conversations. Both run on the laptop CPU.

Phase 2 added local document retrieval, personal memory, and a Spanish intent-classification experiment. Phase 3 added persistent reminders, task extraction, Gmail review, Google Calendar reading, local appointment exports, approved web sources, and MCP document search. The [Phase 3 acceptance record](docs/PHASE_3_LOCAL_ACCEPTANCE.md) describes the live checks and the remaining supervised Gmail send verification.

Phase 4 added live transcription, interruptible spoken replies, window capture, OCR, and experimental image questions. The independent [Transformer experiment](research/experiments/TINY_TRANSFORMER.md) trains a small character model from scratch on CPU.

Phase 5 includes inbound and supervised outbound call simulation from the dashboard and terminal. The dashboard tracks consent, links confirmed tasks, and exports filtered metrics. The [call performance analysis](docs/CALL_PERFORMANCE_ANALYSIS.md) compares measured processing time with the time until audio was available in the browser.

The development machine runs Windows 11 x64 with an Intel Core i5-12500H, 31.71 GiB of RAM visible to Windows, and an RTX 3050 Laptop GPU with 4 GiB of VRAM. The [hardware assessment](docs/HARDWARE_ASSESSMENT.md) records the available interpreter, CUDA checks, and measured capacity.

## Open the local dashboard

Double-click `scripts/open-dashboard.cmd` in File Explorer, or run it from the project directory in PowerShell.

```powershell
& .\scripts\open-dashboard.cmd
```

The dashboard opens in your browser on this computer. The start screen pairs a voice console with **Overview**, **Tasks**, **Gmail**, **Calendar**, **Chat**, **Image**, and **Calls** tabs. **Overview** shows task counts, the first two active tasks, and a shortcut to the most recent email when Gmail is connected. **Tasks** manages the tasks shared with the CLI, **Gmail** reviews mail, and **Calendar** shows the primary Google calendar after consent.

In **Overview** (**Resumen**), select **Check local engines** (**Comprobar motores locales**) to check for the prerequisites for Chat, transcription, speech synthesis, and OCR. **Run tests** (**Ejecutar pruebas**) verifies the detected engines with bundled synthetic samples and shows an outcome and duration for each probe. [Engine diagnostic evaluation](docs/ENGINE_DIAGNOSTICS_EVALUATION.md)

In **Chat**, type a Spanish request such as `Recuérdame mañana a las 09:00 revisar el informe`. Review the text, local date, time, and time zone, then choose **Confirmar recordatorio** to save it. You can edit or cancel the preview. The existing reminder watcher delivers the notice while it is running. [Reminder commands](#schedule-a-local-reminder) · [Chat reminder evaluation](docs/CHAT_REMINDER_EVALUATION.md)

Select **Record voice** (**Grabar voz**), allow microphone access in Edge or Chrome, and speak for up to 20 seconds. Select **Stop and transcribe** to see the text, or **Cancel** to discard the recording. The panel uses the interface language selected when you start recording. Select **Review before sending** to copy the text into **Chat**, edit it, and select **Send** to see the local reply as it is generated. You can type messages directly in **Chat** and ask follow-up questions. Select **Stop** (**Detener**) during generation to keep the draft available to edit or resend. A partial reply is a preview, and only completed turns enter the conversation context. Reloading or closing the page clears the conversation. [Chat streaming evaluation](docs/CHAT_STREAMING_EVALUATION.md)

Enable **Live transcription** (**Transcripción en vivo**) before recording to see provisional text while you speak. **Stop and transcribe** processes the complete recording. **Cancel** stops live transcription and clears the provisional text. [Live transcription evaluation](docs/VOICE_EVALUATION.md#live-transcription)

On a fresh checkout, prepare the portable speech and chat engines and their models once. The setup scripts verify the downloads with SHA-256 and keep the files under `.local`.

```powershell
& .\scripts\setup-whisper.ps1
& .\scripts\setup-llama.ps1
```

See [local speech evaluation](docs/VOICE_EVALUATION.md) and [dashboard chat evaluation](docs/DASHBOARD_CHAT_EVALUATION.md) for the tested setup, measured results, and reproduction commands.

Use **English** or **Español** in the top bar to change the interface language. The browser remembers the preference for the dashboard address. Leave the launcher window open while using the dashboard. Close it or press Ctrl+C inside it to stop the dashboard and clear its Google sessions. [Dashboard evaluation](docs/DASHBOARD_EVALUATION.md)

### Read your Google Calendar

Enable the Google Calendar API in the Cloud project that owns your existing desktop OAuth client. In the local panel, open **Calendar** (**Calendario**) and select **Connect Google Calendar**. Approve the Calendar read scope for the account you want Kira to use. The dashboard uses the same local client JSON configured for Gmail and holds a separate Calendar session. [Setup and evaluation](docs/GOOGLE_CALENDAR_EVALUATION.md#live-setup)

Choose **Today** or **This week**, or type `¿Qué tengo hoy?` or `¿Qué citas tengo esta semana?` in **Chat**. Typed calendar questions open the schedule in **Calendar**. The week runs Monday through Sunday in the browser's time zone.

### Draft an appointment from Chat

Type a direct Spanish request such as `Agenda una revisión el viernes a las 11:00 por 30 minutos`. Kira shows an editable local preview with the title, start, end, duration, and time zone. Enter a time with minutes or specify a.m. or p.m. when Kira asks for clarification. Choose **Edit** to revise the fields, or **Download appointment** (**Descargar cita**) to save `kira-appointment.ics` for manual import into a compatible calendar. The download works with Google Calendar disconnected. [Appointment draft and export evaluation](docs/APPOINTMENT_DRAFT_EVALUATION.md)

### Summarize a public link from Chat

Paste a direct HTTPS URL from `docs.python.org` or `developer.mozilla.org` into **Chat** and select **Send**. You can also type `Resume este enlace` or `Summarize this link` before the URL. Kira displays up to three short excerpts in the source language and a link to open the original page. Use a direct HTML page URL without query parameters. [Example Python documentation page](https://docs.python.org/3.12/library/zoneinfo.html) · [Web reading evaluation](docs/WEB_READING_EVALUATION.md)

### Search your indexed documents from Chat

Type `Busca en mis documentos sala del taller de datos` or `Search my documents for workshop room` and select **Send**. Kira shows up to three matches, with the original file path and line numbers, from the snapshots already in its local index. Use the existing `index add` command to add or refresh documents. The dashboard and CLI use `.local/knowledge.sqlite3` by default. Pass the same `--knowledge-db` path to both entry points when using a different index. [Index setup](#index-and-ask-about-local-documents) · [MCP document search evaluation](docs/MCP_DOCUMENT_SEARCH_EVALUATION.md)

### Review and send a Gmail reply

In **Gmail**, open a message, select **Reply**, and write a plain-text response. **Review email** requests separate Gmail send consent if needed and shows the verified sending account, recipient, subject, and exact message. Select **Confirm and send** to submit the reviewed version. Editing requires a fresh review. If the outcome is uncertain, look in Gmail **Sent** for the reply. The dashboard blocks further Kira sends for that source message. The first evaluation used simulated Gmail. [Supervised Gmail send evaluation](docs/GMAIL_SEND_EVALUATION.md)

### Listen to a chat reply

From the project root, use the existing `.venv` and install the optional speech engine and verified model.

```powershell
$env:UV_CACHE_DIR = Join-Path (Get-Location) '.uv-cache'
uv sync --locked --inexact --no-python-downloads --group tts --no-build --python .\.venv\Scripts\python.exe
& .\scripts\setup-supertonic.ps1
```

Choose **Speech language** (**Idioma de voz**) in **Chat** and select **Listen** (**Escuchar**) below a reply. Choose **Stop audio** to end playback. Starting a recording or leaving the Chat tab also ends playback. The model runs locally on CPU, and the dashboard keeps the audio in memory. [Speech synthesis evaluation](docs/SPEECH_SYNTHESIS_EVALUATION.md)

Choose **Send and listen** (**Enviar y escuchar**) to hear the new reply in phrases as it is generated. **Stop** ends the audio and cancels generation if the turn is still running. The speech language selector controls pronunciation for both playback modes. [Progressive speech evaluation](docs/STREAMING_VOICE_EVALUATION.md)

### Read text from an image

Open **Image** (**Imagen**) and select a PNG or JPG up to 5 MiB. In desktop Edge or Chrome, you can instead choose **Capture window or tab**, select a source in the browser, and review the still image. Sharing ends as soon as the frame is taken. Use **Discard capture** to clear it.

Choose Spanish (Mexico) or English (US) and select **Read image**. The selected Windows OCR language must be available locally. Edit the extracted text in the dashboard or select an excerpt and choose **Open in Chat**. This fills an empty draft. Use **Send** in Chat when the draft is ready. [Image OCR evaluation](docs/IMAGE_OCR_EVALUATION.md)

### Ask about an image

In **Image**, select a PNG or JPG or preview one window or tab frame. Enter a question and select **Ask about the image** (**Preguntar sobre la imagen**). The answer appears alongside the selected image. Choose **Cancel analysis** (**Cancelar análisis**) to stop the local process. The answer uses the dashboard language selected when the request starts.

This experimental feature uses the portable CPU executable and two local Qwen vision files. Compare the response with the image, especially for chart values and other numerical details. [Model setup](docs/QWEN_VISION_EVALUATION.md#reproduction) · [Dashboard vision evaluation](docs/DASHBOARD_IMAGE_QUESTIONS_EVALUATION.md)

## Run the local text assistant

Use a regular PowerShell terminal from the repository root. Use the prepared project interpreter in `.venv`, or prepare it using the Python setup steps below. The setup script verifies the official portable `llama.cpp` package and Qwen model against their published SHA-256 checksums. It stores them under `.local`. Run it on a fresh checkout to prepare the model, then launch the CLI.

```powershell
& .\scripts\setup-llama.ps1
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant chat
```

Type `/exit` to close the chat and shut down its inference process. The default conversation is ephemeral. The optional commands below save, list, resume, inspect, and delete local sessions. Replace `<SESSION_ID>` with the ID the CLI prints. The saved database is unencrypted, and deleting a session removes its transcript while retaining audit metadata.

```powershell
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant chat --save
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant history
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant chat --resume '<SESSION_ID>'
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant show '<SESSION_ID>'
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant delete '<SESSION_ID>' --confirm
```

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s tests/unit -v
& .\.venv\Scripts\python.exe -X utf8 -m scripts.evaluate_local_chat
```

The [local text evaluation](docs/TEXT_ASSISTANT_EVALUATION.md) reports the CPU measurements, the session-resume test, and response quality on the Spanish examples.

## Remember a personal preference

Save an explicit memory and open a fresh chat with memory enabled. Run these examples from PowerShell in the repository root.

```powershell
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant memory set 'color de etiquetas' 'turquesa'
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant chat --memory
```

In chat, ask `¿Qué color guardé para mis etiquetas?` and look for the `Memoria consultada` line. Use `memory list` to see labels and `memory show 'color de etiquetas'` to inspect the stored value. Running `memory set` again with the same label updates that entry. Use `memory remove 'color de etiquetas' --confirm` to remove the example.

Use specific labels and short factual values. The database is `.local/memory.sqlite3`, stored unencrypted. Chat reads relevant entries only when started with `--memory`. A chat turn that repeats a fact can also appear in a saved transcript. [Personal memory evaluation](docs/PERSONAL_MEMORY_EVALUATION.md)

## Index and ask about local documents

Run this example from PowerShell in the repository root. It uses the included [synthetic workshop notes](examples/notas.md). `search` shows up to three lexical matches with their exact source lines. `ask` uses the installed local model to answer with an indexed source citation.

```powershell
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant index add .\examples\notas.md
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant search 'sala del taller de datos'
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant ask '¿En qué sala se realizará el taller de datos?'
```

For your own documents, pass an existing UTF-8 `.md` or `.txt` file to `index add`. Put quotes around paths with spaces. The index stores text snapshots in `.local/knowledge.sqlite3`, separate from chat history. Each file can be up to 2 MiB. Run `index add` again after editing a file to refresh its snapshot. Use `index list` to inspect indexed paths and `index remove .\examples\notas.md --confirm` to remove the example snapshot from the index.

The [retrieval evaluation](docs/LEXICAL_RETRIEVAL_EVALUATION.md) records the Spanish test questions, citation quality, and the lexical baseline for comparison with embeddings.

### Search by meaning

The semantic mode uses Qwen3-Embedding-0.6B Q8_0 from `.local/models`. If the model is missing, run `& .\scripts\setup-llama.ps1 -IncludeEmbeddings` to prepare the verified weights. Index the included workshop notes and build vectors for the indexed passages.

```powershell
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant index add .\examples\notas.md
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant index embed
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant search --mode semantic '¿En qué sala se realizará el taller de datos?'
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant ask --mode semantic '¿En qué sala se realizará el taller de datos?'
```

`index embed` processes the snapshots already in the index and reuses current vectors on repeat runs. After refreshing an edited file with `index add`, run `index embed` again. When only part of the index has current vectors, semantic searches report coverage and return results from that subset. The default for `search` and `ask` is lexical search.

The [semantic retrieval evaluation](docs/SEMANTIC_RETRIEVAL_EVALUATION.md) compares both modes on the same Spanish questions.

## Schedule a local reminder

In PowerShell from the repository root, schedule a reminder and leave the watcher open.

```powershell
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant reminder add 'Revisar notas' --in 30s
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant reminder watch
```

Use `--in` with a positive whole number followed by `s`, `m`, `h`, or `d`. A relative day is 24 hours. For a calendar time, use `--at` with an ISO timestamp including the UTC offset, for example `2026-12-09T16:30:00-06:00`.

Run these commands from another terminal, or stop the watcher with Ctrl+C. Use the ID printed by `reminder add` or `reminder list` to cancel a pending reminder.

```powershell
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant reminder list
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant reminder inbox
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant reminder cancel '<REMINDER_ID>'
```

The watcher shows new notifications in its terminal and catches up on overdue reminders when reopened. The unencrypted database at `.local/reminders.sqlite3` keeps scheduled messages and inbox entries across restarts. [Reminder evaluation](docs/LOCAL_REMINDER_EVALUATION.md)

## Track a local task

From the repository root, add a task with or without a deadline. Use `--remind` with a deadline to receive one notice through `reminder watch`.

```powershell
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant task add 'Ordenar notas'
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant task add 'Revisar presupuesto' --due-in 2d --remind
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant task list
```

Use `--due-at` with an offset-qualified timestamp for a calendar time. For example, `--due-at '2026-12-09T16:30:00-06:00'` uses a UTC offset of minus six hours. `task list` shows open tasks and marks overdue deadlines. Use the task ID printed by `task add` or `task list` when marking a task complete.

```powershell
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant task done '<TASK_ID>'
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant task list --all
```

Completing a task cancels its linked reminder if delivery is still pending. A delivered notice stays in `reminder inbox`. Tasks share the unencrypted local reminder database. [Local task evaluation](docs/LOCAL_TASK_EVALUATION.md)

## Review task suggestions from a note

Run the preview from the repository root. Select a short local UTF-8 `.txt` or `.md` file. The included example contains fictional workshop notes.

```powershell
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant task extract .\examples\compromisos.md
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant task extract .\examples\compromisos.md --mode model
```

The preview shows a suggested action, the numbered source line, the evidence quote, and any grounded owner or deadline. The default rules cover common commitment phrases. The optional model covers more phrasing and requires closer review for cancelled, completed, or hypothetical work. Confirm relative or incomplete dates before using `task add` to save a task. Split long notes into excerpts that fit the model's context. [Commitment extraction evaluation](docs/COMMITMENT_EXTRACTION_EVALUATION.md)

## Inspect a local email

From the repository root, select a local `.eml` file. The included example is a fictional workshop message.

```powershell
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant mail inspect .\examples\correo-taller.eml
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant mail inspect .\examples\correo-taller.eml --actions
```

The preview shows the subject, sender, recipients, date, and any eligible plain-text body. Use `--actions` to review Spanish commitments with line numbers from the decoded body, then use `task add` to save a reviewed task. For an HTML-only email, the preview shows the headers and reports that a plain-text body is unavailable. The message file limit is 16 MiB. [Local email inspection evaluation](docs/LOCAL_EMAIL_EVALUATION.md)

## Classify a local email

```powershell
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant mail classify .\examples\correo-accion.eml
```

The command shows `action_required`, `informational`, or `review` with a reason and the matched subject or decoded body line when available. The rules skip quoted lines and route conflicting signals, missing plain text, and unclear messages to `review`. The classifier is advisory and reads the selected file locally.

The optional research runner compares the shipped rules with TF-IDF and logistic regression using the existing `intent` dependency group. [Email classification evaluation](docs/MAIL_CLASSIFICATION_EVALUATION.md)

## Summarize a local email

```powershell
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant mail summarize .\examples\correo-resumen.eml
```

The preview shows the subject and up to three original excerpts, with a combined limit of 650 source characters. Each excerpt identifies its decoded body line or line range. The command prioritizes explicit changes and shows a review notice when the selected excerpts contain potentially competing dates or revisions. Messages with an unavailable plain-text body show the reader status. [Email summary evaluation](docs/MAIL_SUMMARY_EVALUATION.md)

## Preview an email reply

```powershell
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant mail draft .\examples\correo-borrador.eml --instruction 'Confirma que recibí el archivo y pregunta cuál es el plazo para revisarlo.'
```

The installed CPU model drafts a short reply in Spanish from your instruction and the message's current plain-text body. The preview shows a single recipient from `Reply-To` or `From`, the reply subject, and the draft body for review. Check the recipient, wording, and facts before using the reply. Large messages use an automatically selected excerpt and display a notice. Ambiguous addresses, unsupported detected facts or promises, unavailable plain text, and instructions too long for the model context produce an error. [Email draft evaluation](docs/MAIL_DRAFT_EVALUATION.md)

## List Gmail inbox headers

Enable the Gmail API in the selected Google Cloud project and create an OAuth client of type **Desktop app**. For an app restricted to the Google account that creates it, Google offers **Personal mode**. Choose the account and audience in Google Auth Platform. Download the client JSON and save it locally as `.local/gmail-client.json` or pass its location with `--client-config`. [Gmail desktop setup](https://developers.google.com/workspace/gmail/api/quickstart/python) · [Google Auth Platform audiences](https://support.google.com/cloud/answer/15544987)

```powershell
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant mail inbox --limit 5
```

Run the command from the repository root in your local PowerShell with a browser available. Select the account and review the requested Gmail metadata permission on Google's consent screen. The command displays up to five senders, subjects, UTC timestamps, and message IDs. Tokens and listing results are held in memory for the run. The optional `gmail` dependency group is required. [Gmail connector evaluation](docs/GMAIL_INBOX_EVALUATION.md)

## Read a selected Gmail message

In the same Google Cloud project, open **Google Auth Platform > Data Access > Add or Remove Scopes** and add `https://www.googleapis.com/auth/gmail.readonly` if it is missing. Keep the existing Desktop app JSON and the metadata scope for inbox listing. Google grants read-only access at the account level. Each `mail read` command requests one message by the ID you supply. [Gmail scope reference](https://developers.google.com/workspace/gmail/api/auth/scopes) · [Google Auth Platform setup](https://developers.google.com/workspace/gmail/api/quickstart/python)

Copy a **Message ID** from `mail inbox`, replace `MESSAGE_ID` below, and review Google's consent screen when the command opens the browser.

```powershell
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant mail read 'MESSAGE_ID' --classify --summary
```

Use both flags or either flag individually. Without flags the command displays headers and the plain-text body. Classification includes its evidence and the summary quotes the body with source line numbers. The command processes the selected message locally in memory, with a 16 MiB limit on the decoded MIME. Gmail's raw response can include attached MIME parts. The preview skips attachment contents and HTML. [Gmail read evaluation](docs/GMAIL_READ_EVALUATION.md)

## Preview a reply to a Gmail message

Pass the **Message ID** from `mail inbox` with `--gmail-id` and say what the reply should do. This uses the same desktop client configuration and `gmail.readonly` consent as `mail read`.

```powershell
& .\.venv\Scripts\python.exe -X utf8 -m src.assistant mail draft --gmail-id 'MESSAGE_ID' --instruction 'Confirma que recibí el archivo y pregunta cuál es el plazo para revisarlo.'
```

The local model generates a Spanish reply and displays it with the proposed recipient and subject. When the message exceeds the context budget, the preview indicates that it used an excerpt. Review the recipient, facts, and wording before using the preview. [Gmail reply evaluation](docs/GMAIL_DRAFT_EVALUATION.md)

For a brief receipt acknowledgement, run `mail acknowledge`. It uses Gmail's metadata permission to pick the newest eligible message from up to five recent inbox entries. It skips messages marked as automated, messages with mailing list headers, and ambiguous or common no-reply addresses. The terminal displays a standard acknowledgement for review. [Gmail reply evaluation](docs/GMAIL_DRAFT_EVALUATION.md)

## Review and save a task from Gmail

Open the Windows launcher to choose a recent message. Confirm the existing Gmail read-only permission in the browser, then enter the number beside the message in the terminal. Enter on an empty prompt cancels the preview.

```powershell
& .\scripts\open-gmail-commitments.cmd
```

The rules display suggested tasks, stated owners, deadlines, and source lines from the current message. The preview prefers plain text and can extract text from HTML when needed. In that case, the line numbers refer to the extracted text.

To save a task, enter the number beside the suggestion, review the title and deadline, then type `s` to confirm. Press Enter at either save prompt to finish with a preview. Relative, missing, and competing deadlines are saved as pending dates. Repeating the confirmation for an already saved suggestion returns its current status. The underlying `mail commitments` command provides preview-only operation unless it is run with `--save`. [Gmail task workflow evaluation](docs/GMAIL_COMMITMENTS_EVALUATION.md)

## Run the XOR experiment

Run these PowerShell commands from the repository root with `uv` available. For a fresh checkout, prepare the local interpreter and environment with `uv python install` and `uv sync`. Once the environment is prepared, set the two path variables and run the last two commands to run the experiment and its tests offline.

```powershell
$env:UV_PYTHON_INSTALL_DIR = Join-Path (Get-Location) '.uv-python'
$env:UV_CACHE_DIR = Join-Path (Get-Location) '.uv-cache'
uv python install 3.12.16 --no-bin --no-registry
uv sync --locked --no-python-downloads --managed-python --group xor --no-build
uv run --offline --locked --no-python-downloads --managed-python --group xor python -m research.experiments.xor
uv run --offline --locked --no-python-downloads --managed-python --group xor python -m unittest discover -s tests/research -v
```

The [XOR experiment report](research/experiments/XOR.md) explains the gradients, comparison settings, measured results, and evaluation limits.

## Run the Spanish intent experiment

Use the project-local Python 3.12 environment. The `intent` dependency group provides scikit-learn for the research experiment. The runner reads the versioned synthetic CSV and reports a majority baseline, logistic regression, and abstention metrics on grouped splits.

```powershell
$env:UV_PYTHON_INSTALL_DIR = Join-Path (Get-Location) '.uv-python'
$env:UV_CACHE_DIR = Join-Path (Get-Location) '.uv-cache'
uv sync --locked --no-python-downloads --managed-python --group xor --group intent --no-build
& .\.venv\Scripts\python.exe -B -X utf8 -m research.experiments.intent_classification
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests/research/intent -v
```

The [classification report](research/experiments/INTENT_CLASSIFICATION.md) records dataset design, per-intent scores, and error examples.

## Train the tiny Transformer

Use the project-local Python and NumPy environment prepared for XOR. The research runner trains a character-level Transformer with manual gradients and compares it with a smoothed bigram on held-out synthetic Spanish prompts.

```powershell
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
& .\.venv\Scripts\python.exe -B -X utf8 -m research.experiments.tiny_transformer
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/research -p test_tiny_transformer.py -v
```

The [Transformer experiment report](research/experiments/TINY_TRANSFORMER.md) includes the equations, fixed corpus and splits, three-seed comparison, generation example, and measured CPU resource use.

## Simulate calls in the dashboard

Open the **Calls** tab (**Llamadas**), select a direction and scenario, and start the simulation. For an outbound call, review the fictitious contact and purpose and then select **Confirm simulated dial**. The panel shows the result and offers playback of Kira's voice and any released synthetic caller audio. Completed calls with consent show the transcript, summary, and task suggestions. This workflow has no provider connection. [Dashboard workflow and evaluation](docs/DASHBOARD_CALLS_EVALUATION.md)

Select **Save to Tasks** (**Guardar en Tareas**) on a suggestion to review its title and source excerpt before saving. A confirmed suggestion remains one task across repeated saves and simulations that produce the same action, owner, and deadline. The title preserves the scripted deadline as text. The workflow does not schedule a reminder. [Confirmed call task saves](docs/DASHBOARD_CALLS_EVALUATION.md#confirmed-task-saves)

**Simulated call history** shows the direction, scenario, date, outcome, consent status, and linked tasks. Combine **Direction**, **Consent**, and **With saved tasks** to narrow the history. **Show older calls** keeps the selected filters. History starts with new runs from the dashboard and survives restarts. [History and retention](docs/DASHBOARD_CALLS_EVALUATION.md#simulated-call-history)

Choose **Export metrics (CSV)** (**Exportar métricas (CSV)**) to download `kira-simulated-calls.csv` with one row per matching simulation across all pages. The dashboard shows the number of calls and skips the download if none match. For Power BI, replace the previous snapshot for the same filters to avoid counting calls twice. [CSV fields and timing](docs/DASHBOARD_CALLS_EVALUATION.md#simulated-call-metrics)

### Review the Power BI report

Open [KiraCalls.pbip](reports/power-bi/KiraCalls.pbip) in Power BI Desktop and select **Refresh now** to see six fictional calls labeled **Sample data**. For your own metrics, run `pwsh -File scripts/prepare-power-bi.ps1` once, save the dashboard export as `.local/power-bi/kira-simulated-calls.csv`, and open `.local/power-bi/KiraCalls.pbip`. Select **Refresh** after replacing the CSV. [Report setup and evaluation](docs/POWER_BI_REPORT.md)

## Simulate an inbound call

Run a synthetic scenario from the repository root. The terminal shows the call events, the AI disclosure, and, for a completed call with consent, transcript excerpts and task suggestions for review.

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m src.assistant call simulate
& .\.venv\Scripts\python.exe -B -X utf8 -m src.assistant call simulate --scenario withdrawn
```

Use `--json` for a structured report and `--help` to see the available scenarios. The simulation uses built-in dialogue and needs no phone provider or accounts. [Scenarios and evaluation](docs/SIMULATED_CALL_EVALUATION.md)

Use `--audio` to run the scenario through the installed Supertonic voice and Whisper transcription. Add `--wav` with a new local filename to save audio for listening. Kira uses its usual voice for the disclosure and closing. The fictitious caller uses a second synthetic voice. [Audio workflow and evaluation](docs/SIMULATED_CALL_AUDIO_EVALUATION.md)

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m src.assistant call simulate --audio --wav .local\call-demo.wav
```

## Simulate an outbound call

Run the outbound scenario and review the fictitious contact and purpose shown in the terminal. Type `MARCAR` to confirm this simulation, or press Enter to cancel. Kira's spoken disclosure and the contact's scripted consent come after the simulated answer. The `--wav` option saves released synthetic audio to a new file. [Outbound scenarios and evaluation](docs/SIMULATED_OUTBOUND_CALL_EVALUATION.md)

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m src.assistant call simulate-outbound --wav .local\outbound-demo.wav
```

## Project documentation

| Document | Purpose |
| --- | --- |
| [AGENTS.md](AGENTS.md) | Session handoff, approvals, verification, and the GitHub workflow |
| [PROJECT_VISION.md](docs/PROJECT_VISION.md) | Product purpose, learning objectives, and portfolio outcomes |
| [REQUIREMENTS.md](docs/REQUIREMENTS.md) | User capabilities and acceptance evidence |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | Module boundaries, interfaces, data flows, and trade-offs |
| [ROADMAP.md](docs/ROADMAP.md) | Incremental milestones for production and research |
| [HARDWARE_ASSESSMENT.md](docs/HARDWARE_ASSESSMENT.md) | Measured environment and compatibility checks |
| [SECURITY.md](docs/SECURITY.md) | Permission levels, data handling, and external integrations |
| [DECISIONS.md](docs/DECISIONS.md) | Decision status, rationale, and outstanding approvals |

The public name will be selected later. Documentation, source code, and Git commit messages use English. Project discussions use Spanish.
