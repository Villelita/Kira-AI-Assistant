# Synthetic inbound call audio evaluation

The audio mode uses the same scripted inbound events and one authorized fictitious contact as the text simulator. Kira's disclosure and closing use speaker 0 of the installed Supertonic 3 INT8 model. The fictitious caller uses speaker 1. These are synthetic voices. The disclosure is generated before the scripted consent event, and the caller's generated audio goes to the local Whisper `base` engine only after the state machine accepts consent. Native 44,100 Hz mono speech is converted to 16,000 Hz mono PCM16 for recognition and export. [Supertonic speaker configuration](https://k2-fsa.github.io/sherpa/onnx/tts/supertonic.html) · [Local speech evaluation](SPEECH_SYNTHESIS_EVALUATION.md)

Consent is a distinct scripted event. The current run is sequential and processes individual clips, so its timing does not represent a live telephone stream. A completed call returns the recognized transcript, extractive summary, and task suggestions. Withdrawal or interruption clears caller audio and derived text as soon as the simulator processes that event. An explicit `--wav` path saves the released synthetic audio to a new file. The export consists of Kira's disclosure, accepted caller turns, and Kira's closing, with short pauses. On a denied or withdrawn call, only the spoken disclosure can be exported. An unauthorized contact produces no audio. The simulation never uses real phone audio or a provider.

## Observed results

On December 18, 2026, the installed Windows CPU engines completed these cases through the CLI without new dependencies. The first run produced `simulated-call-audio-demo.wav` with 25.12 seconds of audio. Whisper's transcript matched both scripted utterances exactly in this run. The suggested task cited line 2 and paired Irene with the relative deadline `mañana`. Synthesis took 9.89 seconds across four requests. Recognition took 2.39 seconds across two requests. Those are aggregate stage timings from one run, including local engine startup per request and excluding resampling and final file writing.

An additional decode of the beginning and end of the exported WAV recovered Kira's disclosure and closing wording. Punctuation differed in the decode. This verifies speech content through Whisper. Listening quality on speakers was not measured.

| Scenario | Synthesis calls | Recognition calls | Released caller turns | Exported audio |
| --- | ---: | ---: | ---: | --- |
| Granted | 4 | 2 | 2 | 25.12 s |
| Declined | 1 | 0 | 0 | 10.97 s of disclosure |
| Withdrawn | 3 | 2 | 0 | 10.97 s of disclosure |
| Unauthorized | 0 | 0 | 0 | No WAV |

The audit and reports for the declined, withdrawn, and unauthorized cases contained no transcript, excerpts, or task suggestions. Seven automated audio tests covered PCM conversion, the actual recognition result feeding the task rules, speaker selection, consent denials, withdrawal, duplicate deliveries, engine errors, and output-file protection. The full run passed 277 application tests and 27 research tests. Recognition quality on live, noisy, or telephone-grade audio remains unmeasured.

## Reproduce

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m src.assistant call simulate --audio --wav .local\call-demo.wav --json
& .\.venv\Scripts\python.exe -B -X utf8 -m src.assistant call simulate --audio --scenario withdrawn --json
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
```
