# Previous-point predicted landing — repeated grid experiment (2026-12-03)

Continuation of [local retry](local-retry-research.md). Host-only research, no production modification.

## Method and exact evidence

[scan-predicted-grid.py](../../tools/scan-predicted-grid.py) extracts the actual ScanProbe, ScanPressure and StrainGauge/TWI driver paths in the existing repeated-point fixture. The previous measured Z becomes available only through the prior completed retreat; the predictor cannot access the synthetic true surface. On the first point and after invalidating the previous point, ordinary requests remain. Two research-only policies: (a) clip an otherwise permitted coarse request to a landing position previous measured Z minus 8/16/32 steps, only while above that landing; below it retain the ordinary request; (b) clip at the upper boundary of a local height window, then cap requests inside that window. Both pass the resulting request through unchanged ordinary force/travel/motion admission. No increased step, changed fine phase or decreased commanded clearance.

Five 10x10 serpentine surfaces (flat, rising/falling planes, saddle, checkerboard +/-40 steps); 1280 steps/mm, two retreat sizes (128/256 steps), three slope pairs, both pressure polarities, 100/180 ms fine settling. Actual ADC mock alternates 125/154/190 ms response; existing drifting point-local idle, noisy baseline, one bus fault and post-retreat noise fixtures remain. 120 paired profiles per policy, 960 nominal full grids, 96,000 measured points. Independent path oracle checks the modeled gap at inter-point edges; synthetic exact node and bilinear-center errors checked. The `center4` metric interpolates the four nodal errors; it is not an independent measurement of off-grid geometry or a bound on curvature between nodes. **Not the HBS outer caller**, XY travel and homing duration are not modeled. No within-point drift/noise/elastic hysteresis sweep in this test, no physical stiffness bound.

[Research run #23](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47081110502), exact `f859f6f12419831f5bdff407f04bac465843c4bc`, all stages including the earlier research sweeps passed. Artifact 15705304298, GitHub-reported SHA256 6e464443a50b1b91f841d30f3734cd178c8c6d874c6faac297fdd23f8ace23e4. [Complete 986-line CSV from job log](../../research/scan-predicted-grid-results.csv) preserved in Git; values and count extracted from actual job log, not independently downloaded archive.

## Results

All policies complete every nominal grid; all 120 paired height sequences per policy identical to reference, exact synthetic integer node heights and ideal bilinear-center values. Positive gain means fewer simulated milliseconds per whole 100-point grid, including the fixture's baseline/retreat recovery. No real motion time claim.

| Policy | Faster / equal / slower | Mean gain (s) | Worst regression (s) | Maximum sampled plant compression (digits) |
|---|---:|---:|---:|---:|
| Ordinary | 0 / 120 / 0 | 0 | 0 | 7168 |
| Landing 8 steps | 54 / 8 / 58 | 4.577 | 104.890 | 7476 |
| Landing 16 steps | 60 / 8 / 52 | 20.316 | 27.588 | 6554 |
| Landing 32 steps | 68 / 32 / 20 | 7.909 | 24.540 | 5735 |
| Window +/-64, cap 8 | 16 / 0 / 104 | -87.118 | 183.702 | 6656 |
| Window +/-64, cap 16 | 30 / 0 / 90 | -25.990 | 116.268 | 7476 |
| Window +/-64, cap 32 | 36 / 0 / 84 | -2.095 | 37.374 | 4916 |
| Window +/-32, cap 16 | 40 / 0 / 80 | -4.578 | 82.776 | 4916 |

Ordinary mean 498.351 s / 3102 ADC starts / 1164 moves; landing16 478.035 s / 2972 / 1110, landing32 490.442 s / 3050 / 1144 (mean counts rounded). Landing16 saves 4.08% average time; landing32 saves 1.59% with 19.99% lower observed global peak (not a per-case or dynamic guarantee). Neither is universally faster. Landing32 has no slower case on flat, rising, falling or saddle shapes (96 cases), all 20 regressions occur in checkerboard. Landing16 has especially large mean gains in the soft 32768/32768 group (68.276 s), but the stiff 131072/131072 group loses 8.018 s on average. Landing32 soft gain 17.460 s, stiff loss 0.708 s. At retreat128/256 mean landing32 gain 3.975/11.844 s; landing16 9.287/31.345 s. Do not select stiffness-dependent production policy from unmeasured mechanical parameters.

## Traverse counterexample

Minimum modeled gap over ordinary edges was 48 steps (37.5 um) for all policies. Sixteen additional hidden-ridge trials (two retreats x eight policies) were independently marked blocked at the first modeled inter-point edge: the true peak lies 300 steps above equal flat endpoints, gap -172/-44 steps at 128/256 retreat. This is the **host oracle veto**, not a new firmware collision guard. A mesh sampled at its endpoints cannot rule out this ridge. Do not reduce the existing lift or claim actual no-scrape coverage from this simulation.

## Decision / next

The initial 32-step preference from this integer-node experiment is **superseded** by the [timed and fractional model investigation](dynamic-model-research.md). A 0.1953125-um physical surface shift reverses a 25-um landing's gain from +127.710 s to -152.550 s in a full-caller comparison. Other cases increase the physical model's peak load or allow false contact through actual HBS and mesh save admission. No landing candidate is selected for production.

Reject permanent small-step windows for speed and preserve this experiment as conditional historical evidence. Contact validity, empirical mechanics/noise/frame assumptions and full-caller outcomes now take priority over mean acquisition-time improvements. Any later candidate must retain independent load/travel admission and clearance, demonstrate acceptable worst-case timing and peak load, and avoid unmeasured stiffness selectors or duplicate shipping implementations. No hardware experiments, flash or production merge.
