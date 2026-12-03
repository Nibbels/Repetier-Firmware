# Joint approach/release interval research — 2026-12-03

Host-only research, not a production candidate. Continuation of [ambiguous contact stops](ambiguous-contact-stops.md), PR #127. No change to firmware, load/clearance limits, scan movement or ADC requests. No hardware experiment.

## Model

[scan-joint-contact.py](../../tools/scan-joint-contact.py) records position and conversion timing of already acquired settled ADC readings in each of four coarse/fine approach/release legs. Attempts are separated by a fresh baseline. Original classification and retry policies remain in charge. The estimator is a shadow classifier after the original completed point and successful retreat, not a replacement controller or mesh writer.

Exact integer arithmetic: 102400 interval units per Z step at 1280 steps/mm. For pairs in one monotone leg ordered by Z, D = 1000*(q_high-q_low) in millidigits. E = 22000 + 5*elapsed_ms bounds combined difference noise, drift and rounding, assuming +/-10 digit noise, +/-5 digits/s drift and two-digit rounding allowance. Penetration difference is bounded by max(0,D-E) and min(delta_Z*102400,4*(D+E)), assuming stiffness 25.6..102.4 digits/step. Intersect the resulting height constraints within each leg. Loading and unloading may have different slopes, but the joint intersection requires a common zero-force datum. These witnesses are directional, not statistically independent. Require finite interval, integer step midpoint with worst-case radius within tolerance, and completed settled retreat with Z above the upper bound. These are conditional mathematical bounds, not a physical guarantee.

Methods: release alone; joint intersection; both (positive load witness in each direction); repeat (both plus coarse and fine cycle witnesses); repeat_both (add positive fine loading and unloading witnesses); hull; play1/play3 (widen release bounds by a hypothetical +/-1 or +/-3 steps before intersecting in the approach datum). The latter are separate experiments, not combined with repeat.

## Actual-source host replay results

Exact tested research HEAD 490a11b7a097a9ca7fe8ff46f6456fbf159aba56, [branch-private run #4](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47005116299), success. Run verifies checked-out SHA; CSV artifact contains detailed policy/tolerance results. Earlier runs #1/#2 exposed the generic 60 s host watchdog in the false-pulse case before the normal travel limit terminated fine approach. Test-only finish-measure watchdog increased to finite 180 s in 232e084; no firmware guard relaxed. Runs #3 and #4 passed.

Matched +/-10-digit cohort: 1068 ambiguous initial stops, normal restart, 252 supported contacts, 136 originally completed points with retreat, peak modeled load 7360 digits. Mean across attempts including failures 8578 ms simulated, excluding physical movement; 52.19 conversions.

| Estimator | <=1 step (0.78125 um) | <=1 um | <=2 um | <=5 um |
|---|---:|---:|---:|---:|
| Original, actually within tolerance by plant oracle | 62 | 70 | 101 | 116 |
| Release only, accepted bound | 26 | 31 | 94 | 96 |
| Joint / both | 28 | 40 | 113 | 115 |
| Repeat / repeat_both | 28 | 40 | 91 | 91 |
| Hull | 0 | 1 | 75 | 77 |
| play1 | 2 | 10 | 107 | 115 |
| play3 | 0 | 6 | 95 | 115 |

All accepted interval estimates in this nominal cohort agree with the corresponding tolerance in the plant oracle. Original maximum error 18.84766 um; joint maximum accepted error at 2 um is 1.85547 um, repeat 1.26953 um. Counts are among the same 136 completed original points, not extra points recovered from controller rejection. Old actual accuracy and new acceptance are different measures. Repeat accepts only 91/1068 attempts at 2 um: insufficient availability for a real full mesh.

Grazing +/-10-digit cohort, 188 attempts each:

| Policy | Supported / original completed | Mean total simulated ms | Peak modeled digits incl. fine measurement | Joint <=2 um | Repeat <=2 um |
|---|---:|---:|---:|---:|---:|
| Stationary third read | 6 / 4 | 2372 | 32 | 4 | see CSV |
| Normal restart | 55 / 16 | 7429 | 7463 | 16 | 8 |
| Strongest prior + conditional read | 18 / 9 | 2805 | 525 | 9 | 6 |
| Strongest prior + capped fine restart | 22 / 14 | 4158 | 525 | 14 | 7 |

Peak load here includes subsequent fine measurement, unlike previous contact-only study. Timing does not imply real-world acceleration/travel timing.

## Adversarial stress cases

96 trials per disturbance and policy (retry and envelope-hold). No-contact case: no false acceptances. Persistent -50-digit free-space offset: 32 false completed points in each policy; pure joint accepts all 32 even at 1 um; both and repeat reject all. Offset vanishing after first withdrawal: 64 false completed points in each policy; both accepts 8 at 1 um and 24 at 2/5 um; repeat and repeat_both accept zero. A second physical contact cycle therefore carries useful information against a single transient offset, but a repeatable motion-correlated electrical/mechanical disturbance can still imitate the entire contact trajectory. This test is not a real-world probability estimate.

Relaxation (50 digits, 500 ms decay), reversal play (3 steps), adhesion (60 digits over 3 free steps), and lost ADC challenge: normal retry completed 21/19/19/0 original points; at 1 um the original had 11/19/19/0 bad heights, repeat accepted 2/0/0/0, none bad. Do not equate rejection with identifying the actual cause. Modeled reversal play can affect the next approach leg; merely widening the release datum does not solve all mechanical play.

## Synthetic directional datum shift

[scan-joint-root-shift.py](../../tools/scan-joint-root-shift.py): local experiment, 3072 deterministic traces for each of 7 directional datum shifts (21504 traces), varying phase, independent piecewise loading/unloading stiffness, noise and drift. Fixed commanded positions are synthetic, not a proposed probe movement. The known approach root is the oracle.

| Release datum shift (steps) | both <=1 um accepted / bad | play1 <=1 um accepted / bad |
|---|---:|---:|
| 0 | 2591 / 0 | 1397 / 0 |
| +0.5 | 2076 / 7 | 1095 / 0 |
| +1 | 1280 / 125 | 1053 / 0 |
| +3 | 1070 / 677 | 1036 / 8 |

At +1 step, both accepts 2663 at 2 um, 190 wrong; play1 accepts 2990, zero wrong. At +3 steps, play3 accepts 682 at 1 um and 2932 at 2 um, zero wrong in this model. An unknown directional shift invalidates a common-root intersection even when nonempty. If the true approach interval is valid and release datum uncertainty is actually bounded, intersecting with the widened release interval is conservative. Neither bound has been measured on the printer. For physical inference, a bounded shift and repeat witnesses must be challenged together; a narrow intersection alone is insufficient.

## Decision and handover

Evidence only. Do not add a universal deep restart, remove travel/load protection, or replace the production fine release with this estimator. Investigate how to improve information per already-required conversion and recover genuinely premature stops without increasing peak compression. In particular evaluate bounded approach increments near the predicted next surface, coarse and fine witness consistency with an independently justified datum uncertainty, and early rejection of a lost-contact fine approach. A repeatable contact-like disturbance remains unidentifiable without extra information.

Compare complete mesh yield, scan time including failures, interpolation error, and clearance using full-grid host replay before considering firmware. Only publish after successful retreat; no XY clearance reduction follows from this shadow estimate. Keep pressure statistics in existing sensor owner where appropriate, geometry and motion decisions in scan owner. Branch-private workflow is temporary research infrastructure, to be removed or deliberately integrated only after qualification. Canonical/native/supplemental PR checks remain separate.
