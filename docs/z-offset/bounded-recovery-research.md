# Bounded coarse restart — local search windows (2026-12-03)

Continuation of [joint height intervals](joint-contact-interval-research.md) on update/zscan. Host-only; no production implementation selected.

## Method

[scan-bounded-recovery.py](../../tools/scan-bounded-recovery.py) extracts the actual ScanProbe and StrainGauge paths and injects a research-only local request cap into the previously tested one-retry classification fixture. A failed initial contact confirmation returns to the known initial clear Z and consumes the existing retry budget; fresh settled zero and original ordinary contact, overload, endstop/travel, ADC and move admission remain. The previous stop is not a trusted height. On retry, land at previous stop + lookback, reduce requested coarse descent to the tested cap, land at the old stop and never request below old stop - window. A contact stop always terminates descent; do not continue on a rejected witness. The normal fine sequence is unchanged, so the search floor is **not** a cap on all subsequent fine movement. An independent shadow interval classifier scores completed, settled points; no mesh cells are written here.

Seven (cap, lookback, window) combinations in physical fixture steps: (4,80,20), (8,80,20), (8,80,80), (16,80,80), (16,160,160), (16,32768,160), (32,80,160), versus normal restart, strongest-prior hold and existing fine-capped restart. 1280 steps/mm: 16 steps = 12.5 um; 80 steps = 62.5 um. The previous stop determines only a request boundary, never authorizes a larger move or lateral clearance.

[Research run #9](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47006806428) succeeded at exact head `7a5ab52b122a7975a0657dc5ab2a8d7763bbd12c`, including existing joint-contact and root-shift sweeps. All 10 policies on 1755 ambiguous matched/grazing attempts (444+1068+55+188) and 864 stress cases (9*96); 26190 evaluated policy trials, plus reference classification runs. Timing includes failed attempts and existing settled retreat, mock Z moves are instantaneous; no physical elapsed-time claim.

## Results

Matched +/-10-digit cohort, 1068 ambiguous initial stops (all initial stops free in this model):

| Policy | Supported contacts | Completed | Repeat witness <=2 um | Mean simulated ms (all attempts) | Peak compression digits |
|---|---:|---:|---:|---:|---:|
| Uncapped normal retry | 252 | 136 | 91 | 8578 | 7360 |
| Strongest prior + conditional stationary read | 0 | 0 | 0 | 2923 | 0 |
| Old fine-capped retry | 0 | 0 | 0 | 4717 | 0 |
| Cap 4, local 80, window 20 | 0 | 0 | 0 | 5198 | 0 |
| Cap 8, local 80, window 80 | 0 | 0 | 0 | 5187 | 0 |
| Cap 16, local 80, window 80 | 84 | 78 | 60 | 5425 | 1216 |
| Cap 16, local 160, window 160 | 36 | 24 | 0 | 5532 | 1216 |
| Cap 16, entire descent, window 160 | 0 | 0 | 0 | 5198 | 0 |
| Cap 32, local 80, window 160 | 96 | 73 | 35 | 5811 | 2855 |

The cap16/local80/window80 candidate has 83.5% lower observed peak and 36.8% lower mean attempt duration than normal retry, but only 60 vs 91 repeat-qualified points. Mean ADC starts 33.65 vs 52.19. Time per repeat-qualified point estimated across this failed-attempt cohort: 96.6 s versus 100.7 s (simulated total / qualifying count), not complete grid time. More importantly, absolute yield is poor: 5.62% vs 8.52%. Not a shipping selection. The wider window at the same cap performed worse, and fine stepping throughout the retry found none. Conversion count/time and random noise phase interact; no monotonic guarantee from these parameters.

At +/-5 noise in the matched cohort (444 cases), old fine-capped retry gave 15 repeat-qualified points with peak 397 digits; cap16/local80/window80 gave only 6 with peak 1524. Grazing +/-10 (188 cases), cap16/local80/window80 yielded 8 repeat-qualified points vs 8 normal retry, 6 strongest-prior hold and 7 old fine-capped; peak 525 vs 7463, 525 and 525, respectively. All accepted joint/repeat nominal estimates were within selected tolerance. Do not select one cap based only on the matched +/-10 result.

## Faults and limitations

All 96 lost-conversion attempts per policy faulted with no completed height. Zero acceptance in no-contact and correlated bounded-noise challenges. The persistent and withdrawal-synchronous free-space pulses triggered false contacts before retry was considered; all ten policies showed the previous 32/64 false completed points respectively. Pure joint interval still falsely accepted 32/24 at 2 um; repeat witness accepted zero in each. Initial already-supported stop is unchanged; in physical perturbation challenges the maximum simulated compression can still reach 7488 digits irrespective of retry cap. Cap16/local80/window80 admitted one repeat-qualified backlash case (error <=2 um), and none in relaxation/adhesion. This is not a safety guarantee or real-world probability. The extra_z_steps column is the predecessor fixture's round-trip retry travel proxy (2*(origin - stop)), not a total motor path count.

## Decision / next

Retain the existing firmware and this result as reproducible research. The bounded cap is promising only as a **request limit** when a predicted surface is sufficiently local; it cannot resolve the false contact mechanism. First quantify the fine-phase descent after a false coarse contact and try an early **abort/retry** gate (not an extra descent allowance) before the old broad travel limit. Then consider a model-conditioned local zero or drift bound only at proven unloaded Z. A narrow estimated height interval is not a substitute for bounded physical compliance, backlash, overload response or safe traverse. Full-grid HBS and ZOS physical acceptance remain open. No production merge or flash.
