# Gmail reply preview evaluation

The evaluation exercised `mail draft --gmail-id` on Windows 11 with CPython 3.12.16 and `llama-completion` build 13045. It used Qwen2.5-1.5B-Instruct Q4_K_M with six CPU threads, a 2,048-token context, up to 256 generated tokens, temperature zero, and seed 42. The fixture was the repository's [synthetic reply email](../examples/correo-borrador.eml) with reserved example addresses.

## Observed results

The command requested the `gmail.readonly` scope through a stubbed authorization function. The Gmail HTTPS transport returned the fixture as Base64URL MIME. The adapter made one GET for the requested ID. The real local model produced an acknowledgement that the file was received and asked for the review deadline. The preview displayed `proyectos@example.invalid` from `Reply-To` and `Re: Archivo del taller ficticio` as the subject. The populated synthetic task database retained its original bytes, and the test directory gained no files. The command took **4.479 seconds** in this run, including model startup, with synthetic Gmail transport and authorization.

Five new automated tests cover selecting exactly one source, rejecting a blank instruction or invalid ID before authorization, verifying the requested Gmail scope and GET, filtering quoted content and MIME alternatives, rejecting unavailable messages and ambiguous recipients before generation, and blocking an unsupported commitment. All 29 Gmail tests passed within 154 application tests. The six cases in the existing local-file draft evaluation passed. Research regressions passed 5 XOR, 8 intent-classification, and 5 mail-classification tests.

The real-model evaluation uses one synthetic message. The body checks cover recognized patterns, and the owner reviews the recipient, meaning, and tone. The generated greeting used awkward punctuation in this case. The live Gmail draft preview remains unverified. [Live command](../README.md#preview-a-reply-to-a-gmail-message)

## Workspace launcher

The owner's local `.local/open-gmail-draft.cmd` opens the project directory and runs `mail acknowledge` directly. The launcher prints `Acuse rapido de Gmail` so the owner can identify this path. The command requests the headers needed to choose one recipient, screens up to five inbox results, and prints a fixed Spanish receipt acknowledgement for the newest eligible entry. It uses one metadata authorization and derives the reply subject and proposed recipient from the selected headers. Running the Windows launcher from a different directory passed with simulated Gmail responses.

The owner's live screenshot verified the long-message context notice and exposed two issues with the previous launcher. It picked a no-reply security alert and the generated body added details about a form and deadline. In the corrected launcher's simulated reproduction, a newer no-reply alert was skipped and the next email received the exact acknowledgement preview. The three additional CLI tests verified metadata-only requests, date ordering and sender fallback, `Reply-To` selection, automated and ambiguous address rejection, and the outcome when all entries are ineligible. At that point, the full application suite passed 160 tests and the research suites passed 18.

A subsequent owner screenshot confirmed that the updated launcher showed the standard acknowledgement, but it selected a notification whose address embedded `noreply` after an `updates-` label. Address matching now recognizes no-reply markers at separator boundaries, and the metadata filter skips entries with `List-Id` or `List-Unsubscribe`. A simulated Windows launcher run skipped both an `updates-noreply` address and a mailing list and selected the next eligible message. The application suite passed 161 tests. Live verification of the expanded filter is pending.

## Long-message regression

The owner encountered a prompt context error when the launcher selected a long Gmail message. The draft path now fits an excerpt to the existing model budget, retains the entire owner instruction, and shows a notice when the excerpt is partial. The factual checks use the text included in the prompt.

The real-model run passed with the original synthetic email in 4.259 seconds and with 400 appended lines in 5.440 seconds. Both cases produced the requested acknowledgement and deadline question. The three context regression tests cover prompt sizing with accented and escaped text, facts omitted by excerpting, and oversized instructions.

## Reproduce

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m scripts.evaluate_gmail_draft
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit -p 'test_gmail.py' -v
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
```
