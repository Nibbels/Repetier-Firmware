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

The software can now challenge assumptions that the old fixture made invisible. It cannot determine the actual stiffness, relaxation time, dead travel, sensor noise spectrum or permissible load of an installed printer without observations. The previously attached root-shift CSVs and reference screenshot are simulation results, not measured force or displacement traces.

Any later empirical comparison must retain conversion start/completion/read time separately from commanded and independently observed motion, raw digits before filtering, local zero windows, temperature and coordinate-frame changes. Fit parameters on complete time histories and reserve separate traces, surface positions and direction reversals for validation. Final released heights alone cannot identify multiple mechanical models with similar output heights but different internal loads.

Report failed and biased trials along with completed ones; distinguish local measurement error from consistency after rehoming; compare per-case maximum load and worst timing regression. Neither an average speed gain nor a lower global maximum establishes a robust improvement. No additional hardware work is authorized by this document.

For a fixed penetration held after a step, the excess SLS force contributes only the fraction `exp(-s/tau) * (tau/T) * (1-exp(-T/tau))` to a conversion beginning s ms later and lasting T ms. At s=100 ms and T=125 ms that fraction is 0.00000363 for tau=10 ms, but 0.12164 for tau=73 ms. This follows from the model's integral; it is not a measured printer coefficient. Post-settle values alone can therefore leave a fast transient stiffness poorly identified even when the final height fits well. Fit and validation must keep the distinction between the sensed interval and the unobserved peak.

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

The 2-um error band and 20-um free-gap flag are diagnostics, not newly qualified acceptance limits. All 40 incomplete time-dependent trials request recovery on their first point, before any landing cap is active. The raw complete-pair timing means include false successes; the summary also reports the separate, explicitly labelled diagnostic subset instead of silently discarding failures.

**No-contact counterexample:** cases 120-127 use a 12-digit, 1700-ms sinusoidal baseline disturbance. Every policy completes three points despite zero physical contact force. Case 122 returns a maximum height error of 1471.015625 um. This demonstrates that the point state machine can interpret a time-dependent nuisance as contact; it does not yet establish what the full HBS initialization, recovery and persistence do with the same waveform.

**ADC ranking reversal:** for tau=73 ms, relaxed fraction 0.5, K=65.536 digits/um, 125-ms conversion and 0.390625-um phase (cases 178/179), 25-um landing changes from 650.6 ms slower with trigger snapshots to 123.4 ms faster with the aperture. Three fine increments change from 775.4 ms faster to 256.6 ms slower. Both models return all points within 0.390625 um in these cases. A model correction can therefore change the optimization decision without changing the displayed accuracy.

Noise cases 182/183 are more severe: the aperture control completes three points within 0.390625 um; the snapshot control first completes a false point with 449.609375-um error and then requests recovery. Conversely, combined case 186 with the aperture requests recovery before any measurement, while snapshot case 187 completes three. Averaging is not simply an optimistic noise-reduction adjustment.

**Force-bound counterexample:** doubling instantaneous stiffness to 262.144 digits/um (cases 207/208) gives 10547.2 digits-equivalent peak contact load before the actual software reports overload. These are deliberately outside the provisional stiffness assumption. They establish neither that the printer has this stiffness nor that a sampled software threshold bounds continuous force.

**Current decision:** no landing candidate is selected. Preserve the existing force/travel/clearance protections. First establish contact validity through the complete caller and qualify the empirical mechanics/noise/frame assumptions; average acquisition-time gains do not compensate for unresolved false contact or increased peak load.

## Current software baseline

Before this experiment, PR head `e070b17bd653f1c827a76c30ed4c1a538e8a026a` / tested merge `04efc52833fced5bc1ce11d9b4c478a679ea780b` passed canonical [#1816](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47082073388), native/CMake [#252](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47082073417) and supplemental [#772](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47082073462). Downloaded canonical/native archives match SHA256 `9113927125c89e1e4aad150166cd4346e7fdfbb4be5b3d0918e6780304efe8bc` / `6626de7047805056f30ba593b9cb5dbb67f79f889a9748217cbbee21f797f7ab`; both summaries have no failures and identify that exact merge. The native pair report resolves all differences; it does not assert byte-identical images.

The isolated experiment synchronizes target `f132031fb7721a3e4e367095e3a0248ebffcb981` in `d1bafb744a6bb78c05f0d295df5ae423d04f9b52`: four nonoverlapping print-core proof files copied at exact target blob SHAs, no scan production edit. New experiment and integration checks must be recorded separately from the green predecessor.
