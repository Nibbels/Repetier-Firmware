# Follow-up: replace weak contact points with strong samples

2026-12-05; independent offline simulation. No production changes or linked AVR qualification. Reproduction package SHA256 `4436e97b911eb9253ad132f56488ebc33684fc25962577e50d414e602f31a825`, Python script SHA256 `d1967c2a23b619acf934ce0ccd1fa2c24e5f726dfb7dd8cac8f449cff82523eb`. The package (study.py, README.md, summary.json, all 22,400 record rows) was generated as a conversation artifact `zscan-measurement-redistribution.zip`.

**Question:** If the weakest 1–2 loaded transition measurements are removed, can we recover their lost information by measuring 1–2 additional stronger-loaded points, with or without a longer compression path?

**Paired fixed-geometry corpus:** 5 stiffnesses × 5 onset curvature widths × 4 noise levels × 2 compression-softening variants × 16 seeds = **3200** synthetic curves per variant. Each variant is a positive-slope hinge fitted to all of its measured coordinates, with identical coordinate-keyed noise on unchanged points. Baseline 24 spatial positions across -17.5..+40 µm, 2.5 µm apart; weak loaded coordinates at +2.5 / +5 µm. Replacement samples at +26.25 / +33.75 µm retain 24 points, unique physical Z and **unchanged maximum compression**. Deeper samples at +42.5 / +45 µm also retain 24 but raise peak compression. **All modeled peaks < 8000 digits**. This is a reduced Python double-precision least-squares estimator with a 0.125 µm candidate grid, **not** the exact C++ source, ADC aperture, full caller, or an observed hardware distribution.

| Variant | Median / P95 / mean absolute error (µm) | Better / worse / unchanged vs baseline | Peak modeled digits |
|---|---|---|---:|
| Original 24 | 1.250 / 5.875 / 2.039 | — | 5243 |
| Drop 1 | 1.375 / 5.875 / 2.058 | 788 / 1172 / 1240 | 5243 |
| **Replace 1** | **1.375 / 5.875 / 2.058** | **792 / 1190 / 1218** | **5243** |
| Drop 2 | 1.375 / 5.750 / 2.102 | 765 / 1792 / 643 | 5243 |
| **Replace 2** | **1.375 / 5.750 / 2.103** | **775 / 1770 / 655** | **5243** |
| Extend +1 | 1.375 / 6.000 / 2.082 | 612 / 1308 / 1280 | 5571 |
| Extend +2 | 1.500 / 5.875 / 2.181 | 622 / 1652 / 926 | 5898 |

At least on this synthetic family, replacing weak samples is **not generally better** than retaining them; deeper sampling is less accurate and demands higher force. The first-contact transition points constrain the kink itself even when noisy, so extra strong-line points cannot always replace their geometric information. In the strictly linear/no-softening subset the p95 error is 0.375 µm for original, 0.381 for replace1, 0.375 for replace2; high noise and nonlinear onset change the outcome.

Critical limitation: Actual `ProbeTrace.append` requires strictly increasing physical Z and holds **maximum 24 points**; the old points cannot be replaced with stationary repeated readings at identical Z, and sampling another point during release has a settling/ADC cost. The C++ fitter has additional boundary/refusal/ambiguity rules absent from the model. The replay would also need to preserve raw-overload checks, release and clearance measurements, min 3 loaded / 2 free, monotone withdrawal and the complete 60s trace expiry.

**Current decision:** No unconditional point deletion and no deeper approach. A more promising next experiment is adding—not replacing—strong samples **inside the existing load envelope**, preserving all weak samples; that requires >24 capacity and a linked SRAM/stack/fit-time review before production acceptance. The independent evidence does not establish that it would improve performance.

Original point-selection comparison: [POINT_SELECTION_RESULTS.md](POINT_SELECTION_RESULTS.md).
