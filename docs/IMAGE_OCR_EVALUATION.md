# Local image OCR evaluation

## Workflow and environment

The Image tab extracts printed text from an explicitly selected image. The user can edit the result, select an excerpt, and open it in Chat. The dashboard preserves a draft that already contains text. A separate Send action submits the edited draft.

The Windows 11 x64 test host had an Intel Core i5-12500H and `es-MX` and `en-US` recognition available. Windows PowerShell 5.1.26100.10248 invokes Windows Runtime to decode the PNG or JPEG into a software bitmap and recognize it in the selected language. The Python adapter uses CPython 3.12.16 and the standard library. Browser tests used Edge 158.0.4370.61 and Node.js 24.22.3. [Windows OCR API](https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr.ocrengine.recognizeasync) · [Windows bitmap decoder](https://learn.microsoft.com/en-us/uwp/api/windows.graphics.imaging.bitmapdecoder.getsoftwarebitmapasync)

The fixture generator renders two synthetic notices using 34-pixel Segoe UI on a white background. It makes a degraded Spanish copy by rescaling the image from 1,120 by 228 pixels to 224 by 46 and back. The fixtures also include an empty image, a 4,097-pixel-wide image, and a truncated PNG. The generator stores the manifest and images under the ignored `.local/ocr-eval` directory. It uses no existing screenshots, user data, or randomness.

Character error rate (CER) is the minimum number of character insertions, deletions, and substitutions divided by the number of reference characters. The evaluator applies Unicode NFC and normalizes whitespace before comparing, preserving accents, case, and punctuation. API timing starts before the local request and ends after reading the complete response. Browser timing measures from selecting Read image to visible text. Both include the fresh worker's startup time.

## Observed results

| Fixture | API time | Result in the measured run |
| --- | ---: | --- |
| Spanish PNG | 1.94 s | 0 errors in 81 reference characters |
| English JPEG | 1.93 s | 0 errors in 82 reference characters |
| Degraded Spanish PNG | 1.96 s | 52 errors in 81 reference characters (64.2% CER) |
| Blank PNG | 1.92 s | HTTP 422, `imageNoText` |
| Oversized PNG | 1.88 s | HTTP 422, `imageDimensions` |
| Truncated PNG | 1.88 s | HTTP 400, `imageInvalid` |

Edge displayed the editable Spanish text after 2.72 seconds and the English text after 2.02 seconds. The test preserved an existing chat draft, copied a user-selected corrected excerpt into an empty draft, and observed no chat requests during extraction or transfer. It also checked both dashboard languages and layouts down to 320 pixels. The service tests covered format validation, missing recognition, temporary file cleanup, and the timeout error.

These are individual measurements on synthetic printed notices. The blurry result shows why OCR needs review. Handwriting, camera capture quality, complex document layouts, and peak memory remain unmeasured.

## Window and tab capture

The browser test draws a synthetic two-line Spanish notice in a canvas stream presented as a window and in a real Edge tab. Both paths run the same frame capture, preview, and local OCR. The native tab run uses an isolated Edge profile and a Chromium testing flag to select the synthetic source by its unique title. Capture time runs from the simulated click through the visible preview, including automated selection. OCR time runs from Read image to visible text. Normalize whitespace when scoring the 57 reference characters. [Chromium capture switches](https://chromium.googlesource.com/chromium/src/+/main/chrome/common/chrome_switches.cc)

| Source | Capture to preview | Preview to OCR text | Character errors |
| --- | --- | --- | --- |
| Real Edge tab | 0.14 s | 1.15 s | 0/57 |
| Simulated window | 0.06 s | 1.00 s | 0/57 |

The browser tests verified that denied permission, full-monitor and unknown surfaces, and a stream returned after navigation produce no preview or OCR request. The accepted tracks were stopped before review. They also checked proportional reduction of a 4,200-pixel-wide frame, file replacement, capture removal, an editable Chat draft with zero chat requests, and the preview at a 320-pixel viewport.

The two measurements used Windows 11, the Intel Core i5-12500H, Edge 158.0.4370.61, Node.js 24.22.3, and CPython 3.12.16. The native Windows window picker was not verified end to end. Its automated selection did not complete in the test session. Other browsers, protected window content, and peak memory during capture remain unmeasured.

## Reproduce

Use the existing Windows environment and run from the repository root. The recognition languages used by the fixtures must be available to the Windows OCR engine.

```powershell
& .\scripts\make-ocr-fixtures.ps1
& .\.venv\Scripts\python.exe -B -X utf8 -m scripts.evaluate_image_ocr
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
node --test tests/browser/dashboard.mjs

$env:DASHBOARD_OCR_FIXTURES = '.local/ocr-eval'
node --test tests/browser/dashboard.mjs
$env:DASHBOARD_NATIVE_CAPTURE = 'tab'
node --test tests/browser/dashboard.mjs
Remove-Item Env:DASHBOARD_NATIVE_CAPTURE
Remove-Item Env:DASHBOARD_OCR_FIXTURES
```
