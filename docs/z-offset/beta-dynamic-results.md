# Active beta dynamic check — selected capacity24

This record belongs to the original synchronous beta. The [cooperative caller comparison](beta-cooperative-callers.md) is the current record and preserves changed noisy outcomes explicitly.

## Scope and evidence status

The active `tests/scan-beta-dynamics.py/.cpp` exercises the actual selected ScanProbe and StrainGauge implementation, extracted without token substitution. The independent `ScanDynamic::Plant` and its actual conversion-aperture integrator are unchanged: header SHA256 `a7f8d27d9d9dec4df876abeb8687dd9771c15be58cf7cb2ba92bc345765c1827`. Tests use real asynchronous gauge sequencing, freshness, discarded-window raw extrema, force protection, bounds and publication only after executed clearance. No production selector was added.

This report is a local host diagnosis. Canonical CI must provide the tested commit, actual archived stdout and linked AVR resources. Neither a passing host assertion nor the small numerical errors below qualifies hardware accuracy, runtime or a complete spatial mesh.

The corpus contains 46 deliberately selected cases and 1436 requested points. It reuses the previously researched stiffness, SLS, noise, waveform, drift and pulse laws. It is not a sample distribution of real printers. Each series stops at its first retry/abort, preserves its accepted prefix, and retains the complete requested denominator. Full HBS/ZOS retry, home, traverse and mesh-save integration is covered separately by the caller fixtures.

Physical truth is the constant `plant.surface() = -499.609375 µm` (−639.5 motor steps at 1280 steps/mm). The transient `freeSurface()` is logged but never used as truth. Initial command/actual height is +1000µm, every motor step advances time by200µs before moving, normal conversion aperture is125ms, service tick1ms, maximum normal dispatch gap10ms, idealized bus transaction time0. Clearance is200µm. No XY or new geometry oracle is supplied between repeated points; compliance memory persists.

Cases labeled `kernel` or `preflight=false` deliberately bypass the outer gate only in the fixture to diagnose the point algorithm under earlier disturbances. This is not a user-selectable firmware mode. The production caller retains preflight.

## Selected results

Selected capacity24 publishes697/1436 requested points and completes15/46 runs. There are zero published points without physical contact in this corpus. The maximum absolute published geometric error among accepted points is1.171875µm, occurring in the persistent1.5µm-play model. This conditional maximum is not an accuracy claim for the 739 uncompleted requested points or for hardware.

| Case | Accepted/requested | Bias µm | PTV µm | Kernel seconds | Preflight seconds | Physical peak, digit-equivalent |
|---|---:|---:|---:|---:|---:|---:|
| `core-elastic-65` | 100/100 | 0.382812 | 0.781250 | 551.5508 | 10.330 | 2636.800000 |
| `owner-quiet-noise` | 100/100 | -0.070312 | 0.781250 | 551.5508 | 10.330 | 2636.800000 |
| `core-elastic-131` | 100/100 | 0.390625 | 0.000000 | 428.8506 | 10.330 | 5273.600000 |
| `core-relax73-65` | 100/100 | -0.390625 | 0.000000 | 1066.1060 | 10.330 | 3859.328175 |
| `core-relax73-131` | 100/100 | -0.390625 | 0.000000 | 756.0508 | 10.330 | 5099.383097 |
| `soft-elastic` | 12/12 | 0.325521 | 0.781250 | 103.3818 | 10.330 | 2521.600000 |
| `soft-relax73` | 12/12 | -0.390625 | 0.000000 | 144.1494 | 10.330 | 2207.312149 |
| `play` | 20/20 | 1.171875 | 0.000000 | 115.7678 | 10.330 | 2587.648000 |
| `core-noise-kernel` | 1/100 | -0.390625 | 0.000000 | 16.7076 | 0.000 | 2636.800000 |
| `core-wave-kernel` | 0/100 | — | — | 11.2512 | 0.000 | 1920.000000 |
| `relax211-65` | 0/12 | — | — | 17.0804 | 10.330 | 2605.745356 |
| `relax211-131` | 1/12 | -0.390625 | 0.000000 | 23.7602 | 10.330 | 5211.490713 |
| `late-release-kernel` | 0/10 | — | — | 11.7938 | 0.000 | 2636.800000 |
| `late-release-gated` | 10/10 | 0.390625 | 0.000000 | 60.4198 | 10.330 | 1766.400000 |

