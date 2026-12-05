# Research: separate loading and unloading stiffness, plastic deformation and filament preload

Owner direction (2026-12-02): D-in and D-out need not coincide. The loading curve may include irreversible compression of plastic residue, followed by predominantly elastic response. Release can lose contact after less travel than the initial compression. Use D-out and the unloaded plateau as the contact estimator; differences from D-in are diagnostic, not alone a rejection. Compression decreases corrected DMS digits relative to the local unloaded reference; tension increases them. Normalize compressive load as idle minus corrected digits in a future implementation; never use its absolute value as a sign-independent substitute for this distinction. Preserve the independent sign-symmetric overload protections. Trapped filament may change effective stiffness. Disable all extruder holding torque during both scans, without disabling heaters or XYZ motors. This removes motor holding torque, not passive friction or filament tension. No increased load or hardware experiment authorized.

## Motor-off candidate

bbdbf2737fd746a5bf265a2188e20e53f8cbc1f4 drains existing motion and Advance before calling the existing all-E-motors disable operation in HBS and ZOS initialization, and rejects relative/manual and direct E requests while calibration owns the machine, including after a nested wait. Existing G0/G1 and M3912 scan admission remains. The disable path also resets E-coordinate ownership as it already does at scan termination. Existing mock HBS/ZOS replays assert motion drain before disabling and no E holding torque at negative probe moves. Exact full CI pending at this checkpoint; hardware torque release and absence of passive filament preload remain open. No sign change to the existing probe state machine.

## Isolated simulation

See [synthetic elastoplastic estimator](../../tools/scan-elastoplastic-curve.py), using the previous release-only estimator as reference. 12 scenario groups x 3456 deterministic cases x two methods = 82944 method trials. Not a complete scan or ADC timing model. Begin at a synthetic loaded reversal coordinate, with 1280 steps/mm, initial contact on a softer compressible layer (0 or 8 steps, 1/5 of D-in stiffness), loading stiffness 25.6/51.2/102.4 digits per step, D-out/D-in ratio 1/1.25/2, four fractional-step surfaces, both force polarities (positive is inversion sensitivity only), preloads -7000/0/+7000, 16 bounded-noise seeds. D-out root is independently computed by matching the reversal force, and can differ from both initial contact and the bare bed. Drift, creep, adhesion and load variants are synthetic. Initial load is not an allowed command force or evidence of safe travel; the model does not simulate the real loading trajectory or the motor-off effect.

Candidate uses two recent loaded samples rather than requiring three; a third, if available, is a line-residual check. A plateau must extend far enough that continued elastic slope would have caused a detectable change. The latest low reading estimates the final zero. Conditional interval derived from a linear secant with experimental E=10 digits per reading, rejects width over two steps. These are assumptions, not a calibrated uncertainty bound; finite noise quantization, curvature, creep, unknown friction and residual loading can invalidate them. Use single physical-step spacing when normalized compression <=350 digits, signed tensile rejection below -15 and bounded exit after five low or essentially flat readings. Larger withdrawal estimates use the observed slope and a model-based earliest root bound. Every actual future motion still requires settled fresh measurement, real motion/overload and travel guards. No early re-zero while touching.

| Case | Previous accepted / 3456 | New accepted / 3456 | New mean/max absolute error (um) | Previous/new mean readings per attempt |
|---|---:|---:|---:|---:|
| Clean, nominal 1000 digits | 3456 | 2850 | 0.0423 / 0.2661 | 8.90 / 11.28 |
| Compaction, 1000 | 3456 | 2850 | 0.0403 / 0.2279 | 8.96 / 11.34 |
| Compaction, 400 | 2976 | 2769 | 0.0421 / 0.2925 | 19.22 / 8.47 |
| Compaction, 200 | 1491 | 2760 | 0.0517 / 0.3076 | 59.17 / 6.75 |
| Compaction, 100 | 0 | 1395 | 0.0812 / 0.3192 | 100.00 / 5.98 |
| Compaction, +/-10 noise | 3456 | 2901 | 0.0856 / 0.6714 | 9.13 / 11.30 |
| Compaction, 10 digit drift | 3456 | 2784 | 0.0401 / 0.2666 | 8.99 / 11.35 |
| 30 digit drift | 0 | 0 | n/a | 100.00 / 11.64 |
| Adhesion: tensile 60 digits, 4 steps | 0 | 0 | n/a | 100.00 / 9.94 |
| Adhesion: tensile 60 digits, 1 step | 483 | 0 | n/a | 87.37 / 9.94 |

For these stationary-root fixtures all accepted intervals contained the model root. This is not a proof: one- and two-step creep shift the root during measurement and produce 2778/2886 and 2940/2940 interval misses respectively relative to the initial release root. Mean error relative to the final shifted root is 0.1844/0.3715 um; neither root necessarily equals the bare bed. The tested single-step adhesion region was rejected in all cases; narrow events between sample positions can remain unobserved. Earlier adaptive jumps near the root accepted some adhesion cases (66/3456 four-step and 384/3456 one-step), motivating consecutive single-step plateau observations despite throughput cost. These are counts, not measured hardware probabilities.

## Disposition

Do not replace the existing probe yet: low-load improvement and early rejection are useful, but higher load success drops and creep remains unobservable from a good linear fit alone. Explore time dependence using the existing fast/slow-settled reversal samples and same-position observations, with no unnecessary second descent or higher load. Consider actual acquisition-state-machine replay and finite missing-point handling before selecting a replacement. No permanent duplicate production implementation. Keep old precision/storage and all motion guards until justified independently. The motor-off change is independent of the estimator and needs exact CI and eventual printer acceptance. The previous scan code at 75fba8d0a6ea69ef52112a7b266225f8f4aec7ab / merge f43b6c411e7c4c782f92c36343b454a8867923b4 passed Canonical #1756, Native #192 and Supplemental #712. No production merge or flash.
