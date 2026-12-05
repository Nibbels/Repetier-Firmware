# Two-stage crosspoint-guided fit: 20,320 independent paired traces

Date 2026-12-05. **Decision: select A, the existing all-point hinge fit unchanged.** This is an independent Python/NumPy double-precision mathematical study, **not** a compiled AVR or source-linked scan/ADC/whole-HBS replay. No production modification or merge is requested.

The first stage uses all 24 points, comparing interior plateau/loaded-line intersections with constrained fixed-knots under full-trace SSE and constant/affine competitors, patterned on `Repetier/PressureMeasurement.h` `ProbeTrace::advanceFit`. In stage two, recompute the free plateau and loaded line independently with the selected near-crosspoint samples removed; intersect both new lines. Require at least 2 remaining free and 3 loaded, loaded Z span >=5 µm, positive slope, and new intersection within the observed free-to-loaded support. Failure is **recorded**, not silently converted to an A success.

Variants: A = preserve initial all-point result; B = discard first loaded point; C = discard one point on each side; D = discard first two loaded; E = discard two spatially nearest irrespective of side; F = discard single spatially nearest irrespective of side. No extra Z motion, pressure or ADC samples. Input Z = -17.5..40 µm at 2.5 µm increments; true metal contact Z=0, 24 points. Five disturbance families: clean, localized transition noise, simulated pre-metal filament contact, transition force bump, adhesive tail. Each family varies effective stiffness, curved first-contact zone, readout noise, depth-related softening and random seeds. All modeled peaks <8000 digits from zero baseline. Mechanical or force safety of printer is **not** established by synthetic peaks.

Training = 5 stiffness × 5 onset widths × 4 noise levels × 2 softening variants × 16 seeds × 5 cases = **16000 paired traces**. Independently parametrized holdout = 4 stiffness × 3 widths × 3 noise levels × 3 softening variants × 8 disjoint seeds × 5 cases = **4320 paired traces**. Total 20320 traces × 6 variants = **121920 candidate results**.

| Variant | Train ready/16000 | Train median/p95 abs contact error µm | Holdout ready/4320 | Holdout median/p95 abs contact error µm | Holdout improved/worsened vs A |
|---|---:|---:|---:|---:|---:|
| A, all points | 16000 | 1.356 / 6.024 | 4320 | 1.641 / 5.479 | baseline |
| B, remove first loaded | 15434 | 1.482 / 6.468 | 4240 | 1.792 / 5.778 | 984 / 3256 |
| C, one each side | 15961 | 1.495 / 6.317 | 4320 | 1.693 / 5.594 | 1110 / 3210 |
| D, first two loaded | 14582 | 1.700 / 6.809 | 4230 | 1.986 / 5.888 | 854 / 3376 |
| E, two nearest | 15966 | 1.495 / 6.311 | 4320 | 1.690 / 5.594 | 1132 / 3188 |
| F, one nearest | 15882 | 1.444 / 5.866 | 4312 | 1.758 / 5.331 | 1880 / 2432 |

The p95 is over accepted samples **only**; total rejection counts are independent. In certain dirty-nozzle cases F's local geometric error improved, but it increased median/mean and/or refusal on the aggregate holdout; no universal gain. Main interpretation: the noisy original first-crosspoint estimate determines which observations are removed, and some removed observations anchor the contact location; extrapolation from stronger-force points increases bias on curved contact-onset regimes. High force alone does not guarantee metal rather than filament contact.

**Selected disposition:** no unconditional second fit, no extra runtime state/stack/Flash, and no new deeper compression. Need physical clean/dirty nozzle DMS traces with independently established true metal contact, actual source-linked C++ float replay, ADC timestamp and safety checks, all four AVR builds, before later considering residual-robust or quality-weighted fitting. Keep Task0032 sole owner of `ai-firmware-review`.

The complete deterministic generator and the raw 121920-row CSV + JSON summary were produced in a separate conversation artifact named `zscan-two-pass-study.zip`; SHA-256: generator `87e253d6b6cd241d858e679b7e4dbe24018ed25311c23a7c6859274b6aaa06a3`, JSON `0dcc2bec656ef81d76ceda099c57ea7a05433ccf789a4c4538a0a58893bf7810`. These hashes identify precisely the local model version. The GitHub archive contains the compact decision; raw data are not stored in Git due to volume.
