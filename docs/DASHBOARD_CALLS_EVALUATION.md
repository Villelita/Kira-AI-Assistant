# Dashboard call simulation evaluation

## Workflow

Open **Calls** in the local dashboard, choose **Inbound** or **Outbound**, and select a built-in scenario. Select **Simulate inbound call** to start an inbound run. An outbound run first displays the fictitious contact, purpose, and scenario. **Confirm simulated dial** submits a session-bound, single-use review that expires after five minutes. **Cancel** closes the review without running the simulation. When the simulation finishes, use the browser's audio controls to play the released WAV. Successful calls with consent show the transcript, source lines, and task suggestions.

The dashboard uses the existing scripted call state machine, Kira's local Supertonic voice, and local Whisper. The provider, contact list, microphone, and telephone network are outside this workflow. The simulated callee's consent is a different event from the owner's authorization to mark the outgoing call. Declined or withdrawn consent omits caller content. No-answer scenarios omit audio and transcript. The dashboard keeps the final WAV and result in the current page instead of storing a call record.

## Verification

The Python test run passed 288 application tests and 27 research tests. The route tests verify the local session and origin, allowlisted request shapes, unchanged outbound preview, review expiry and cancellation, concurrent confirmation, shared engine contention, and recovery after an audio error. Both Edge variants passed, one with bounded fixture audio and one with the installed call audio engines.

The isolated Edge run used the installed Supertonic and Whisper engines for the call scenarios. In this run, the inbound clip was available after 13.30 seconds and the outbound clip after 13.96 seconds from its confirmation. Both clips decoded in the browser and showed the expected Spanish source-linked task. Playback started only after a user gesture in the browser test. Leaving the tab paused it. The test also verified cancellation without a dial, one dial after a double-click, no audio on a no-answer result, both UI languages, and layout at 320 and 390 pixels. The call workflow issued no Gmail or Calendar requests. Physical speaker output and real provider behavior were outside this test.

## Reproduce

Run this from the project root with the existing local audio assets available for the second case. The Edge test creates an isolated browser profile and uses synthetic fixtures for all calls.

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
node --test tests/unit/appointment-draft.mjs tests/browser/dashboard.mjs
$env:DASHBOARD_REAL_CALL_AUDIO = '1'
node --test tests/browser/dashboard.mjs
Remove-Item Env:DASHBOARD_REAL_CALL_AUDIO
```
