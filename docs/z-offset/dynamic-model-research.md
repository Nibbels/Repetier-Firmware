# Scan model validity: timed acquisition and independent geometry

Status: research only, 2026-12-03. No selected production landing policy, new force limit, reduced clearance, hardware experiment or release authorization. The current experiment branch is `research/zscan-dynamic-model`; `update/zscan` remains the single draft integration candidate. Task0032/0039 owns the production target.

## Why the previous evidence needs a stronger model

The [predicted-grid experiment](predicted-grid-research.md) executes actual probe/acquisition code, but its peripheral freezes the analog input at the conversion trigger. Its contact surfaces lie on whole motor steps, its mechanical moves are instantaneous, and its normal grids alternate 125/154/190-ms conversion durations. These are useful deterministic state-machine controls, not a calibrated physical population.

At the softest previous stiffness, 32768 digits/mm and 1280 steps/mm, one step means 25.6 digits: considerably outside the five-digit release band. The perfectly unloaded contact coordinate is also on the step lattice. Consequently the many exactly correct integer heights do not establish sub-step physical accuracy. An equal height to the reference is not an independent accuracy oracle.

The independently downloaded research #23 archive matches SHA256 `6e464443a50b1b91f841d30f3734cd178c8c6d874c6faac297fdd23f8ace23e4`; its `predicted-grid.csv` matches the retained Git blob exactly, SHA256 `8a7f688ad06ba0c43cada775f0a0795f500a5eace98a7376facd71fa6afe2eba`. The provenance of those numbers is sound; their physical scope remains conditional. Landing16 increased the paired sampled peak in 12/120 old profiles despite lowering the overall maximum. Landing32 lowered it in all 120 old profiles, but that is not a general trajectory theorem.

## Acquisition model grounded in the ADC documentation

