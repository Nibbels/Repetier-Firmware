# Beta scan versus Community and the archived N1/N2 kernels

## Result and evidence boundary

The selected beta produces well-founded heights in the accepted cases of this
finite model corpus and refuses the old contactless wave counterexample. It
does not establish universal superiority over Community. The eight-digit noise
case exposes a substantial availability loss: Community and N2 finish 100
points, whereas beta stops after one accepted point without its initial gate,
or waits to the gate timeout without approaching. The softer 73-ms relaxation
case also takes longer than Community. Quiet-case accuracy was already good in
the archived implementations.

This comparison reads retained results; it runs no new sweep. The final beta
bundle is [scan-beta-dynamics-results.zip](../../research/scan-beta-dynamics-results.zip):
46 local host cases, actual capacity-24 production source, 697 accepted points
out of 1436 requested diagnostic point slots, and 15 complete runs. These are
deliberately selected controls/challenges, including expected refusals and
repeated controls, not a population success rate. The bundle is local evidence;
canonical CI and actual hardware qualification are separate.

The historical sources/results are unchanged:

- Community `community_development` at
  `49a60a97eefb5dbd5b5eeea4344f090979c2d070`, executed in the actual archived
  [Community comparison](../../research/scan-community-comparison-results.zip).
  This does not identify the owner's installed binary.
- N1 is the qualified predecessor's one-fresh-sample point decision. N2 changes
  that predecessor's post-move window to two fresh values; it retains its old
  coarse/fine endpoint algorithm. Both are in the actual
  [pressure-window archive](../../research/scan-pressure-window-results.zip).
- The [hinge archive](../../research/scan-hinge-fit-results.zip) retains those
  same trajectories and Community reference; it is not another execution of
  a fitted beta. Its N1/N2 result objects and Community rows match the previous
  archives exactly. N1's original full JSONL is byte-identical across archives.

The earlier [Community report](community-scan-comparison.md) and
[window report](pressure-window-research.md) retain their original conclusions
and negative evidence. Their use of "current" means the predecessor, not beta.

## What is actually comparable

The plant header is byte-identical across all three archives and beta:
SHA-256 `a7f8d27d9d9dec4df876abeb8687dd9771c15be58cf7cb2ba92bc345765c1827`.
For the four quiet controls and the original noise/wave controls, these inputs
match:

| Input | Matched value |
| --- | --- |
| Z calibration / physical event interval | 1280 steps/mm; 200 us per ideal step, clock advances before displacement |
| Initial commanded and actual Z | +1000 um, unloaded, zero compliance-memory state |
| Fixed relaxed surface | -499.609375 um; initial physical gap 1499.609375 um |
| ADC aperture / initial signal | 125 ms; 500 digits unloaded; compression decreases digits |
| Measurement physics | Same integrated raw signal and quantization; no motor inertia or bus duration |
| Nominal clearance / admitted depth | 200 um; 0.8 mm below the scan coordinate origin |
| Single-shot foreground service | 1-ms service, dispatch at most every 10 ms or on completed result |
| Relaxation controls | Stiffness 65.536 or 131.072 digits/um; relaxed fraction 0.5; tau 73 ms |
| Original noise / wave | Noise amplitude 8, 73-ms bins, seed 7; wave amplitude 12, period 1700 ms |

Both implementations begin without a valid ADC result. Community then runs
its real continuous/held-register acquisition; N1/N2/beta run their explicit
single-shot controller. Different measurement and motion trajectories are the
algorithms under comparison, not changes to the plant.

The four beta quiet runs additionally execute the new unloaded stability gate
before their first point. Its 10.330 s is reported separately. At the point
kernel's entry beta consequently already has acquisition history; subtracting
the gate does not recreate the predecessor's cold ADC start. Later points also
start at different algorithm-produced clearance positions: beta clears from
the actual release coordinate, while its fitted mark is a distinct value.
Both retain mechanical/ADC state between points. No repositioning or hidden
reset was inserted to make trajectories coincide.

The beta fixture uses a uint32 timestamp near wrap; an explicit clock-zero
control gives identical elastic marks, motion count and elapsed time. Physical
noise/wave time is the same independent plant clock, not the wrapped firmware
timestamp. Existing nonzero-prelude controls are not paired: the archived
31/62/93-ms cases advance acquisition during the prelude, while the beta
17.310-s-and-longer phase controls begin acquisition afterward.