The half-step physical truth explains the ±0.390625µm rounded marks in otherwise nearly exact static fits. For example, the unrounded elastic65 error stays below0.0065µm in this deterministic arithmetic model; it does not imply that actual RFx000 mechanics repeat to that precision. The slowest successful100-point kernel here is SLS tau73/K65 at1066.106s, excluding the initial10.330s gate. Contact depth needed for the1024-digit acquisition target and the return-curve support changes timing; the beta is not uniformly faster. The separate archive comparison reports the community/current predecessors without rerunning obsolete source-mutator generators.

The final quiet-range control changes only the deterministic noise amplitude to1digit; seed7, physical73ms bins, the elastic model and active preflight remain identical. It completes100/100, with10.330s preflight,551.5508s kernel time and ±0.390625µm rounded errors. It now has an explicit completion/geometric-control assertion. This is a synthetic interpretation of the reported approximately±1digit warm quiet range, not a measured raw trace or a newly calibrated noise spectrum. All previous45 observation rows remain byte-identical after this46th case is removed.

## Refusals remain explicit

- **Noise amplitude8, physical bins73ms:** the production-style preflight never accumulates the required quiet history and times out after600s, without approaching. Conditional point-only diagnosis accepts1/100 before a later point fails. Six fixed absolute-time phases accept1,0,0,14,6,0 out of20 each. Their small accepted errors must not conceal the lack of completed scans.
- **Wave amplitude12, period1700ms:** preflight also refuses600s of continued motion in the signal. Without that gate, the point algorithm reaches real contact but refuses before publishing. The former force-free waveform counterexample publishes no result in the new scan.
- **SLS tau211:** K65 accepts0/12; K131 accepts1/12. At the stopped point the read-only fit recomputation can return Ready, yet publication still fails. Executed endpoint−385steps minus256steps clearance gives the observed first-free coordinate−641steps. The recomputed roots −640.17035 and −640.38464 both round to−640, above that earlier first-free position; the point-bound guard therefore refuses the inconsistent static interpretation. A mathematically available hinge is not enough.
- **Fixed late-release challenge:** the original +8/−8/+8 signal law changes at absolute physical11200/20000ms, and was not retimed to favor or defeat the beta. Without preflight, the final plateau has492digits versus the508-digit baseline; publication is refused despite a Ready fit. With preflight, the changed acquisition timing avoids that same endpoint contradiction and10/10 points complete. This demonstrates that one fixed pulse timing is not a universal disturbance proof.
- **Combined SLS/play/noise/+1digit/s:** the gate refuses continued drift. Ungated repeated phase series publish no points. No constant-offset correction can be estimated from these empty series.
- **Constant ±4digits/s:** preflight aborts with the specific Drift reason after600s and zero Z moves. Point-only negative drift remains finitely bounded by trace capacity; the larger trace permits eight more upward moves and no publication.

The stop object records a read-only fit recomputation, not the recorded production failure cause. Cached extrema can belong to a prior successful window. Conclusions above additionally use the executed coordinate and the actual source guards; consumers must not interpret every `recomputed_fit_status=Ready` as a published point.

## Fixed offsets and repeatability

Elastic series with baselines−600,+500,+700digits produce identical20-point mark sequences. This checks invariance to those constant electrical offsets within the available force headroom. It does not merge distinct thermal/mechanical setups into a shared zero or prove invariance to preload near a raw ceiling.

The six noise phase runs have a0.446428571µm span among means of their accepted prefixes, but none completes. The first two declared training runs therefore cannot establish a frozen scan correction: `frozen_correction_um` remains null. Combined phase runs have no accepted points. The report neither independently recenters runs nor fits a plane to remove between-scan shifts. Hardware/global-mesh repeatability remains unmeasured.

## Capacity decision and retained counterexample

The original16-position trace was inadequate for K32.768digits/µm with relaxed fraction0.5/tau73ms. It overflowed while172.561digits of compression remained and published0/12 points. A controlled private capacity24 build needed21–22 positions and completed12/12 with a−0.390625µm rounded bias and zero rounded PTV. The physical peak and ADC maximum were unchanged. The only other changed case was ungated negative drift, which still refused and added31.25µm of upward travel plus3272ms. Every other complete observation row was identical.

