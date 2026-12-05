# Held-out spatial stiffness: repeated 10×10 geometry study

**Status:** Offline independent synthetic model, **not** a source-linked HBS replay or a calibrated bed measurement. All 4 × 6 × 100 = 2400 spatial point evaluations were compared under the same underlying physical input between variants A/B/C/D. The actual simulated traces use the same point-level synthetic response and candidates as [POINT_SELECTION_RESULTS.md](POINT_SELECTION_RESULTS.md). The true geometry is **flat at every node**; effective stiffness rises smoothly from 24 to 131 digits/µm across the grid and nonlinear onset width varies spatially.

6 independent repeat runs per family, 100 nodes each, 24 observation positions per node; Gaussian noise sigma 8 digits. Absolute error uses uncentered contact estimate. Mesh-shape RMS and PTV first remove **one scan-wide mean** from each 100-node map (a single global Z-offset is acceptable); each point's repeatability PTV is max minus min over the 6 runs. No synthetic measurement was substituted for a real printer calibration.

| Family | Estimator | Median mesh-shape RMS µm | Median mesh-shape PTV µm | Point repeat P95 PTV µm | Median absolute Z error µm |
|---|---|---:|---:|---:|---:|
| Linear | A | 0.077 | 0.475 | 0.378 | 0.045 |
| Linear | B | 0.087 | 0.604 | 0.407 | 0.049 |
| Linear | C | 0.097 | 0.593 | 0.470 | 0.056 |
| Linear | D | 0.131 | 0.862 | 0.608 | 0.070 |
| Mixed onset curvature, 1–8 µm | A | 1.048 | 4.126 | 0.582 | 3.804 |
| Mixed onset curvature, 1–8 µm | B | 1.149 | 4.460 | 0.525 | 4.054 |
| Mixed onset curvature, 1–8 µm | C | 1.235 | 4.512 | 0.891 | 4.212 |
| Mixed onset curvature, 1–8 µm | D | 1.326 | 4.742 | 1.897 | 4.238 |
| High onset curvature, 6–8 µm | A | 0.207 | 1.479 | 0.554 | 4.887 |
| High onset curvature, 6–8 µm | B | 0.201 | 0.885 | 0.508 | 5.334 |
| High onset curvature, 6–8 µm | C | 0.118 | 0.687 | 0.497 | 5.500 |
| High onset curvature, 6–8 µm | D | 0.063 | 0.635 | 0.297 | 5.500 |
| Depth-dependent softening | A | 0.387 | 1.692 | 0.468 | 1.474 |
| Depth-dependent softening | B | 0.450 | 1.786 | 0.487 | 1.442 |
| Depth-dependent softening | C | 0.476 | 1.723 | 0.439 | 1.281 |
| Depth-dependent softening | D | 0.419 | 1.373 | 0.448 | 0.843 |

**Core finding:** Under narrowly uniform high curvature, trimming produces a flatter mesh despite larger common Z error (D: shape RMS 0.063 versus A: 0.207 µm). Yet when the contact curvature itself varies spatially—an especially important and plausible scenario with mixed build-surface composition—D worsens the mesh shape (1.326 versus 1.048 µm) and repeats (1.897 versus 0.582 µm P95 point PTV). On a genuinely linear surface A is strongest. Thus a global trimming rule is **not justified** by this corpus. There is no contradiction: a stable systematic bias can cancel in a whole mesh only when the surface mechanics are spatially consistent.

**Decision:** keep shipping A unchanged. Before contemplating adaptive loaded-point trimming, test under measured spatial variation and use a criterion that detects curvature with enough geometric span and independent error evidence. Do not select solely on full-fit SSE or nominal slope: model bias and repeatability matter. An adaptive switch would add complexity, resource and safety proof burden and may be unnecessary.

**Limits:** These are ordinary double-precision, offline, fixed-grid experiments; no actual HBS caller behavior, ADC integration/timestamps, motion finite limits, recovery, AVR float rounding, fitted response under hysteresis or full print compensation. All simulated peak loads are below 8000 digits for the selected 24-position trace. The held-out 10×10 geometry is not evidence that the actual printer matches the assumed distributions.
