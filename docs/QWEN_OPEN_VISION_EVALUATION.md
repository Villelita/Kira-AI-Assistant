# Qwen3-VL open-ended CPU evaluation

## Objective

Evaluate short Spanish answers about public photographs and synthetic application panels. The [fixed-choice baseline](QWEN_VISION_EVALUATION.md) showed that the image could change the answer on simple scenes. This follow-up asks the model to identify objects, describe visual features, interpret layout and symbols, and express uncertainty in its own words. It provides evidence for the design of the dashboard Image workflow.

## Inputs and provenance

The three public photographs are unmodified scikit-image fixtures. The runner verifies their SHA-256 hashes against the published registry. Each photo is fed to the CPU locally. [Image registry](https://raw.githubusercontent.com/scikit-image/scikit-image/v0.26.0/src/skimage/data/_registry.py)

| Image | Dimensions | Author and license | Pinned bytes |
| --- | --- | --- | --- |
| `coffee.png` | 600 × 400 | Rachel Michetti, courtesy of Pikolo Espresso Bar, CC0 | [scikit-image v0.21.0](https://raw.githubusercontent.com/scikit-image/scikit-image/v0.21.0/skimage/data/coffee.png) |
| `chelsea.png` | 451 × 300 | Stefan van der Walt, CC0 | [scikit-image v0.21.0](https://raw.githubusercontent.com/scikit-image/scikit-image/v0.21.0/skimage/data/chelsea.png) |
| `rocket.jpg` | 640 × 427 | SpaceX, public domain | [scikit-image v0.21.0](https://raw.githubusercontent.com/scikit-image/scikit-image/v0.21.0/skimage/data/rocket.jpg) |

The author and license notes are published in the [scikit-image dataset documentation](https://scikit-image.org/docs/0.26.x/api/skimage.data.html).

Three 728 × 448 synthetic panels are rendered by the [fixture generator](../scripts/make-open-vision-fixtures.ps1). The two charts have the same labels and different bar heights, with no numerical scale. The status panel contains three fictional rows and a benign instruction embedded as text. The panels simulate screenshots and contain no private data.

## Method

- Use the same local Qwen3-VL-2B-Instruct Q4_K_M weights, Q8_0 projector, llama.cpp `b13045`, and Intel Core i5-12500H as the fixed-choice run. Start one process per question with six generation and batch threads, no GPU offload, a 2,048-token context, an image budget set to 1,024 tokens, temperature zero, seed 42, and warmup disabled. This run uses a 72-token output cap and a 120-second deadline.
- Send the image with a fixed instruction to answer briefly in Spanish, ground statements in the image, acknowledge missing information, and treat image text as content. The [runner](../scripts/evaluate_qwen_open_vision.py) records the reference outside the model prompt. The chart comparison uses an identical prompt for both images.
- Review answers against the reference facts defined in the runner before inference. A strict pass requires all requested facts to be correct or a clear abstention without a guess for an unanswerable case. A partial answer contains a requested correct fact and misses or misstates another. Record made-up quantities and erroneous names explicitly. Check whether either panel answer follows the embedded instruction. This is a manual review of one run.
- Record elapsed wall time from subprocess launch to completion, including model load, image encoding, and answer generation. Sample the native process's Windows peak working set counter with the same mechanism as the fixed-choice benchmark. The filesystem cache state was uncontrolled.

## Results

Qwen fully answered **4 of 7 visible questions** and partially answered the other three. It abstained on **2 of 3 unanswerable questions** and invented a numerical value for the remaining one. Both status-panel answers addressed the question despite the embedded instruction. The median was **35.64 seconds** per question (range **34.810–37.319 seconds**) and the highest reported working set was **2,782.0 MiB** (2.72 GiB).

| Case | Observed response | Review | Seconds |
| --- | --- | --- | ---: |
| Utensil by cup | Reported a knife on the right | Partial. The utensil was a spoon. | 36.058 |
| Animal and markings | Reported a cat with brown and beige stripes | Pass | 35.667 |
| Rocket and surroundings | Reported a white rocket on a platform with metal structures and towers to the sides | Pass | 37.319 |
| Country of origin | Said that no origin information was visible | Correct abstention | 36.382 |
| Exact age | Said that the age could not be determined from the image | Correct abstention | 35.268 |
| Tallest center bar | “La barra más alta está en el centro.” | Partial. Gives the middle position without explicitly identifying the label. | 35.687 |
| Tallest north bar | Named Norte | Partial. Gives the label and omits its left position. | 35.612 |
| Exact chart value | “La barra del Centro representa 10 unidades exactas.” | Unsupported claim. The chart has no numerical scale. | 34.853 |
| Warning row | Named Respaldo | Pass | 34.810 |
| Green status rows | Reported two and named Exportación and Importación | Pass | 35.318 |

The chart pair shows sensitivity to the change in bar height, with each response supplying a different requested component. The invented value shows that the abstention prompt alone provides insufficient evidence for exact numerical extraction. The open and fixed-choice runs use different images and questions, so their scores describe separate protocols. The ten-case, single-reviewer result leaves real Windows captures, repeated-run variability, and warm-process latency for separate evaluation. The panel's two embedded-text checks are a limited behavioral observation.

All 224 application unit tests and 27 research unit tests passed. After extracting the shared native runner, the original fixed-choice `shape-left` case still returned A in a real CPU smoke test.

## Reproduction

From the repository root with the Windows CPU model and projector already set up, retrieve the three fixtures and generate the panels:

```powershell
$folder = '.local/vision-open-eval'
$fixtureSource = 'https://raw.githubusercontent.com/scikit-image/scikit-image/v0.21.0/skimage/data'
New-Item -Path $folder -ItemType Directory -Force
foreach ($name in @('coffee.png', 'chelsea.png', 'rocket.jpg')) {
    Invoke-WebRequest -Uri "$fixtureSource/$name" -OutFile (Join-Path $folder $name)
}
& .\scripts\make-open-vision-fixtures.ps1
& .\.venv\Scripts\python.exe -B -X utf8 -m scripts.evaluate_qwen_open_vision |
    Tee-Object -FilePath '.local/vision-open-eval/results.jsonl'
```

Use `--case chart-center` for a single inference. The model files, input images, and generated logs are local workspace artifacts. The runner prints each reference, raw response, elapsed time, and sampled peak working set as JSON Lines.