The scan implementation selects 24, adding 32 bytes to the point array, with actual AVR resource acceptance still required. Pure pressure-service fit/oracle checks were expanded by its owner. This test then reran against the actual saved production24 header; each of the original45 observation rows exactly matches the private24 comparison after removing read-only counting fields. The final owner-range case is additional and does not change that capacity experiment. There is one maintained scan, no shipping capacity selector or fallback executor.

The historical16 overflow and exact hashes are preserved in `capacity-16-24-comparison.json` and `capacity-diagnosis-report.md`; complete private sources/rows are in `capacity-diagnosis/16` and `/24`. A copy of the exact active runner used during that diagnosis is retained and verified against its original source hash.

## Fault and clearance checks

ADC saturation/absolute overload, a relative9000-digit disturbance within the absolute range, disconnection after true contact and a permanently busy converter all abort without publishing. The no-contact80-digit pulse and no-contact wave also publish nothing. Actual sensor faults/overload are not softened into ordinary retry acceptance. For successful points the physical endpoint is free of force, executed motor position differs from the fitted mark, and repeated `retreat()` performs no extra lift.

The dedicated `scan-beta-probe.py` also passes all17 adversarial scenarios and96 landing/preload/stiffness controls with production24. Its intentionally unsupported curve still fails bounded at capacity; strong positive/negative raw excursions, discarded-window headroom, wrong-sign contact, shifted plateau, clearance fault and stable/timeout drift contracts remain intact. Those tests are separate from physical-model accuracy claims.

## What the model does not establish

The compliance is a massless nonadhesive SLS with one internal memory state, plus a persistent play operator. Its digit-to-displacement stiffness parameters are assumed sensitivity values, not measured RFx000 mechanical bounds. It has no inertia or resonances, extrusion-flow law, adhesive pull-off, temperature-dependent geometry, spatial bed texture, motor-position error or finite I²C service cost. The user's kilogram pull-down test supplies a force-signal scale under that mechanical setup; it does not calibrate these stiffness/time constants or prove scan-direction symmetry.

The Beta therefore has software evidence for bounded acquisition, fit support and publication guards, and useful synthetic accuracy controls. It still needs observed hardware curves and repeatability before claiming reliable first-layer geometry. Existing ±1-digit quiet observations are compatible with the gate's intent, but these tests do not turn one such observation into a full noise envelope.

## Artifact protocol

Default output emits one `SCAN_BETA_MANIFEST`,46 `SCAN_BETA_ROW` lines and one `SCAN_BETA_SUMMARY` under protocol `rfx000-scan-beta-dynamics-v1`. Full points, failures, source/extracted-include hashes and compiler version are included. `--output-dir` retains the exact equivalent plain JSON files; no repository file is written by the default test.

Final local production data: `beta-scan/dynamics-production24/`. The prior `dynamics-local/` directory remains the16-position historical baseline and must not be used as the current result.

Local compiler: `c++ (Debian 14.2.0-19) 14.2.0`.

| Final local artifact | SHA256 |
|---|---|
| `manifest.json` | `b196cf6d3866774d35f3414eceb11ec6b040e302b93d8fa35c09d4f5b0c93a70` |
| `observations.jsonl` | `220fb626d0f0e0542ec79a5260e2b6eb0ae788b21e2192d83fcc784d7566d4d4` |
| `summary.json` | `b847495cfdd5f536ff82401653ed50b05308763871a837b3a3bf4abe3269a128` |

Complete local host data: [scan-beta-dynamics-results.zip](../../research/scan-beta-dynamics-results.zip), 27822 bytes, SHA256 `221bc9bc6dfb8792e1074f4e8e37c0377e95d18d99e6a0382278ecb68595c88c`. This is the preserved local diagnostic, not a GitHub Actions artifact. Canonical CI repeats these exact versioned fixtures and records tagged raw rows in its own host log.

## Resource-sharing replay

The later shared-regression source preserves all accepted step marks, decisions, model times and peaks in this 46-case record. Its internal status mapping and tiny diagnostic floating-point changes are retained separately in [the resource-sharing report](beta-resource-sharing.md); the original archive above keeps its original source identity. The current 376-case numerical test and new raw record are bound to the selected shared source.
