# Simulated call performance

## Measured processing time

The December 24, 2026 [dashboard evaluation](DASHBOARD_CALLS_EVALUATION.md#simulated-call-metrics) recorded one inbound and one answered outbound simulation with the installed local speech engines. The exported `render_ms` field measures time inside the audio renderer. The browser observed the time from starting the inbound simulation or confirming the outbound one until the audio was available.

| Direction | Renderer (ms) | Browser (ms) | Difference (ms) | Renderer share |
| --- | ---: | ---: | ---: | ---: |
| Inbound | 28,718 | 28,941 | 223 | 99.23% |
| Outbound | 29,266 | 29,469 | 203 | 99.31% |

Subtract renderer time from browser time to obtain the difference. Divide renderer time by browser time to calculate its share. The median renderer time across these two observations was **28.992 seconds**. Both runs spent more than 99% of the observed time in the renderer. The data supports examining speech synthesis and transcription separately in a future performance study. One observation per direction leaves typical latency and the cause of the difference unresolved.

## Example for report calculations

The following six invented records illustrate the version 1 export format. Their empty timing fields represent unavailable measurements. Keep the example separate from measured runs.

```csv
schema_version,simulation_date_utc,direction,outcome,consent,new_tasks,reused_tasks,render_ms
1,2026-01-05,inbound,completed,granted,1,0,
1,2026-01-05,inbound,completed,granted,0,1,
1,2026-01-06,outbound,completed,granted,0,0,
1,2026-01-06,outbound,no_answer,not_requested,0,0,
1,2026-01-07,inbound,declined,declined,0,0,
1,2026-01-07,inbound,audio_failed,unknown,0,0,
```

| Consent selection | Calls | Completed | Completion rate | Calls with tasks | New tasks | Reused links | Audio failures |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| All | 6 | 3 | 50% | 2 | 1 | 1 | 1 |
| Granted | 3 | 3 | 100% | 2 | 1 | 1 | 0 |
| Withdrawn | 0 | 0 | n.a. | 0 | 0 | 0 | 0 |

Count each row once. Completion rate divides completed calls by all calls in the selection. A call contributes once to the task count when either task column is positive. Sum each task column separately. The reused link in this example belongs to the same task as the earlier new link.

## Power BI report

Use one local CSV snapshot as the source. Replace the snapshot on refresh because later task saves can change existing rows. Use the UTC date, direction, and consent as filters. Recalculate rates from the selected rows and display an unavailable value when the denominator is zero. Show the number of measured rows alongside median processing time and exclude blank durations from that median. A measured zero remains a valid observation.

The [Power BI report](POWER_BI_REPORT.md) compares outcomes by direction and shows separate counts for newly created tasks and reused links. The current export contains only renderer time. Browser timing comes from the evaluation and requires a separate source for any future comparison.
