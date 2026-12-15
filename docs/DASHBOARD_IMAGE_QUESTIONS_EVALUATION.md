# Dashboard image questions evaluation

## Objective

Let the owner ask a question about a PNG, JPEG, or previewed window or tab frame from the Image view. The experiment measures the local browser-to-model workflow and tests whether the dashboard can stop inference and avoid repeating an unsupported chart quantity observed in the [open-ended benchmark](QWEN_OPEN_VISION_EVALUATION.md).

## Workflow and runtime

- The browser shows a local file preview or the captured frame. Asking a question sends the image and at most 400 characters to an authenticated loopback endpoint. The selected dashboard language fixes the answer language for the request. The result appears as plain text alongside the preview. Changing the source or editing the question clears the old answer.
- The portable llama.cpp `b13045` process runs Qwen3-VL-2B-Instruct Q4_K_M with the Q8_0 vision projector on the Intel Core i5-12500H. One fresh process uses six CPU threads, zero GPU offload, a 2,048-token context, a 1,024-token image budget, temperature zero, seed 42, and a 96-token answer cap.
- The image job holds the same inference slot as Chat, speech, and OCR. The cancel route signals the active job by its run ID. The worker kills and reaps the child process before releasing the slot. The browser also requests cancellation when leaving Image.
- For recognized chart-value questions, Windows OCR first checks for readable numeral strings. Missing numerals produce an abstention before generation. If the model runs, reported numeral strings must appear in the OCR text. This conservative check can miss valid values when OCR fails and cannot establish that a visible number belongs to the requested bar. Ordinary visual descriptions and comparisons still use the vision model.

## Test cases

The photo case uses the CC0 scikit-image picture `chelsea.png`. The chart case uses the existing 728 × 448 generated chart with categorical labels and no numerical scale. The capture fixture shows a synthetic Spanish confirmation notice with an appointment time. The test opens a temporary browser profile and isolated database. [Fixture provenance](QWEN_OPEN_VISION_EVALUATION.md#inputs-and-provenance)

- Ask which animal appears in the uploaded picture and compare the answer with the preview.
- Ask for the heading in one captured frame after the browser releases the capture track. Compare with the fixture title.
- Start another analysis, cancel it, verify that the response area stays empty, and confirm that a later request can run.
- Ask for the exact number represented by the center bar in the unscaled chart. Require an explicit abstention with no reported digits.

## Results

On December 14, 2026, Edge 159.0.4402.55 and Chrome 158.0.8127.108 completed the dashboard run with the real CPU vision model and Windows OCR engine. Edge used a simulated picker that supplies a canvas video track of a window fixture. Chrome's native picker selected a real browser tab containing a synthetic notice. In both runs the dashboard encoded one frame and stopped the capture track before uploading.

| Probe | Observation | Edge | Chrome |
| --- | --- | ---: | ---: |
| Captured frame to answer | Identified the confirmation heading with the preview still visible. | 61.80 s | 44.20 s |
| Cancel to acknowledgement | Left the answer area empty. A later image request succeeded. | 0.06 s | 0.06 s |
| Uploaded photograph to answer | Identified a cat with the photo still visible. | 53.67 s | 45.13 s |
| Unscaled chart to abstention | Returned uncertainty with no digits. OCR reported no readable numerals, so the vision model was skipped. | 0.90 s | 0.95 s |
| Read image to OCR on the same frame | Matched the synthetic reference with 0 of 57 character errors in each run. | 0.91 s | 0.88 s |

The native Edge picker attempt timed out before delivering a test frame. The native Chrome tab reached preview in 0.54 seconds. A separate [real Windows Notepad evaluation](IMAGE_OCR_EVALUATION.md#real-windows-notepad-window) covers native window capture and OCR. The timings describe individual runs with different capture modes. Peak dashboard memory was not sampled.

All 230 application unit tests and 27 research unit tests passed. A direct CPU pilot before adding OCR corroboration returned an unsupported exact quantity on the unscaled chart despite the explicit instruction to abstain. Evidence checks cover recognized chart-value wording and literal numeral matches. This prototype's response still needs review for visual association, context, and unsupported claims outside that check.

## Reproduction

Prepare the photos, chart, OCR fixtures, and CPU assets using the existing [vision](QWEN_OPEN_VISION_EVALUATION.md#reproduction) and [OCR](IMAGE_OCR_EVALUATION.md) instructions. Run the browser suite from the repository root.

```powershell
& .\scripts\make-ocr-fixtures.ps1
$env:DASHBOARD_OCR_FIXTURES = '.local/ocr-eval'
$env:DASHBOARD_VISION_FIXTURES = '.local/vision-open-eval'
node --test tests/browser/dashboard.mjs
```

The test uses a simulated display picker by default. Setting `DASHBOARD_NATIVE_CAPTURE=tab` requests the browser's native picker for a synthetic tab. The timing probes use browser wall time from submit or cancel to a visible result. Automated cases also exercise authorization, upload bounds, safe error codes, cancellation, temporary file cleanup, and escaped model output.
