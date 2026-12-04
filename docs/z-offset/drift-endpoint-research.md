# Research: drift correction using the before/after unloaded windows

Reproduce with [scan-drift-endpoints.py](../../tools/scan-drift-endpoints.py). Source locally executed, Git blob a29baa4654ad8ee2bcb5283f9a3fccb74bda4cdb. 11 cases x 3456 traces x four estimators = 152064 evaluations. Synthetic comparison on identical traces, no firmware motion or ADC timing qualification. Model uses 1280 steps/mm, slopes 25.6/51.2/102.4 digits per step, four substep contact phases, initial compression nominal 200/400/1000 digits, corrected preloads +/-7000 or 0, release spacing one or two steps, 125/157.5/190 ms sample intervals and 16 deterministic noise seeds. The fixture generates a fixed trajectory from known geometry solely to isolate estimation; a real controller cannot know its release position in advance. Three-sample pre/post windows use mean sample timestamps. Correct sign: compression lowers corrected digits. The post window is ideally free, except the deliberately invalid case. No independent absolute overload or motion safety claim.

Compare using initial baseline, final baseline, linear interpolation, and interpolation limited to <=25-digit difference between endpoint means (experimental threshold). Last two release positions must be in +/-20 digit zero band, reject tension below -20, fit last two/three loaded observations above 30; residual <=20 and root bracket. No force or travel changes proposed.

| Case | Initial accepted / mean error um | Final accepted / mean error um | Interpolation accepted / mean error um | Bounded accepted |
|---|---:|---:|---:|---:|
| Stationary +/-5 noise | 3408 / .0791 | 3408 / .0827 | 3408 / .0802 | 3408 |
| Linear +15 | 3402 / .1696 | 3408 / .1052 | 3408 / .0793 | 3408 |
| Linear -15 | 3390 / .1950 | 3387 / .1130 | 3408 / .0802 | 3408 |
| Linear +40 | 12 / .1120 | 3369 / .2060 | 3408 / .0802 | 0 |
| Linear -40 | 21 / .1649 | 3243 / .2295 | 3408 / .0806 | 0 |
| Linear +40, +/-10 noise | 84 / .1551 | 3060 / .2419 | 3408 / .1638 | 0 |
| Exponential +40 | 0 / n/a | 3408 / .0820 | 3354 / .2019 | 0 |
| Step +40 | 0 / n/a | 3048 / .3270 | 2837 / .3314 | 0 |
| One-step creep | 3342 / .5163 | 3336 / .5246 | 3339 / .5223 | 3339 |
| Invalid post window: 40 digits residual force | 3408 / .0791 | 0 / n/a | 0 / n/a | 0 |
| Tensile adhesion -60 over two steps | 0 / n/a | 0 / n/a | 0 / n/a | 0 |

All counts denominator 3456. Error measured against stationary initial contact, even for changing root. Interpolation max error at linear +/-15: .4500/.4863 um, no accepted error beyond one step. At step +40: max 1.4566 um, 266 accepted beyond one step. At creep1: max 1.0979 um, 222 accepted beyond one step even with bounded interpolation. The bound is not sufficient to guarantee accuracy: a step smaller than the threshold or creep can still be accepted. A good fit is not a mechanical proof. Endpoint difference can be large because of genuine additive drift, invalid unloading or sensor/filament events. A final baseline can outperform interpolation for early exponential drift. The post-reference must not replace the independently frozen pre-contact safety reference; numerical correction is retrospective only. Do not select automatic drift compensation solely from endpoints. Next compare multiple estimates and use pre/post disagreement as diagnostic/uncertainty; test smaller jumps and altered creep. Consider exact firmware acquisition timestamps and where a measurement can be committed after retreat, with bounded retries and no changes to motion protections. See [filament direction](filament-coupling-and-drift.md).

Owner question on sensor slope (2026-12-03): StrainGauge already exposes eight raw samples, each with conversion start/read timestamp and sequence, via history(age,sample), but no slope API. A requested time slope (digits/s) and a spatial probe stiffness (digits/mm) are distinct. Prefer a foreground on-demand fit in PressureMeasurement without extra history storage; see the [current ownership decision](filament-coupling-and-drift.md#dms-signal-evaluation-ownership-owner-direction-2026-12-03). Timestamped sample validity, uninterrupted acquisition, bounded age, minimum span, rollover, zeroing changes, and stationary motion context must be checked. Raw digits avoid interpreting a changed global tare as physical drift. A fit residual/spread can help distinguish a smooth trend from a discontinuity; the caller must own movement/settling context and correlate actual Z positions separately. Do not add a per-conversion or ISR computation, or assume a temporal slope identifies filament.