[TI ADS1100 SBAS239B](https://www.ti.com/lit/ds/symlink/ads1100.pdf), printed pages 3 and 7, specifies a sinc1 filter and 6.5/8/11.5 samples/s at the selected resolution. These correspond to approximately 153.846/125/86.957 ms. [TI SBAA230A](https://www.ti.com/lit/an/sbaa230a/sbaa230a.pdf), section 3, explains sinc1 as an average over the modulator samples. A rectangular aperture is therefore a justified reduced model:

`raw_code = quantize((1/T) * integral(raw_signal(t), start, start + T))`.

The result freezes at conversion completion. A delayed register read does not enlarge the integration window. The actual `StrainGauge.cpp` still owns configuration, trigger scheduling, busy polling, separate status/data frames, freshness, timeout and fault handling. Explicit rounding and signed 16-bit saturation avoid accidental integer wrap; behavior after analog overdrive is not physically qualified. A trigger-snapshot mode exists only in the host experiment to isolate this old assumption.

Each nominal device run has one fixed conversion duration. The 190-ms case is separately labelled timing stress. Noise is a deterministic function of physical time and seed, independent of how many conversions a policy requests. A common time process can legitimately produce different observations when policies sample at different times.

A 100-digit rectangular pulse between 25 and 75 ms within a 125-ms conversion gives 40 digits in this model, even though its trigger value is zero. A 50-digit exponential with tau=50 ms, sampled from 100 to 225 ms after onset, gives 2.4845 digits versus a 6.7668-digit trigger snapshot. Those sensitivity values straddle the release band. Conversely, for constant-duration measurements of a strictly linear drift, the common midpoint shift can cancel against the local baseline; this correction does not automatically invalidate every older drift result.

## Mechanical sensitivity model

The host-only [plant](../../tests/scan-dynamic-plant.h) uses physical micrometres and one persistent internal deformation state. Its parameters are deliberately not asserted as measured RFx000 bounds. Force is expressed in ADC-digits equivalents, not Newtons.

Let `K` be instantaneous stiffness, `k_inf/K` the relaxed fraction, `alpha=1-k_inf/K`, `q` the Maxwell dashpot deformation, and `d=relaxed_surface-actual_Z` the signed geometric overlap. The massless unilateral standard-linear-solid model uses:

- `x=max(d, alpha*q)`;
- `F=K*x - alpha*K*q >= 0`;
- `dq/dt=(x-q)/tau`.

In contact, x=d. Detached recovery occurs with time constant `tau/(1-alpha)`, and q is retained after withdrawal. The independent relaxed surface and the current zero-force surface (`relaxed_surface-alpha*q`) can therefore differ. A stable unloaded reading does not identify the fully relaxed geometry.

Between position changes the state evolution, force integral and possible recontact event are analytic. Force is monotone within each segment, so endpoint checks plus every movement jump give the maximum of this quasistatic model independently of ADC sampling. This is not a maximum for unmodelled mechanical inertia, ringing, adhesion or plasticity.

Directional lost motion uses persistent centred play: actual Z is clamped into `[command-B/2, command+B/2]`. B denotes the total reversal dead travel. It is not a new loss allowance at every reversal; small back-and-forth moves preserve the existing flank. Initial actual Z equals command Z, explicitly a mid-play starting condition rather than a measured homing flank.

The [independent analytic tests](../../tests/scan-dynamic-plant.cpp) cover constant/ramp/pulse/sine apertures, a completed register held through delayed reads, quantization and both rails, fixed-instantaneous-stiffness relaxation, detached recovery, stationary recontact, interval subdivision, fractional geometry, negative compression polarity, no-contact controls and short play reversals.

## Interpretation and empirical closure

The first [owner-reported physical load and thermal observations](empirical-load-observations.md)
are now available from installed `community_development`, without homing. Added
1000-g loads produced increments of 1439 digits with clamped filament and 1697
digits after heating and filament removal, with the bearing arm held away from
the custom hotend. These provide conditional configuration-specific force
scales, approximately 147 and 173 digits/N. Temperature and mechanical state
changed together, so their difference is not an isolated filament effect or a
universal calibration interval. No displacement was measured. The synthetic
stiffness, relaxation, backlash and nuisance parameters remain unchanged; its
forces remain in digit equivalents and are not newly qualified physical peaks.

The software can now challenge assumptions that the old fixture made invisible. It cannot determine the actual stiffness, relaxation time, dead travel, sensor noise spectrum or permissible load of an installed printer without observations. The previously attached root-shift CSVs and reference screenshot are simulation results, not measured force or displacement traces.

Any later empirical comparison must retain trigger-write, busy/ready polling and result-read times separately from commanded and independently observed motion, raw digits before filtering, local zero windows, temperature and coordinate-frame changes. If physical conversion completion is not directly observable, retain its last-busy/first-ready interval rather than inventing an exact timestamp. Fit parameters on complete time histories and reserve separate traces, surface positions and direction reversals for validation. Final released heights alone cannot identify multiple mechanical models with similar output heights but different internal loads.

Report failed and biased trials along with completed ones; distinguish local measurement error from consistency after rehoming; compare per-case maximum load and worst timing regression. Neither an average speed gain nor a lower global maximum establishes a robust improvement. No additional hardware work is authorized by this document.

For a fixed penetration held after a step, the excess SLS force contributes only the fraction `exp(-s/tau) * (tau/T) * (1-exp(-T/tau))` to a conversion beginning s ms later and lasting T ms. At s=100 ms and T=125 ms that fraction is 0.00000363 for tau=10 ms, but 0.12164 for tau=73 ms. This follows from the model's integral; it is not a measured printer coefficient. Post-settle values alone can therefore leave a fast transient stiffness poorly identified even when the final height fits well. Fit and validation must keep the distinction between the sensed interval and the unobserved peak.

For example, after one held 1-um displacement, an elastic K=65.536 digits/um model and an SLS model with K=262.144, relaxed fraction 0.25 and tau=10 ms have the same relaxed force, but fourfold different initial peaks. Their 100..225-ms aperture means differ by only 0.000714 digits. This is an analytic observability example, not another empirical or population trial. Conversely, the 125-ms rectangular aperture retains 99.113% of a 1700-ms sinusoid's amplitude. A slow nuisance can therefore remain visible while a fast mechanical transient is almost absent from the settled measurement; extra smoothing alone does not establish contact validity.

## First hosted research milestone

[Research #26](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47090042320) passed both jobs at exact push `c647ee78210f937de803911f38f0357366af6b5f`. This is supplemental host research, separate from AVR qualification.

| Evidence | Contents | Independently verified identity |
|---|---|---|
| [Dynamic raw trials, gzip](../../research/scan-dynamic-model-results.jsonl.gz) and [summary/input manifest](../../research/scan-dynamic-model-summary.json) | 1070 trials, all outcomes and per-point observations retained; analytic plant checks pass | Uncompressed SHA256 `41085682cfa9ee9d657010d13e26a84e5fc7c218e0abf723d4d9e6edb8034942` |
| [Scaled full-caller CSV](../../research/scan-scaled-caller-results.csv) | 360 quiet 100-point meshes and 15 retry/defer/thermal controls, all complete | SHA256 `0073365cf2425d82d1436fa246765774d23c0e4f38d9fc2090ff6ba7946ecf8b` |

Downloaded artifacts [15711000095](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47090042320/artifacts/15711000095) / [15708939084](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47090042320/artifacts/15708939084) match GitHub-reported ZIP SHA256 `c2bdcb88390d75e270f920b8ab0080f5436ece92e1555998013f7e954d6c439c` / `ab6a683364c53fcce13ecfc5b07e26947758b419ae386157eb57903b86b08ef7`. Raw results match the local diagnostics byte for byte. The full caller's 720961 accepted-aperture witnesses reject every aperture containing a Z/XY/home change; 447842 accepted samples are consumed while another conversion is already active. The witness identifies the consumed sample by its start time, not by the current conversion buffer.

### Fractional geometry changes the landing decision

[The full-caller experiment](../../tools/scan-scaled-caller.py) holds geometry and stiffness in physical units while varying Z calibration through 640/1280/2560 steps/mm. It compares literal 12.5/25 um landing to three/six configured fine increments. These are different policies: at 1280 steps/mm the latter are 15/30 steps, not 16/32. All candidates only reduce a request before the unchanged independent admission budget.

Z/XY/homing are instantaneous in this experiment. Milliseconds describe modeled acquisition and caller scheduling, not printer scan duration. Mesh preparation and the actual thermal matrix correction remain mocked in this first experiment. The separate dynamic full-caller follow-up closes selected boundaries explicitly; do not combine the two experiments into a claim of complete physical qualification.

Each row below represents 72 quiet grid cases. Positive gain means less simulated time, with equal weighting chosen for sensitivity coverage rather than a printer population.

| Candidate | Faster/equal/slower | Mean gain, s | Worst gain, s | Same raw height sequences |
|---|---:|---:|---:|---:|
| 12.5 um | 44/16/12 | 45.536 | -26.560 | 72/72 |
| 25 um | 24/41/7 | 7.005 | -152.550 | 72/72 |
| Three fine increments | 36/17/19 | 33.964 | -40.960 | 72/72 |
| Six fine increments | 35/28/9 | 17.503 | -25.740 | 72/72 |

**Phase counterexample:** on a flat surface at 2560 steps/mm and 32768 digits/mm, moving the independent surface by only 0.1953125 um reverses the 25-um candidate's outcome:

| Physical surface shift | Reference, s | 25-um landing, s | Gain, s | Reference/candidate fine approach moves | Reference/candidate fine release moves |
|---|---:|---:|---:|---:|---:|
| 0 um | 556.121 | 428.411 | 127.710 | 100/100 | 603/108 |
| 0.1953125 um | 556.381 | 708.931 | -152.550 | 100/199 | 604/1099 |

The fractional case lands six digits from its baseline: inside the ten-digit contact threshold but outside the five-digit release band. It consequently requires another ten-step fine approach and more single-step release conversions. The old integer-node experiment missed this interaction.

**Peak counterexample:** on the saddle at 640 steps/mm, 131072 digits/mm and 0.5859375-um phase, three fine increments increase modeled peak load from 4459.520 to 7375.872 digits (+65.4%) while saving 3.980 s and returning the same heights. Clipping a request changes where later ordinary requests begin; it does not order the maximum force of the complete trajectories.

Quiet signed height errors range from -0.1328125 to +1.5 um. The small negative errors mean the release band can accept residual compression. An injected 20-um home-reference shift leaves local error at 0.390625 um but creates 20.390625 um maximum error when all cells are interpreted in the final frame. Correct predictor invalidation is not correction of a mixed-reference mesh. This shift is a sensitivity input, not a measured printer defect.

### Temporal model outcomes and observability

[The dynamic point experiment](../../tools/scan-dynamic-model.py) runs actual probe and acquisition code. Its 200-us pulse interval follows the configured 100-us high/100-us low nominal scan rate at the tested calibrations, with independent idealized motion events. It excludes nested scan-pressure consumption during a guarded move, while allowing acquisition progress. It does not execute HBS recovery, actual XY paths, homing, ISR jitter or mechanical inertia.

The 1070 trials contain 785 complete three-point sequences, 275 measurement failures and ten preparation failures. Measurements are recorded before the later retreat outcome; `measured` and `completed` are separate. A point retry request is not a terminal HBS failure.

| Per-policy cohort | Attempts | All three points/retreats complete | Complete without broad false-contact flag | Also within diagnostic 2 um |
|---|---:|---:|---:|---:|
| Quiet elastic | 72 | 72 | 72 | 72 |
| Time-dependent sensitivity | 104 | 64 | 56 | 52 |

The 2-um error band and 20-um free-gap flag are diagnostics, not newly qualified acceptance limits. All 40 incomplete time-dependent trials per policy request recovery on their first point, before any landing cap is active. The raw complete-pair timing means include false successes; the summary also reports the separate, explicitly labelled diagnostic subset instead of silently discarding failures.

**No-contact counterexample:** cases 120-127 use a 12-digit, 1700-ms sinusoidal baseline disturbance. Every policy completes three points despite zero physical contact force. Case 122 returns a maximum height error of 1471.015625 um. This point experiment alone does not establish what the full HBS initialization, recovery and persistence do with the same waveform. The separate full-caller experiment below closes those software boundaries for its stated fixture.

**ADC ranking reversal:** for tau=73 ms, relaxed fraction 0.5, K=65.536 digits/um, 125-ms conversion and 0.390625-um phase (cases 178/179), 25-um landing changes from 650.6 ms slower with trigger snapshots to 123.4 ms faster with the aperture. Three fine increments change from 775.4 ms faster to 256.6 ms slower. Both models return all points within 0.390625 um in these cases. A model correction can therefore change the optimization decision without changing the displayed accuracy.

Noise cases 182/183 are more severe: the aperture control completes three points within 0.390625 um; the snapshot control first completes a false point with 449.609375-um error and then requests recovery. Conversely, combined case 186 with the aperture requests recovery before any measurement, while snapshot case 187 completes three. Averaging is not simply an optimistic noise-reduction adjustment.

**Force-bound counterexample:** doubling instantaneous stiffness to 262.144 digits/um (cases 207/208) gives 10547.2 digits-equivalent peak contact load before the actual software reports overload. These are deliberately outside the provisional stiffness assumption. They establish neither that the printer has this stiffness nor that a sampled software threshold bounds continuous force.

**Decision after the point experiment:** no landing candidate is selected. Preserve the existing force/travel/clearance protections. Establish contact validity through the complete caller and qualify the empirical mechanics/noise/frame assumptions; average acquisition-time gains do not compensate for unresolved false contact or increased peak load.

## Timed full HBS, mesh validation and save admission

[Research #27](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47092762227) passed all three jobs at exact push `7612ca456e7c5b1527e39029822461ee776fae82`. The 1070 dynamic-point rows and 375 scaled-caller rows reproduce the earlier raw hashes exactly. The new [dynamic full-caller experiment](../../tools/scan-dynamic-caller.py) retains all 63 outcomes in [compressed raw JSONL](../../research/scan-dynamic-caller-results.jsonl.gz), with [input hashes, compiler, parameters and limitations](../../research/scan-dynamic-caller-summary.json). The uncompressed SHA256 is `d7a0fef2cd207f07a2fd323a802acaa3bfabeceeff27820a535e96c7ccbd83e3`; deterministic gzip SHA256 is `a25a42341261b3e079f5b11ad8b9136929e2b2f1f33a690055f4793ecd2ab683`.

All three downloaded archives passed independent integrity and source/input checks:

| Job | Artifact | ZIP SHA256 |
|---|---|---|
| Dynamic point model | [15712475975](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47092762227/artifacts/15712475975) | `9b4d259b93a30f03cab6bfd50951e0ab35bb3fd608a21cfc69def5666f555415` |
| Scaled HBS caller | [15711771660](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47092762227/artifacts/15711771660) | `2e32e38357f830ca5e64f469af72544baeb05420a2cb0838de41a6304618c74e` |
| Dynamic HBS caller | [15711402289](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47092762227/artifacts/15711402289) | `edf992c7113a73587663c2298cf5c23a28f35b063d92237aa1fdf86b4ba76aa9` |

### Which boundaries are real and which remain simulated

The experiment executes actual `HeatBedScan`, `ScanProbe`, `ScanApproachBudget`, `ScanPressure`, `StrainGauge`, and the scan dispatcher extracted from `RF.cpp`. Initial idle, repeated recovery/homing requests, final pressure, deferred-point decisions and point publication therefore belong to the production state machines. The actual dispatcher permits acquisition during a blocking move while preventing reentrant pressure consumption and HBS execution.

It also executes actual `WorkingBedMesh::prepareGrid`, extent/coordinate preparation, coordinate validation and the `saveSector` admission predicates used by `saveScannedGrid`. The host matrix is expanded from the older fixture's 12 to 13 solely to permit the real padding of raw coordinates 20..200 mm to the extracted RF1000 single-extruder extent of 245 mm. No firmware matrix size changes. Every saved case has 100 distinct raw point commits; stored raw cells match the matrix passed through those real save predicates, and every commit occurs after measurement and retreat. These independent oracles can see plant truth; the tested policy cannot.

Sector writes copy the accepted raw cells into host memory; EEPROM transport, power-loss behavior and reload I/O are mocked. The flat physical surface is -499.609375 um, independent of the 1280-steps/mm grid. The model uses a fixed 125-ms aperture, a 1-mm initial lift and ideal 200-us Z pulse intervals. The lift and 60-mm/s XY feedrate are inherited fixture choices, not asserted machine defaults. XY is either instantaneous or timed by actual requested distance/feedrate without acceleration. A separate control adds 1000 ms after each homing invocation; coordinate jumps and endstop trajectories remain idealized. Temperature, inertia, ISR jitter and actual home repeatability are not qualified.

### All outcomes, including aborts

The 63 rows compare the reference, 12.5-um landing and 25-um landing. There are **46 saved meshes and 17 aborted scans**. A green research job means the harness ran reproducibly and its invariants held; it is not acceptance of these synthetic measurements.

| Scenario | Trials | Saved | Result in this cohort |
|---|---:|---:|---|
| Elastic, two stiffnesses | 6 | 6 | Maximum absolute error 0.390625 um |
| Relaxation, tau=73 ms, relaxed fraction 0.5 | 6 | 6 | Maximum absolute error 0.390625 um |
| Linear drift, +4/-4 digits/s | 12 | 0 | All abort with `StepDeltaOutOfRange`, five retry homes, zero committed cells |
| Sinusoidal baseline, amplitude 12 digits, period 1700 ms | 24 | 24 | 96..100 falsely accepted cells per saved mesh; maximum errors 1482.421875..1493.359375 um |
| Time-binned noise, amplitude 8 digits, 73-ms bins, seed 41 | 9 | 9 | Three saved grids have false-contact cells; maximum error reaches 87.890625 um |
| Combined relaxation/play/drift/noise | 6 | 1 | The saved 12.5-um case reaches 4.296875-um error; other five abort |

The combined model uses tau=137 ms, relaxed fraction 0.65, total play 1.5 um, drift 1 digit/s and noise amplitude 4 digits in 37-ms bins. All 17 aborts are preserved. No row in this cohort uses a deferred/revisited missing cell; false contact is accepted as a measured cell and therefore does not enter missing-cell recovery. The broad false-contact diagnostic remains a physical gap greater than 20 um above the independent instantaneous zero-force surface, not a proposed firmware tolerance. Errors below that flag remain in the data.

### False contact survives initialization, recovery and saving

Case 2/reference, K=65.536 digits/um, has the sinusoid active from time zero. Initial idle completes at 7871 ms. The caller subsequently performs 51 retry homes and ultimately passes the real save admission at 565489.4 ms with **100/100 false cells and zero physical contact load throughout**. For cell (0,6), it records Z=1272 steps, equivalent to +993.75 um, against the independent surface at -499.609375 um. The resulting 1493.359375-um gap is measured at 44516.2 ms and committed at 45032.4 ms after retreat. This is a complete-caller counterexample, not merely a premature point callback.

The result is not dependent on removing XY travel from time. With distance/feedrate timing enabled:

| Case / disturbance onset | Policy | False cells in saved mesh | Maximum error, um |
|---|---|---:|---:|
| 18 / 0 ms | Reference | 100 | 1489.453125 |
| 18 / 0 ms | 12.5 um | 100 | 1484.765625 |
| 18 / 0 ms | 25 um | 100 | 1484.765625 |
| 19 / 20000 ms | Reference | 97 | 1482.421875 |
| 19 / 20000 ms | 12.5 um | 97 | 1482.421875 |
| 19 / 20000 ms | 25 um | 97 | 1484.765625 |

Case 19 completes initial idle at 5420.666 ms, before the disturbance begins at 20000 ms. A quiet initialization alone therefore does not exclude this later counterexample. Adding a one-second wait after every homing call also preserves false saved grids in the tested controls. The exact counts/times remain conditional on the specified wave and motion models; they are not printer failure rates or runtime predictions.

A common Z translation does not remove all of this error. On the flat truth, reference case 2 has a 218.75-um raw-height range; timed-XY reference case 18 has 365.625 um. These ranges are invariant under a uniform offset. The late-onset case 19 includes three initially near-correct points and 97 false cells, with a 1482.03125-um raw-height range. These are geometry errors of the modeled scan, not demonstrated printed-layer errors after every other compensation mechanism.

The source explains how this can happen. [`ScanPressure::afterStep`](../../Repetier/ScanProbe.cpp) requests one fresh settled conversion; [`PressureMeasurement::record`](../../Repetier/PressureMeasurement.h) labels that one-value batch `Stable` because its range is zero. That state does not establish stability across multiple conversions or the mechanical cause of the value. `ScanProbe::approach` accepts either sign outside the local ten-digit contact band; `release` accepts a return inside the five-digit release band. A nuisance that changes with time can generate that sequence without contact. Actual acquisition freshness and motion/overload admission remain meaningful protections, but none independently identifies the cause of the signal. Later matrix coordinate/format checks likewise cannot establish physical contact from stored Z values alone.

### A smaller landing can worsen both sensing and load

The same absolute-time noise process is used for each policy. Changing the movement sequence shifts when conversions observe that process, so neither point errors nor maximum load are ordered by the size of one clipped request.

| Noise case | Policy | False cells | Maximum error, um | Peak modeled force, digits-equivalent |
|---|---|---:|---:|---:|
| 12, instantaneous XY | Reference | 0 | 3.515625 | 2636.8 |
| 12, instantaneous XY | 12.5 um | 2 | 71.484375 | 3609.6 |
| 12, instantaneous XY | 25 um | 1 | 44.140625 | 2636.8 |
| 20, timed XY | Reference | 0 | 5.078125 | 2636.8 |
| 20, timed XY | 12.5 um | 1 | 87.890625 | 2636.8 |
| 20, timed XY | 25 um | 0 | 2.734375 | 2636.8 |

Case 20/12.5 um falsely records cell (8,4) at -527 steps (-411.71875 um), 87.890625 um above the true and unloaded surface, with zero instantaneous contact force. Measurement is at 430675.438 ms, commit at 431191.638 ms, and save admission at 510429.633 ms. This single paired case is sufficient to reject a general claim that the landing preserves accuracy. It does not show how often this waveform or phase occurs on hardware.

## Current decision and next evidence

**No landing optimization is selected.** The previous 32-step preference is superseded by fractional geometry, aperture and full-caller counterexamples. Retain the single existing production implementation, unchanged independent load/travel admission, release behavior and XY clearance. All added models and policy alternatives are host research; this milestone adds no firmware execution or SRAM cost.

The next software question is whether a small contact-validity witness distinguishes physical contact from these complete-caller nuisance cases without excessive false rejection or additional physical load. A repeat with a similar result is not sufficient by itself: repeatable time disturbances and reference shifts already challenge that assumption. Any new witness must run through the same actual caller/commit/save path, keep reference and candidate on the same physical time process, retain aborted cases and respect the independent motion budget. Do not select thresholds from these few synthetic disturbances or introduce a production stiffness selector.

In parallel, empirical closure requires existing time-stamped raw acquisition/motion traces, including quiet windows and load/unload direction changes, to constrain conversion timing, local stiffness, relaxation, play and nuisance spectra. Those parameters remain unknown here. This model is more explicit and harder to satisfy accidentally; it is not yet a calibrated digital representation of an RFx000. Additional arbitrary synthetic sweeps cannot supply the missing observations. Hardware experimentation remains subject to separate owner authorization.

The focused research workflow now runs the analytic/dynamic point, scaled-caller and dynamic-caller jobs when their relevant inputs change. Earlier completed interval/grid/retry scripts and unique evidence remain in Git, without rerunning all historical sweeps for every new model edit. Canonical AVR, native/CMake/pair and active supplemental qualification remain separate obligations on the consolidated draft.

## Earlier software baseline

Before this experiment, PR head `e070b17bd653f1c827a76c30ed4c1a538e8a026a` / tested merge `04efc52833fced5bc1ce11d9b4c478a679ea780b` passed canonical [#1816](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47082073388), native/CMake [#252](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47082073417) and supplemental [#772](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47082073462). Downloaded canonical/native archives match SHA256 `9113927125c89e1e4aad150166cd4346e7fdfbb4be5b3d0918e6780304efe8bc` / `6626de7047805056f30ba593b9cb5dbb67f79f889a9748217cbbee21f797f7ab`; both summaries have no failures and identify that exact merge. The native pair report resolves all differences; it does not assert byte-identical images.

The isolated experiment synchronizes target `f132031fb7721a3e4e367095e3a0248ebffcb981` in `d1bafb744a6bb78c05f0d295df5ae423d04f9b52`: four nonoverlapping print-core proof files copied at exact target blob SHAs, no scan production edit. New experiment and integration checks must be recorded separately from the green predecessor.

## Qualified research checkpoint and later target synchronization

The consolidated research head `ae54fb0f7440ec0c6b6c750db0b120be09f45b9c` passed canonical [#1823](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47094688851), native/CMake/pair [#259](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47094689042) and supplemental [#779](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47094688856) against target `f132031fb7721a3e4e367095e3a0248ebffcb981`, exact tested merge `760be4cd7d00034720b97ccfbfab6c31b7a5789e`. [Research #28](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47094678256) reproduced all three raw result files byte for byte on the actual ae54 push. The [compact integration evidence](../../research/scan-model-integration-ae54fb0f.json) retains exact artifact identities and resource/image comparisons. Both canonical and native image families match their own green predecessor; cross-toolchain pair differences are resolved rather than byte-identical.

During those checks, the production owner advanced the target to `75b8538e3a94385f75a7a55375e0eec4e54f1fd5`. Its only production source delta is the separately qualified CMP-continuation admission in `HAL.cpp`; the accompanying hardware chronology and replay proofs are owned by Task0032/0039. The scan synchronization carries 28 nonoverlapping target paths at exact blob identities. The sole overlap, `tests/task0032-long-wait.py`, preserves the target's complete new CMP checks and the scan candidate's existing acquisition-mode mocks; its local host/UBSan diagnostic passes 61670 uninterrupted vectors and the original wait/stop/service controls. No scan algorithm, research plant or source actually consumed by the model experiments changes. The broad scaled-caller provenance inventory also lists unused HAL source, whose identity necessarily changes; neither timed model consumes it. The host plant still idealizes pulse scheduling and does not thereby qualify the new real ISR chronology. The earlier green merge must not be relabelled as evidence for this new combination; current exact integration checks are recorded in [draft #128](https://github.com/Nibbels/Repetier-Firmware/pull/128).
