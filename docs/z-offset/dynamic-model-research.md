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

## Current software baseline

Before this experiment, PR head `e070b17bd653f1c827a76c30ed4c1a538e8a026a` / tested merge `04efc52833fced5bc1ce11d9b4c478a679ea780b` passed canonical [#1816](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47082073388), native/CMake [#252](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47082073417) and supplemental [#772](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47082073462). Downloaded canonical/native archives match SHA256 `9113927125c89e1e4aad150166cd4346e7fdfbb4be5b3d0918e6780304efe8bc` / `6626de7047805056f30ba593b9cb5dbb67f79f889a9748217cbbee21f797f7ab`; both summaries have no failures and identify that exact merge. The native pair report resolves all differences; it does not assert byte-identical images.

The isolated experiment synchronizes target `f132031fb7721a3e4e367095e3a0248ebffcb981` in `d1bafb744a6bb78c05f0d295df5ae423d04f9b52`: four nonoverlapping print-core proof files copied at exact target blob SHAs, no scan production edit. New experiment and integration checks must be recorded separately from the green predecessor.
