# Research: actual-source signed unloading plateau candidate

**Rejected as a firmware replacement for now.** Test-only transformation in [scan-plateau-replay.py](../../tools/scan-plateau-replay.py); uses the same deterministic ADC/probe fixture as [drift-point-replay](drift-point-replay.md). No production source changes. The local equivalent wrapper ran actual acquisition and probe state machines with the first-approach publication-age fix and the existing motion/overload/travel guards. The committed diagnostic runner reuses the canonical fixture instead of duplicating its mock; exact reproduction now completed in the [contact and traverse study](scan-contact-and-traverse.md#replay-result-and-implementation-decision). No hardware run or measured physical tolerance.

Candidate replaces coarse release + fine reapproach + fine release with a single unloading trace. Correct sign: corrected digits increase as compressive contact unloads. A strong positive difference >15 digits demonstrates an apparent force change; two consecutive one-step intervals with difference <=10 digits and no difference below -15 confirm an apparent plateau. The last strong interval must span one physical step. Report its end position as measured integer Z; do not claim a mechanical bound from this test. Fail a weak/flat trace after four steps with no strong witness. Both variants retain existing coarse-release travel checks and independent overload guards. Conservative step selection uses (load-300)/160 clamped 1..16; adaptive uses (load-180)/recentSlope clamped 1..32, with initial slope 115 digits/step and observed slope rounded upward from (delta+12)/distance. No changed approach request or protection threshold. These candidate arithmetic constants are experimental, not measured stiffness or noise limits.

## Integer-position, noiseless actual-source local comparison

48 cases per rate and caller, same geometry and ADC intervals as the baseline drift replay. Accepted error was exactly zero steps for each tested adaptive result. These are attempts, not full scan acceptance.

| Drift digits/s | HBS reference successful | HBS adaptive successful | ZOS reference successful | ZOS adaptive successful |
|---:|---:|---:|---:|---:|
| -20 | 0 | 4 | 0 | 24 |
| -10 | 0 | 16 | 5 | 44 |
| -5 | 0 | 28 | 38 | 48 |
| -2 | 1 | 48 | 48 | 48 |
| -1 | 24 | 48 | 48 | 48 |
| 0 | 48 | 48 | 48 | 48 |
| 1 | 22 | 48 | 48 | 48 |
| 2 | 0 | 48 | 48 | 48 |
| 5 | 0 | 28 | 45 | 48 |
| 10 | 0 | 16 | 10 | 44 |
| 20 | 0 | 0 | 4 | 24 |

At zero drift mean HBS accepted time: current 5462 ms, conservative candidate 9246 ms, adaptive candidate 5744 ms. This is a simulated point time, not measured printer time. Adaptive withdrawal recovers almost all of the conservative candidate's cost but does not yet beat the current nominal case. High drift failures include false early contact before the physical surface; a plateau alone is not contact.

## Fractional positions and bounded noise

Use 1/8,3/8,5/8,7/8 step surface phases, LCG noise, three stiffnesses, two ADC times, two initial clearances, eight seeds, HBS. 384 cases per row. Adaptive candidate:

| Noise | Drift digits/s | Accepted/384 | Max accepted error steps | Accepted error >1 step |
|---:|---:|---:|---:|---:|
| 0 | -2 / 0 / +2 | 384 each | .625 | 0 |
| 5 | -5 | 216 | .875 | 0 |
| 5 | -2 | 372 | .875 | 0 |
| 5 | 0 | 384 | .875 | 0 |
| 5 | +2 | 324 | .875 | 0 |
| 5 | +5 | 180 | .875 | 0 |
| 10 | -5 | 89 | 1.625 | 7 |
| 10 | -2 | 120 | 1.875 | 10 |
| 10 | 0 | 170 | 1.875 | 10 |
| 10 | +2 | 244 | 805.875 | 35 |
| 10 | +5 | 205 | 805.875 | 36 |

The extreme error is a false contact at clearance, with a noise change mistaken for a significant unloading force change. This is an unacceptable counterexample. Simply increasing the strong threshold does not solve the issue: a separate 960-case sweep at each noise level and thresholds 22/24/26/30, plateau tolerances 10/16/20, negative limit 24 found missed loaded transitions and some larger height errors even at +/-5 noise (e.g. strong24/flat10: 720 accepted, 58 over one step, max 4.375). At +/-10, strong24/flat10: 456 accepted, 47 over one step, max 2.625. No variant is selected.

## Next candidate

Require genuine displacement-correlated evidence beyond the noise/drift envelope, not merely one large adjacent difference. Preserve signed force and D-out ownership, investigate a bounded accumulated change across multiple release samples with a local plateau confirmation and reject ambiguous low-load traces. Consider slope/residual evaluation in PressureMeasurement only as needed by a real consumer; no permanent second history or general filter framework. The point probe owns actual Z and any geometric contact estimate. The current released-by-band implementation remains the production candidate on this research branch until a replacement is qualified. Do not relax independent protection, perform an intentional higher load or printer experiment, or add an automatic E drift regulator. Preserve this failed candidate so the threshold sweep is not repeated blindly.
