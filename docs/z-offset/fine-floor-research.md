# Fine reapproach: early lost-contact retry boundary (2026-12-03)

Continuation of [bounded coarse recovery](bounded-recovery-research.md). Host-only; no production change.

## Test

[scan-fine-floor.py](../../tools/scan-fine-floor.py) injects a host-only veto in the actual ScanProbe::approach path after its ordinary contact check, independent overload/travel checks and approachStepBudget. Record the executed coarse-stop Z; limit fine descent to coarse-stop Z minus a tested allowance (0, 5, 20, 40 steps). The existing contact decision at the boundary still wins; without it, request the normal StepDeltaOutOfRange retry/abort and no more negative step. Clip the final request to the floor, never extend it. Reset the anchor on the next coarse stop. No new contact threshold, extra descent authorization or persistent firmware state. The original controller and the two earlier classification policies are otherwise unchanged; no production motion is run. The point fixture ends at the early retry request; it does not execute the caller's next attempt.

[Research run #12](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47007403025), exact `83ae5a9cba1b624a9f4152fc039a22089e7a3169`, all steps succeeded including previous three research sweeps. 3264 nominal traces (complete +/-10 matched/grazing matrices, seed-zero quiet and +/-5 subsets), 864 stress traces (9*96), two classification policies times five allowance choices, 41280 policy trials. Compare coarse outcomes exactly against same-case unrestricted trace; assert no observed fine position below cap and no completed/published point after early veto. These are command-coordinate model checks, not physical nozzle-position measurements.

## Results

No-change at 5, 20 and 40 steps across both policies and all 3264 nominal traces: same aggregate completed points, height error, accepted repeat-witness counts, timing and conversion counts. Zero allowance lost two good grazing +/-10 cases with conditional stationary confirmation, plus valid backlash case; reject zero. At 1280 steps/mm, five steps are 3.90625 um, the existing nominal fine request size in this fixture.

With a deliberate -50 digit free-space offset that disappears on first withdrawal (96 cases per policy; both policies produce identical results):

| Extra fine steps below coarse stop | False completed points (old height) | Early vetoes | Mean simulated ms | Worst ms | Max extra fine steps | Mean ADC starts |
|---|---:|---:|---:|---:|---:|---:|
| Unrestricted | 64 | 0 | 13914 | 65711 | 1240 | 108.50 |
| 0 | 32 | 56 | 4347 | 27524 | 0 | 34.33 |
| 5 | 32 | 56 | 4497 | 27524 | 5 | 35.50 |
| 20 | 48 | 24 | 7744 | 27524 | 20 | 60.67 |
| 40 | 56 | 16 | 8044 | 27524 | 40 | 63.00 |

No true contact existed in these pulse traces. Five-step cap reduced average simulated attempt duration by 67.7%, observed additional fine descent from 968.75 um to 3.90625 um, and eliminated 32 false completions; it is **not** a contact validator. Pure joint estimates at 2 um still falsely accepted 24 in every allowance; repeat-witness accepted none. Persistent free-space offset still produced 32 false completed points, not corrected by this veto. Lost ADC: 96/96 per policy/allowance terminal fault, no completed point. Peak compression in real-contact stress cases unchanged at up to 7488 digits in this model; the early cap addresses fine overshoot after apparent lost contact, not coarse loading.

## Disposition / next experiment

Five-step allowance is the smallest positive tested allowance with no nominal aggregate penalty and the best observed false-pulse reduction among the positive caps. Keep as a test candidate only; the fixed step count is specific to this fixture, not automatically a board-independent physical allowance. Do not select until the actual shared HBS, ZOS and thermal callers and their normal/failed retry flows are tested. HBS currently consumes point retries with Y/Z homing and return to XY (HeatBedScan::tick, retryHomeY, retryHomeZ, retryReturnToPoint); ZOS consumes a retry via retryProbe and a wait/retreat/reprepare path. Neither caller path is priced by this point fixture. A later full-grid replay should assert no raw-cell write on early veto and no unsafe XY/rehome after failure; include bounded retries, no stale reference, both polarities and all four supported board settings. Thermal offset and operator ZOS acceptance must not silently change. A second contact-like force pulse, backlash and drift can still confuse the shared sensor. Separate predicted-surface request caps based on validated neighboring points from any traverse clearance decision. No firmware merge to ai-firmware-review, no physical qualification, no flash.
