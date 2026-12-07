# Task0043 — SensibleViscosity, priming velocity sweep and inverse gap

Research only, 2026-12-07. [Task0043](../../coordination/tasks/Task0043.md). Base production [ab58a420](https://github.com/Nibbels/Repetier-Firmware/commit/ab58a42095b6e0221e592568a0e1a8c77d821b78), PR #178 merged. No production changes, physical printer tests or settings selected. DMS raw-history hold unchanged.

## Owner intent and historical evidence

Owner clarifies: slow E, measure; faster E, measure; repeat to obtain the velocity-to-force curve. E is filament feed velocity, not XY travel velocity. Aim for the intended slicer first-layer geometry, with adhesion/intentional extra squeeze preferably configured by the slicer/operator rather than automatic over-squeeze. Explore correcting residual BedMesh error during first-layer printing; never silently overwrite the measured/persistent mesh. Maintain manual offset intent and absolute user-selected force ceiling. No new permission to approach below the existing baseline.

[Historical README at 49a60a97](https://github.com/Nibbels/Repetier-Firmware/blob/49a60a97eefb5dbd5b5eeea4344f090979c2d070/README.md#L157-L179) gives four Lightshot image IDs:
- longer heated ABS: 3508699873f7431489d1df9344110e7f
- ABS temperature curves: 610de7720945474590668b20c05d7652
- clogged nozzle ABS: c00ac11b3a384994b37ce8bc3cf03bd9
- red PLA: 2a3253c930794afc81e4fa4d4b2a4261
Original URI pattern http://image.prntscr.com/image/<id>.png, README proxy https://downfight.de/picproxy.php?url=... . Original forum links https://www.rf1000.de/viewtopic.php?f=23&t=1620&start=30 and https://www.rf1000.de/viewtopic.php?f=62&t=1549&p=16617 . [Wiki description](https://www.rf1000.de/wiki/index.php/ViscositySense). [2017 nozzle comparisons](https://www.rf1000.de/viewtopic.php?start=60&t=2054) mention raw Visco000.csv etc. on SD cards and plots of 0.25/0.4/0.8mm nozzles, China/E3D/Micro Swiss; attachment access restricted in retrieved page. Historical videos linked by the owner: https://youtu.be/Z5GmzuQpLM4 (introduction), https://youtu.be/cYJhgdYiVtc (measurement with values), https://youtu.be/bGO3Er5pxDw (inside printer). These are retrieval leads, not verified video datasets. Wayback direct snapshot, available API and CDX attempts inaccessible in current web tool; cannot conclude no archive capture exists. No numerical historical graph data recovered. Prefer original CSVs if available; retain raw files and metadata, do not manufacture digitized plots. Historic nozzle/temperature/zero/drive differences prevent treating historical values as today's calibration.

[Old implementation](https://github.com/Nibbels/Repetier-Firmware/blob/49a60a97eefb5dbd5b5eeea4344f090979c2d070/Repetier/RF.cpp#L2850-L3025): nominal clearance 100mm, refill, idle pressure, ramp E from 0.05mm/s by configured increments; four relative E moves each nominally one second (distance=e, velocity=e) and DMS read after each, mean four, CSV actual temperature / commanded E velocity / digits; optional 5C temperature steps; checks digit limits after a batch. It is not a continuous measured delivered-flow trace; initial refill code even overwrites first force sample before halving, so do not import historical code or treat start transient as exact. Historical 2017 forum documents a then-existing E-only rate bug before 1.37w3 and pulsating extrusion/startup hump, supporting careful velocity provenance and settling. No restoration of M3939/SD/legacy test paths.

## Candidate priming observation

For filament diameter d_f, commanded volume rate proxy Q=pi*d_f^2/4*v_E. Keep E per XY path approximately constant during speed-only stages when feasible, so material per time changes without deliberate starving of prime per length. Current M3912 also changes E factor at planning and speed at execution (see [prime force study](adaptive-sense-offset-prime-force.md)); actual executed E, context, applied Z and motion timestamps required. Distinguish E motor pulses from actually delivered material, and avoid using transitions, pressure-advance debt, retraces, already deposited bead, or thermal drift as stable knots. Never deliberately ramp through a force limit to learn a curve. Do not prescribe a hardware test. A production candidate would require bounded conservative headroom, existing independent protection, prompt cancellation, and continue priming appropriately if identification is incomplete. Compare incidental speed changes versus a bounded staged profile, ascending then optional repeated lower rate for hysteresis, no new temperature sweeps in ordinary prime. Require stable distinct observations and no extrapolation outside observed supported rates. Store a small piecewise-linear knot table or fit if justified; do not select a generic exponent or normalize away absolute force ceiling. Temperature/tool/filament/zero/offset context invalidation. Prime load includes turning/spreading, not free-air baseline.

## Synthetic staged-velocity model — 81 runs

[Model](research/adaptive-sense-offset-velocity-sweep.mjs), [data](research/adaptive-sense-offset-velocity-sweep.json). Invented Flex-like/PLA-like/PETG-like force laws B+K*v^n, 7 commanded E velocities 0.2..1.8mm/s, first-order time constants 0.125/0.35/0.8s, plateaus 0.5/1/2s, steady/additive drift/hidden feed slip; deterministic 125ms ADC boxcar. Synthetic comparator stops further ascent on sampled ceiling crossing (not safety protection, overshoot possible); no descending sequence after crossing. Require 4 trailing samples and range <= max(30 digits, 2.5% value), optional paired descending agreement <= max(40 digits,4% value). Held-out midpoints interpolate only adjacent valid knots, monotone values. Coverage counts all 6 possible intervals/run including censored ones. Errors against true synthetic intact force curve, not physical measurements.

| Steady dwell s | Raw tail MAE digits | Stable tail MAE digits | Stable coverage |
|---:|---:|---:|---:|
| 0.5 | 162.8 | n/a | 0% |
| 1 | 50.1 | 17.6 | 50% |
| 2 | 14.0 | 14.0 | 77.8% |

Across steady cases, stable gate reduces 77 to 15.4 digits on admitted intervals (coverage 42.6%); paired comparator 6.4 digits but only 11.1% coverage. Drift cases stable-gate MAE 64.7 digits; slip cases 281.2 digits, and paired slip observations still have 355.7-digit MAE. Repeatability is not proof of delivery. Only compare within valid supported regime. In one illustrative PLA-like case with 2s dwell, tau=.35s, 6 valid knots and 5 interpolated intervals, 4.93-digit MAE, 94.75mm path before sampled crossing. That is a model with known true law, not achieved firmware accuracy. No dwell/threshold selection, no requirement to use all rates. The already existing prime footprint/time may constrain feasible stage count.

## Inverse gap — 4860 synthetic cases

[Model](research/adaptive-sense-offset-inverse-gap.mjs), [compact data](research/adaptive-sense-offset-inverse-gap.json). The owner wants true first-layer height, not constant pressure. At equal flow and temperature an ideal F(h)=B+A*(100um/h)^m; given force F1, force F2 after a known opening d, and prime Fp at Hp, can form ratio (F1-F2)/(F1-Fp) = [h^-m-(h+d)^-m]/[h^-m-Hp^-m] in ideal case. Unknown gain cancels but unknown exponent, finite prime gap and prime/model/baseline mismatch remain. Include m 1.6/2/3, h 50/75/100/150/200um, A 100/400/1000 digits at 100um, d 4/10/20um (synthetic only), Hp 320/350/380um, prime bias -80/0/80/180 digits and 3 noise patterns. Naive point inversion fixes m=2.3 and ignores finite prime term. Discrete hypothesis interval uses possible m and Hp, residual +/-100 and pair difference +/-20 digits; candidate gap 40..250um at 2.5um increments. This is a conservative envelope for the tested finite hypotheses, not a continuous calibrated confidence interval, physical model or authorization to move.

| Bounded-bias subset | Result |
|---|---:|
| Cases | 3645 |
| Naive valid estimates | 3008 |
| Naive MAE | 110.48um |
| Naive erroneous approaching indications vs targets 100/200um | 409 target comparisons |
| Discrete interval contains simulated true gap | 3645/3645 |
| Width <=20um and measurable positive drop | 192/3645 (5.27%) |
| Mean interval width | 167.17um |

All narrow intervals occurred at true h=50um; none at tested 75..200um. For one h=100um, A=400,m=2,d=4, ideal zero-error case naive ~105.34um, interval 40..250um. With out-of-bound reference bias the interval contains truth in only 721/1215 cases, so the assumed uncertainty cannot be blindly trusted. No false approaching indications from the narrow-interval gate in these finite cases, not a safety claim; most are uninformative. Force can detect excessive constriction well before it can determine absolute geometry. More representative excitation/calibration, matched flow/temp, bounded baseline, model identifiability and independent actual-gap observations are needed. Do not turn the naive inverse into a firmware estimator.

## Direction

First research candidate: compact prime curve acquisition with valid timestamps, actual executed flow provenance, transient rejection, repeat at a supported lower rate and bounded per-rate interpolation. Compare against exact production SenseOffset later; preserve user force limits and prioritize intended slicer height as independent geometry objective. For geometric correction, use a temporary residual field only where observations constrain actual gap, global plus local decomposition, continuity/slew and uncertainty; no write into stored BedMesh, no automatic negative correction without a separately established physical clearance floor, proof and owner approval. Force alone cannot distinguish slip/clog and gap. At nominal height, a high-force condition may be flow/nozzle issue, not permission to move 0.2mm away; diagnose instead of sacrificing adhesion. No matrix selected. No firmware changes or device flash. DMS history hold persists.
