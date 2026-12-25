# Kira call metrics in Power BI Desktop

## Open the example

Open [KiraCalls.pbip](../reports/power-bi/KiraCalls.pbip) in Power BI Desktop. Select **Refresh now** on first open. Power BI can open the project with an empty model until refresh. The source card reads **Sample data** for the six fictional calls described in the [performance analysis](CALL_PERFORMANCE_ANALYSIS.md). If Power BI prompts for pending queries, select **Apply changes**.

## Use an exported snapshot

Run the setup once from the repository root with PowerShell 7.

```powershell
pwsh -File scripts/prepare-power-bi.ps1
```

The script creates `.local/power-bi/KiraCalls.pbip` with an absolute path to `.local/power-bi/kira-simulated-calls.csv`. Running it again preserves the existing local project. In Kira, use **Calls → Export metrics (CSV)** and place that file at the configured location. Open the local project and select **Refresh**. The source card reads **Local CSV**. The file must exist before the local project can load data.

Replace the existing CSV for the next refresh. Appending snapshots would count calls twice and retain obsolete task counts. The export contains all calls matching the dashboard filters at download time. Clear those filters before exporting if the report should cover the full history.

## Measures

The report filters by UTC date, direction, and consent. Completion rate divides completed calls by the selected call count. A call with multiple saved tasks contributes once to **Calls with tasks**. The task chart counts new tasks and reused links separately. **Measured calls** counts nonblank durations, including zero. **Median processing (s)** divides the median of recorded milliseconds by 1,000. The card displays a dash when no measurement is available.

## Verification

Power BI Desktop 2.159.1231.0 on Windows loaded the project and refreshed a temporary CSV based on the six example calls. Three synthetic durations were set to 1,000, 0, and 3,000 ms. The report showed six calls, 50% completion, two calls with tasks, three measured calls, and a median of 1.000 seconds. Selecting **granted** showed three calls and 100% completion. Selecting **declined** showed one call, zero measurements, and a blank median.

The embedded example refreshed separately with six calls, 50% completion, two calls with tasks, and zero measured calls. The source label and six cards were checked in Desktop after adjusting their formatting. The owner has yet to load a snapshot from their own dashboard history.

The installed Microsoft Tabular library loaded the semantic model with nine columns and nine measures. All 18 report definition files passed validation against eight Microsoft JSON schemas. The application suite passed 300 tests, including three checks for report bindings, the example CSV contract, and local setup.

```powershell
& .\.venv\Scripts\python.exe -B -X utf8 -m unittest discover -s tests/unit
```

[Power BI project format](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview) · [Report definitions](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report) · [Semantic model and cache](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-dataset)
