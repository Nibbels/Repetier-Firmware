# Research: early rejection of impossible averaging windows

Reproduce with [scan-early-window.py](../../tools/scan-early-window.py). Synthetic timing only, not a complete firmware/ADC replay. The existing PressureMeasurement collects N fresh readings before deciding stability (strict max-min < tolerance), then allows five attempts separated by a 100 ms settling delay plus minimum spacing. Once a partial batch exceeds tolerance, completing that same batch cannot make it stable. However, rejecting immediately spends the fixed retry count sooner and changes when subsequent windows observe a transient.

Model: fixed conversion cadence 125/154/190 ms, five start phases, alternating +/-100 or sparse +100 digit disturbance, ending at 0..5000 ms in 25 ms increments, tolerance 15, minimum spacing 15. Compare unchanged full windows vs early rejection, same finite five attempts. No change to sensor faults, overload or motion considered by this estimator-only model.

| Readings | Cases | Both stable | Old only stable | New only stable | Both failed | Mean time gain among both stable (ms) |
|---:|---:|---:|---:|---:|---:|---:|
| 3 | 6030 | 2406 | 878 | 0 | 2746 | 13.98 |
| 5 | 6030 | 2406 | 2246 | 0 | 1378 | 209.38 |
| 8 | 6030 | 2406 | 3464 | 0 | 160 | 543.93 |

At three samples, 154 ms cadence and 2400 ms alternating disturbance, old succeeds after 3080 ms/15 admitted readings; early reject fails after 2310 ms/10. The early policy saves a mean 3.2 admitted readings per attempt at N=3, but sacrifices 878 recovered cases. Reject the naive optimization. Preserve recovery opportunities, fresh readings and independent protection checks. No change to PressureMeasurement in this checkpoint.

Owner clarification 2026-12-03: drift may interfere but need not itself be controlled. Prioritize estimation of the current contact coordinate and uncertainty, not a separate drift regulator. Slow drift between points is handled by fresh local zero; within-point drift matters relative to the force change and local D-out. Do not invent automatic E correction, extra wait-until-zero loops, or mandatory new trend thresholds. Investigate actual error and missed contacts first; only add shared statistics to PressureMeasurement when a concrete consumer and evidence justify them. A nonzero slope alone is not a failure. See [filament coupling and drift](filament-coupling-and-drift.md) and [endpoint experiment](drift-endpoint-research.md).
