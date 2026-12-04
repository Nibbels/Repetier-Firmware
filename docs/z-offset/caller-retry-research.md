# Fine-floor qualification through the full scan callers (2026-12-03)

Continuation of [fine-floor research](fine-floor-research.md). Host-only experiment, no shipping changes.

## Reproduction and model

[scan-caller-retry.py](../../tools/scan-caller-retry.py) builds temporary instrumented copies of the existing canonical HBS and ZOS fixtures, using their original firmware extraction/compile paths. Real caller state machines and the shared ScanProbe/ScanPressure sources, simulated ADC, instantaneous guarded-move/homing mocks. This is not the actual ADS1100/TWI driver (the earlier point study covers that driver). HBS fixture homing now resets XY mock motor and planner coordinates during research scenarios to exercise the actual relative retry return. No changes to canonical fixtures or firmware. Veto uses the previous coarse-stop coordinate and **one configured fine increment**, not a universal fixed step count. The original force, travel, settling, motion and fault checks stay in place. The candidate invokes normal retry/abort when a fresh settled reading still does not indicate contact at the local floor. The force offset is -50 digits in free space, disappears immediately after the coarse stop, and either occurs once or is rearmed after each fresh baseline. Actual contact remains available farther below the false stop. The thermal injection is restricted to the already prepared mesh stage. Reference and candidate see the same injected disturbance mechanism, not the same physical time trace.

[Research run #17](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47079221807) at exact `a5a118a7f7edd38dc66ca7c2947a6d40775dff73` passed the full caller stage and all previous research sweeps. The 10-ms dispatch mock counts acquisition/settling/wait time, not physical homing or movement time. Reference's printed maxFine is a diagnostic sampled **before further fine step admission**, not a true deepest-position measurement; use the independently checked prior fine-floor study for that claim.

## Results

All quiet and one-shot cases finished with the original fixture's exact mesh / uniform Z-offset / thermal correction assertions. Every veto is observed before raw-cell or offset publication. On HBS the retry returns to the same XY using the existing lift and homing sequence; on ZOS it uses the existing 1-s wait, retreat, and fresh local baseline.

| Case | Reference ticks / ADC | Veto ticks / ADC | Additional homing |
|---|---:|---:|---:|
| HBS standard, one-shot, 9 cells | 4753 / 356 | 4816 / 357 | one Y + Z |
| HBS PLA thermal, one-shot | 128203 / 9834 | 128266 / 9835 | one Y + Z |
| ZOS standard, one-shot | 1759 / 136 | 1694 / 131 | none |
| ZOS physical profile (1280 steps/mm, 131072 digits/mm), one-shot | 1540 / 116 | 1004 / 74 | none |

HBS and thermal cost +630 simulated ms before physical homing motion; not a speed improvement in this challenge. ZOS standard saves 650 ms, physical profile saves 5360 ms (34.8% of full caller mock time). HBS quiet candidate 4181 ticks/311 starts; ZOS standard quiet 1343/104; ZOS physical quiet 750/55. No observed veto on quiet cases. On persistent disturbance, HBS reaches six vetoes (initial + five retries), terminates with StepDeltaOutOfRange, no prepared/saved mesh, 4191 ticks and 306 ADC starts. ZOS reaches 21 vetoes (initial + 20 retries), same terminal reason, no correction, 7217 ticks and 556 starts. No new retry budget.

## Disposition

Do not claim unconditional speed gain from the local point replay: the caller policy dominates the HBS result. Keep the candidate as research until full-grid and physical model qualification. The existing `releaseStartZ_` field already captures coarse stop and persists until the fine release begins; investigate reusing that instead of a separate firmware anchor. A same-XY recovery could avoid rehoming in the narrow case of a fresh valid lost-contact fine veto with unchanged coordinate ownership. It must restore an independently admitted unloaded position before re-zero; a stable force window alone is not proof of unloading. Do not retry a real sensor loss, overload, endstop failure or truncated move under this policy. No changes to physical limits, XY clearance, homing admission or production firmware. Compare complete HBS grid, fault cancellation and actual motion cost before choosing.
