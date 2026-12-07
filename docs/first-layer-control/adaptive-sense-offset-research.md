# Adaptive SenseOffset — first research checkpoint (2026-12-06)

Task: [0043](../../coordination/tasks/Task0043.md). Base [6bdeca14](https://github.com/Nibbels/Repetier-Firmware/commit/6bdeca14f2a227ef216fac00295eedf303b7a4e5). Model only; no shipping code, no AVR or hardware qualification. [Reproducible model](research/adaptive-sense-offset-model.mjs), [exact output](research/adaptive-sense-offset-model.json).

## Three clocks, not three copies of a signal

- Temporal load: time-weighted EWMAs on distinct conversions (example time constants 0.5/3/15 s). Use elapsed valid exposure and separately track observation count/coverage; do not silently treat travel or a sensor outage as zero load. Fast overload and existing safety stay independent. The existing SenseOffset window uses a 50 ms poll against <=8 Hz ADC; duplicates can overweight a conversion. See [current controller](sense-offset.md).
- Path load: on eligible executed deposition only, EWMA with alpha=1-exp(-delta_s/L), e.g. L=20 mm. Not the number of G-code segments; accumulate actual executed deposition distance; volume-weighted alternative delta_V using estimated positive deposited volume, distinguish logical E, physical E, Advance, ECMP, flow factors, retraction, slip. Fast paths do not magically provide more independent samples. At low speed a temporal safety clock remains necessary.
- Spatial load: use position and context at acquisition, not current XY at publish. A spatial residual is repeatable excess force for comparable volumetric rate, layer height, nozzle/tool/material/temperature, applied Z and motion regime. Do not equate it to micrometres. A temporary map is a hypothesis, never persistent BedMesh truth. Keep independent global offset and local residual conceptually distinct (prevent double counting). A scalar offset is the null model.

## Experiment 1 — speed invariance of an ideal localized load

A rectangular 20 mm, +2000 digits load region at constant v; analytical exponential response, ideal continuous observation (not a sampled closed loop). Nominal 125 ms conversion yields the stated exposure count, not guaranteed independent usable samples.

| v mm/s | samples in 20 mm | mm per conversion | peak tau 0.5s % | peak tau 3s % | peak L20mm % |
|---:|---:|---:|---:|---:|---:|
| 10 | 16 | 1.25 | 98.2 | 48.7 | 63.2 |
| 20 | 8 | 2.5 | 86.5 | 28.3 | 63.2 |
| 40 | 4 | 5 | 63.2 | 15.4 | 63.2 |
| 80 | 2 | 10 | 39.3 | 8 | 63.2 |

Time weighting responds to duration; path weighting makes ideal spatial response comparable across velocities, but at 80 mm/s only two conversions span the patch. A spatial filter cannot undo ADC/melt smearing. Never lower gap with insufficient distinct samples. Compare fixed point approximations later; no exp() required in an ISR.

## Experiment 2 — attribution error

Synthetic Gaussian ridge centered at x=100 mm, sigma=10 mm, 200 mm straight path both ways. Deliberately assumed 250 ms process delay + 125 ms rectangular ADC aperture + 15 ms read latency. A numerical 32-substep quadrature computes each reading. Real ADS1100 digital filter aperture and melt/force transport delay are not established by this model. Signed centroid error (mm):

| v mm/s | direction | assign at read | aperture midpoint | midpoint with oracle delay |
|---:|---:|---:|---:|---:|
| 10 | +X | 3.275 | 2.5 | 0 |
| 10 | -X | -3.275 | -2.5 | 0 |
| 20 | +X | 6.55 | 5 | 0 |
| 20 | -X | -6.55 | -5 | 0 |
| 40 | +X | 13.1 | 10 | 0 |
| 40 | -X | -13.1 | -10 | 0 |
| 80 | +X | 26.2 | 20 | 0 |
| 80 | -X | -26.2 | -20 | 0 |

Midpoint is a useful diagnostic, not guaranteed correct. Unknown delay can smear a ridge or shift it to different cells in opposite directions. Require coherent conversion-boundary XY/E/Z snapshots and bounded uncertainty. Actual start lower bound and read time already exist; do not infer exact ADC aperture from them. Prefer reject/mark low confidence when traversing multiple cells or changing context, before trying multi-cell weighted deposition. No high-rate position ring unless justified.

## Experiment 3 — brim coverage and force confounding

Synthetic 100x100 mm region, 10x10 grid of 10 mm cells, one observation per outer cell center. Ideal observed flow is 2 mm^3/s on left and 6 on right. Known normal pressure is 1500+250*(Q-3) digits (invented relation, not calibrated). Four true residual fields: uniform +500, edge ridge +1800 centered (20,5) sigma12, interior bump +1800 centered (50,50) sigma10, flat. Exact-cell support only, no interpolation or extrapolation. This is a geometric observability counterexample, not a learned controller comparison.

| field | supported cells | oracle normalized global mean digits | raw minus fixed reference mean | mean abs error of global on unseen cells | unseen peak digits | max observed residual |
|---|---:|---:|---:|---:|---:|---:|
| uniform | 36/100 | 500 | 750 | 0 | 500 | 500 |
| edge | 36/100 | 166.9 | 416.9 | 190.5 | 1166.2 | 1650.3 |
| interior | 36/100 | 0 | 250 | 176.7 | 1401.8 | 0.1 |
| flat | 36/100 | 0 | 250 | 0 | 0 | 0 |

All four cover only 36 cells; holding the bottom edge out yields 10 unknown cells, none supported. Uniform residual can favor a global correction but is not identifiable from a single boundary against an interior counterexample. Brim can help on immediately adjacent perimeter paths, but a center bump is almost invisible. Raw pressure incorrectly shows load even on a flat model when flow changes. Real unknown normal force, drift, noise, repeated directional samples and sparse geometry must be tested before selecting a map.

## RAM candidates (array payload only; not linked measured costs)

| candidate | bytes | notes |
|---|---:|---|
| 3 x int32 time EMA + timestamp32 + sequence16 | 18 | excludes gate/validity/controller |
| 2 additional path EMA + path metadata | >=8 | shared sequence; actual path snapshots extra |
| 16 sparse witnesses x (uint8 grid X/Y, int8 value, uint8 confidence) | 64 | bounded eviction and age needed; not general interpolation |
| 8x8 int8 residual + packed 4-bit confidence | 96 | 0 confidence unknown; 4-bit confidence not statistical variance |
| 10x10 same | 150 | useful budget candidate |
| 20x20 same | 600 | expensive; never assume available stack margin |
| 10x10 int16 digits + uint8 confidence | 300 | preserve force resolution, not micrometres |

Existing BedMesh uses signed16 heights and coordinate header/padding, actual grid geometry and maximum configured capacity vary. Reuse coordinates/span helper if selected, not height storage. A separate bounded grid may have lower resolution than BedMesh; confidence/invalid state and interpolation near unsupported nodes are essential. Sparse witness entry budget excludes age/flow/temperature metadata, global context invalidation and snapshots. No map selected. Evaluate offline high-resolution oracle versus compact alternatives. Consider sign-coded residual or learned offset in 2um units only if calibrated; do not confuse physical force and gap.

## Dynamic follow-up

[Dynamic controller comparison and counterexamples](adaptive-sense-offset-dynamic.md) executes the first closed-loop study (288 model runs), identifies unobservable slip versus gap and shows clog overcorrection. No candidate selected; the next gates below remain in scope.

[Spatial, paired-path and operator-envelope follow-up](adaptive-sense-offset-spatial.md) records the owner's clarified process intent, 1152 spatial cases, 10368 paired witnesses and 48 force/closure feasibility cases. No runtime map selected; keep the operator-selected ceiling independent of spatial centering and do not impose a universal gap target.

## Consolidated research and empirical archive

[Consolidated Task0043 discussion](adaptive-sense-offset-research-consolidated.md) is now the main technical narrative; [historical M3939 evidence](adaptive-sense-offset-historical-viscosity.md) preserves the owner-authorized unchanged 2017 archive, exact extraction and contemporary segmented E-motion audit. The original force data supersede the earlier lack of empirical curves. Their transient peaks require distinguishing purge from steady reference identification; no controller selected.

## Next experimental gates

1. Build dynamic deposition/force model (gap, thermal drift, variable flow/temp, slip, clog, no extrusion, reversible mechanical response, quantization and delayed actuator/ADC). Compare legacy positive-only, time-only, time+path and time+path+spatial; report quality proxy, false lowering, overshoot, saturation and missed/stale faults. Require no automatic negative offset at first. Test replay with measured-like uncertainty and adversarial direction/velocity changes, hold-out interior.
2. Select actual execution signal access after 0032 (XY nominal/motor coordinates, actual E demand/output, flow factor, applied Z correction, layer, pause). Explicitly measure motion aperture and useful transport-delay bounds from eventual authorized logs; no hardware action now.
3. Prove per-conversion delivery and gap/fault detection, compare ring variants against real StrainGauge replay. Stream EWMAs need not keep raw samples, but short history may be necessary for provenance/recovery, range and local slope. Do not remove ring until decision. DMS timestamp-to-motion association might need a separate bounded snapshot record; count all SRAM and ISR/foreground costs.
4. Only after confidence and model results, choose smallest viable candidate; never write a learned load map into EEPROM or scanned height data. Keep manual offset and pressure protection invariants. No production patch in this checkpoint.
