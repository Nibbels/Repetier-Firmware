# A/B/C/D slope-point exclusion: completed offline stress corpus

2026-12-05. **No production modifications; no source-linked AVR replay**. The baseline fitter follows the selected ProbeTrace's interior plateau/loaded-suffix regressions, constrained boundary candidates, full-trace SSE and constant/affine competitors in an independent Python double-precision approximation. Candidate alternatives change only which loaded suffix points estimate the slope. The purpose is to **reject/accept the selection hypothesis**, not to claim exact equivalence with the AVR float source.

## Frozen variants

- **A:** All loaded suffix coordinates, selected baseline.
- **B:** Exclude the shallowest one loaded coordinate when computing the line slope.
- **C:** Exclude the shallowest two loaded coordinates when computing slope.
- **D:** Use the more strongly loaded part (at least 28% of the observed excursion above the low-force plateau).
- All versions score fit candidates against **all 24 raw trace coordinates**, retain the full-trace constant/affine competitors and require 2 free / 3 loaded coordinates. Source-style fixed-knot boundary candidates are retained, so even B–D can choose an all-point boundary optimum; trimmed variants here are **exploratory estimators**, not arbitrary production drop-ins.

## Synthetic test design

4800 independent 24-position traces at Z=(-22 ... +35.5) µm, step 2.5 µm, with **true geometric contact Z=0**. 5 stiffness values 24, 45, 70, 100, 131.072 digits/µm; contact-onset curvature widths 0/0.4/1.5/4/8 µm; Gaussian noise standard deviations 0/2/8/25 digits; optional depth-related stiffness softening 0 or 0.4; 24 deterministic seeds per case. The nonlinear onset law is `F = k·(d − w·(1−exp(−d/w)))` for `d=max(0,z)`, with optional softening `d ← d/(1+0.4·d/100)`. **All peak input forces were below 4704 modeled digits**, below both existing relative and absolute readout guards in this modeled zero-baseline corpus. No ADC sampling/timing, recovery, AVR float rounding, hysteresis or full mesh are simulated.

## Result: same-case comparison

| Group | N traces | A median / p95 absolute Z error | B median / p95 | C median / p95 | D median / p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| All | 4800 | 1.224 / 5.176 µm | 1.331 / 5.500 µm | 1.440 / 5.500 µm | 1.614 / 5.500 µm |
| Perfectly linear contact, no softening | 480 | 0.022 / 0.419 µm | 0.022 / 0.500 µm | 0.025 / 0.500 µm | 0.034 / 0.500 µm |
| Curved onset >=1.5 µm, no softening | 1440 | 3.522 / 5.865 µm | 3.731 / 5.500 µm | 3.860 / 5.500 µm | 3.926 / 5.500 µm |
| Depth-dependent softening | 2400 | 0.805 / 4.634 µm | 1.053 / 5.005 µm | 1.310 / 5.263 µm | 2.000 / 5.500 µm |
| Weak effective stiffness <=45 digits/µm | 1920 | 1.271 / 5.176 µm | 1.356 / 5.500 µm | 1.452 / 5.500 µm | 1.612 / 5.500 µm |

Each candidate classified **4800/4800 as fit-ready** under the simplified oracle. This is **not a real probe success rate**: the input grid is synthetic and fixed, not a sensor+step-executor simulation; absence of failure is only a property of this selected corpus.

Comparing exact identical inputs, B produced smaller absolute error on 851 traces and larger on 3800 (149 equal); C: 906 better, 3745 worse (149 equal); D: 1389 better, 3262 worse (149 equal). The respective mean absolute-error increases were **+0.141, +0.215, +0.220 µm**. The p95 behavior is not monotone: for curved contact the trimmed estimators lower the extreme upper quantile while worsening the typical error. No uniformly better variant emerges.

**Decision:** Do **not** make an unconditional B/C/D point exclusion in the production Z-scan. In this plausible synthetic family it increases bias in most cases. A linear loaded-line extrapolation does not necessarily meet the true first-touch Z of a softly curving initial contact: trimming initial points can **exacerbate** that structural mismatch, even while improving the loaded-slope fit. This is not a claim that the current fitter is globally optimal under every surface.

The next potentially valuable experiment is a source-linked, timestamped trace with realistic viscoelastic unload and mechanically separated bed/hotend compliance, comparing **nonlinear onset candidates** and a minimum-slope-span support check with the same full-caller admission/recovery. Require measured printer force-versus-Z before choosing a new operational force or penetration limit. Any later candidate requires exact AVR CI, all four board resources and no competing shipping fitter.

A locally generated reproducible 8171-byte Python simulator has SHA256 `b59b3d73b97c954deeef067947f042bb8aea1d791d041b7399812f9704ccba09`; the whole run summary and original code are available as conversation artifacts. The independent corpus does **not** claim compiled-source identity.