## Quiet accuracy and time

Every entry below completes all 100 points and clearance. Times are seconds
of simulated point work, including preparation and withdrawal/clearance, with
no XY, homing, heating, full-caller retry policy, mesh storage, ISR timing or
AVR computation-time estimate. The beta gate is not repeated at each point.

| Matched physical model | Community | N1 | N2 | Beta kernel | Beta gate + kernel |
| --- | ---: | ---: | ---: | ---: | ---: |
| Elastic, K=65.536 | 1057.3934 | 399.9860 | 571.4630 | 551.5508 | 561.8808 |
| Elastic, K=131.072 | 1057.3934 | 321.8120 | 454.2020 | 428.8506 | 439.1806 |
| Relaxation 73 ms, K=65.536 | 954.6994 | 477.6440 | 766.3890 | **1066.1060** | **1076.4360** |
| Relaxation 73 ms, K=131.072 | 1058.0434 | 399.9860 | 767.5500 | 756.0508 | 766.3808 |

Beta is shorter than Community in three of these four runs, but longer in the
softer relaxation case. It is longer than N1 in all four. There is no single
speedup factor justified for a complete bed scan. In the slow beta case the
mean of points 2-100 is 10.6293 s, versus Community's 9.4243 s and N2's 7.5964 s;
the difference is not merely the one-time drift gate.

One narrower start-matched check is available without a new run: the first 20
archived elastic K=65.536 points versus beta's existing `clock-zero` 20-point
control. All start at physical/firmware time zero, with the same unloaded plant
and no valid ADC result. Completion times are Community 220.6184 s, N1
83.3140 s, N2 120.3110 s and beta 115.3888 s. The beta control deliberately
omits preflight; that is a diagnostic condition, not a firmware option or a
forecast of whole-scan time. Requested future points do not enter the kernel,
so taking the already-recorded 20-point archive prefix changes no execution.

All 400 accepted beta quiet heights are within 0.390625 um of geometric truth.
N1 and N2 give +0.390625 um at every quiet point. Community gives the same,
except one +1.171875-um point in the stiffer relaxation case. The chosen surface
lies exactly halfway between motor steps; beta can round to either neighboring
step. This quantization-specific result establishes no physical accuracy gain
and no general submicrometre bound. Across the complete beta corpus, the 697
accepted heights range from -0.390625 to +1.171875 um, while rejected or
unattempted points have no height and are not assigned zero error.

## Noise: acceptance and availability must stay separate

The original eight-digit noise case shares the same plant, geometry, seed,
aperture and initial physical time. The gate-free beta row isolates its point
kernel; the gated row represents the actual initial admission policy.

| Original noise case | Completed / requested | Contactless accepts | Accepted error range, um | Time to reported boundary, s |
| --- | ---: | ---: | ---: | ---: |
| Community | 100/100 | 0 | +0.390625 to +4.296875 | 1057.1204 |
| N1 | 100/100 | 1 | +0.390625 to +116.796875 | 423.8378 |
| N2 | 100/100 | 0 | +0.390625 to +1.953125 | 588.4922 |
| Beta point kernel, no gate | 1/100 | 0 | -0.390625 at the one accepted point | 16.7076, then retry request |
| Beta with gate | 0/100 | 0 | No accepted height | 600.0000, Drift abort, zero moves |

The short beta time is a refusal boundary, not a fast 100-point scan. The
single accurate accepted point cannot establish better accuracy than N2's
complete 100-point result. The conservative gate and fit protect acceptance
at the cost of availability under this disturbance. The harness stops at the
first retry request; it does not execute HBS recovery or declare that the
eventual full caller must abort.

The additional `owner-quiet-noise` case uses amplitude 1 instead of 8 with the
same deterministic noise law. With the gate active it completes 100/100:
10.330 s preflight, 551.5508 s kernel, accepted errors -0.390625 to +0.390625 um,
zero contactless accepts. This is a useful low-noise control inspired by the
owner's warm display variation of approximately +/-1 digit. It is not a
measured raw stream, and an observed display range does not identify the ADC
noise spectrum. No archived Community/N1/N2 amplitude-1 pair exists, so it is
not used for a cross-version speed or accuracy ratio.

## Wave, drift and other robustness evidence

In the original wave control, Community accepts one contactless point at
+1461.328125 um, N1 two at +1396.484375 to +1494.140625 um, and N2 one at
+1387.109375 um before retry. Beta's gate-free kernel accepts none and requests
retry after 11.2512 s; with preflight it makes no movement and reports Drift
after 600 s. This supports a concrete improvement in refusing this false
surface, not improved scan completion under arbitrary vibration.

The beta's five preflight noise/wave/combined/constant-drift challenges all
remain rejected. Its separate +4/-4 digits/s drifts are not the owner's
convergent warmup law. The caller tests separately cover a five-minute
convergent signal and successful resumption; these are distinct experiments.
The fixed late-release pulse remains at its original physical times: the
gate-free beta refuses, while the gated run completes ten points after its
different timeline. That is not rejection of the same time-aligned event.

Fixed unloaded offsets -600, +500 and +700 give identical elastic marks.
Softer compliance is now observable with the 24-position trace, but 211-ms
relaxation and combined disturbances still refuse all or most requested points.
The six-phase noise/combined repetition sets contain no two complete training
runs; therefore they establish no frozen-correction, between-scan stability
result. Their accepted prefixes must not be independently centered and
presented as successful repeated meshes.

Beta retains the explicit acquisition/freshness, raw overload, bounded
movement, completed-clearance publication and durable error handling developed
after Community; see [implementation](beta-scan-implementation.md) and
[caller tests](beta-caller-tests.md). Those are concrete software contracts.
The older full-caller N1/N2 mesh cases, including bad saved wave grids, are
retained separately and have not been replaced by this single-position corpus.

## Peak load and physical limits

These are instantaneous plant peaks expressed in **model digits**, not ADC
means or newtons. No downward hanging-load calibration is applied to upward
bed contact.

| Quiet 100-point model | Community peak | N1 = N2 peak | Beta peak |
| --- | ---: | ---: | ---: |
| Elastic, K=65.536 | 947.200 | 2636.800 | 2636.800 |
| Elastic, K=131.072 | 1894.400 | 5273.600 | 5273.600 |
| Relaxation 73 ms, K=65.536 | 936.023 | 2549.692 | **3859.328** |
| Relaxation 73 ms, K=131.072 | 1872.045 | 5099.383 | 5099.383 |

The minimum compression target needed for a supported unloading fit is a
deliberate acquisition change. The softer relaxation series exposes an
additional peak relative to N1/N2, not merely retention of the old peak.
Its first-point beta peak is still 2549.692; the larger peak occurs later.
In the softer elastic control the first-point peaks are 281.6 for Community
and 2636.8 for beta; a series maximum alone hides that initial difference.
The plant contains no deposited filament layer, adhesion, thermal geometry,
frame inertia or permanent sensor deformation. These peaks cannot prove
residue removal, mechanical safety or final first-layer gap accuracy.

## Independent data checks

All three historical ZIPs passed member CRC verification. Historical rows were
read from those actual ZIPs, not reconstructed from prose. Every beta row's
count and `elapsed = preflight + kernel` sum and all 697 rounded geometric
errors were independently recomputed. The 14 source hashes in the final
manifest match the local source. Removing only `owner-quiet-noise` from the
46-row JSONL reproduces the earlier 45-row file byte-for-byte, SHA-256
`6a55c100903f48f81a0b7c945463f204bcedda1e78e3be2b07d3342c88876c94`.

Final local evidence identities:

```text
observations.jsonl  220fb626d0f0e0542ec79a5260e2b6eb0ae788b21e2192d83fcc784d7566d4d4
manifest.json      b196cf6d3866774d35f3414eceb11ec6b040e302b93d8fa35c09d4f5b0c93a70
summary.json       b847495cfdd5f536ff82401653ed50b05308763871a837b3a3bf4abe3269a128
ScanProbe.cpp      924485207ac97be45638a1ae1b005db020424f3743a4420a6c4974f2e31b849b
PressureMeasurement.h 2afbb897d5a41ce3979378fef12b348371973483ebbe9b79541dfbad31f2fa3f
```

The practical decision is to try the beta for its supported contact estimate
and stricter admission while retaining these explicit failure cases. Hardware
data must establish whether the machine lies in the quiet region, whether the
gate/fit rejects ordinary operation too often, and whether accepted complete
meshes retain their common reference across real warmups and repeated scans.
