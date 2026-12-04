# Community HeatBedScan versus the current scan candidate

This comparison addresses geometric accuracy, time and robustness for the
owner's fine first-layer use case. It compares pinned source, retained
full-caller evidence and a separately scoped direct probe-core experiment.
It does not equate step resolution with physical accuracy or completed
software tests with printer acceptance.

**Result:** both kernels reach essentially the same fine endpoint in the four
quiet 100-point controls. The current kernel takes about 50-70% less modeled
time, with about 2.7-2.8 times the series peak force in model digit equivalents.
The additional noise control is a material counterexample: Community's
maximum geometric error is 4.296875 um, versus 116.796875 um for the current
kernel, which accepts one point without contact. Even ideal global correction
leaves +/-58.203125 um in the current sequence. Improved fault handling does
not yet establish improved physical signal robustness or the provisional
+/-10-um total first-layer goal.

## Source identities and scope

- Historical `community_development`:
  `49a60a97eefb5dbd5b5eeea4344f090979c2d070`, commit "update version",
  2025-10-25. This is the branch head read for this comparison, not a verified
  identity of the owner's installed binary.
- Qualified scan candidate:
  `bc7f925f306b07f089607f56139d8043d3101ff7`, tested merge
  `c6989e52535cd021bd58a8f471a959b9b924f0d9` against target f4.
- The new comparison uses historical source only in an isolated host
  harness. It restores no legacy firmware path or production selector.
- Direct comparison source:
  `ac199669bfa991791fa1fe20677563ddf147b341`,
  [Research #33][comparison-ci]. All five research jobs passed. The actual
  comparison archive was downloaded, source-bound and independently checked.
  Its 12 existing firmware/model input blobs equal the qualified bc7 inputs;
  the two new input blobs are the host comparison driver and generator.

The [source and previous-timing audit](../../research/scan-community-source-comparison.json)
retains old source SHA256/Git blobs, actual qualified build-header identities,
the existing current-candidate raw outcomes and the previously archived
single-mechanism timing controls. Those older controls are not measurements
of Community.

## What changes, and what remains the same

At the common factory Z configuration, 80 full steps/mm times 16 microsteps
gives 1280 steps/mm, or 0.78125 um per commanded step. Runtime calibration
may differ; this is not a measured physical step accuracy.

| Property | Community | Current candidate |
|---|---|---|
| Default raster spacing | 20 mm | 20 mm |
| Configured start lift | 1 mm | 1 mm |
| Coarse approach base increment | 20 um | Same base, request up to three increments |
| Coarse request at 1280 steps/mm | 25 steps = 19.53125 um | 75 requested steps, then independently limited |
| Unloaded example at local idle 500 digits | 25 steps | 73 admitted steps = 57.03125 um |
| Fine approach | 4 um configured, 5 steps = 3.90625 um | Same |
| Final fine release | At least one step, slow retreat divided by 8 | Same |
| Final release increment at this calibration | 0.78125 um | 0.78125 um |
| Contact / release bands | Outside +/-10 / strictly inside +/-5 digits | Same |
| Local zero before each point | Present | Present, with explicit fresh-window and idle-range admission |
| Interpoint retreat | RF1000/v2 0.2 mm, RF2000 0.1 mm | Same |
| Fast / slow / idle wait constants | 1 / 100 / 250 ms | Same |
| Stored endpoint | Commanded Z after fine release | Same endpoint type, held pending successful retreat |

Sources: [old board defaults][old-board], [old HBS phases][old-hbs],
[current settings][new-settings], [current probe][new-probe].

The 73-step example follows the current independent approach budget:
min(8000 local headroom, 9500 corrected-digit headroom) minus 512 reserve,
then multiplication by 1280/131072 and truncation. The 131072-digits/mm
conversion is a provisional design model, not an empirically established
stiffness bound. A larger admitted increment can change penetration and
peak force even when the final stored Z is unchanged.

### Accuracy conclusion from source

Both versions already have sub-micrometre **command quantization** in the
final release at the stated configuration. Under a stationary monotone
release curve and valid settled readings, the first accepted endpoint
discretizes the threshold crossing within one final step. It is not the
midpoint of a measured interval, and the threshold is not automatically
the true zero-force bed surface. Therefore neither version is established
as +/-0.390625 um physically accurate.

The remaining compression associated with a five-digit band depends on
the unloading force-displacement relation; drift, noise, relaxation and
play add other terms. The owner's 1-kg hanging measurements constrain an
approximate force scale, not that displacement relation. No numerical
"times more accurate" factor follows from the unchanged fine step.

Both matrix preparations copy edge heights and compute extrema; they do
not subtract a mean or otherwise remove common bias from original points.
Thermal whole-mesh shifts can change a common reference but cannot reduce
error PTV. In a valid interior cell without overflow, both use two-stage
linear integer interpolation with the same additional <2-Z-step truncation
bound. The current implementation also validates coordinate spans, clamps
boundary positions and uses products sized for the accepted domain.

The [first-layer budget](first-layer-accuracy-budget.md) therefore applies to
both: a provisional +/-10-um total remaining-gap objective, with a provisional
+/-5-um scan-node allocation. A single optimal global correction can remove
the common error but leaves half the error PTV. Default 20-mm sampling does
not bound unseen curvature between nodes.

## ADC acquisition and the speed/quality tradeoff

The old source writes `0x8C`. Its comment says single mode, but the
[ADS1100 configuration definition][ti] makes SC=0 continuous conversion.
The new source uses `0x1C` and `0x9C` for explicit single conversions.
Both retain 16-bit output, nominal 8 samples/s and gain 1. This changes
measurement timing and attribution, not ADC code resolution.

Community's `readAveragePressure` reads the result register 15 times, each
after a 15-ms delay, and accepts a range smaller than 15 digits. The 225 ms
of explicit delays are not 15 independent conversions. With a fixed 125-ms
conversion period and zero bus/CPU time, the 210 ms from the first to last
read sees two or three distinct result-register values, depending on phase.
Repeated register values receive repeated weight.

The candidate's baseline/retreat window uses three accepted different
conversions. A step decision uses one fresh conversion whose start is after
the requested settling deadline. A one-sample result named `Stable` is not
a multi-sample demonstration of a quiet physical signal: its range is
necessarily zero. Old averaging can smooth some disturbances; new freshness
removes ambiguity about which held register value and position were used.
Neither mechanism alone establishes universally better noise rejection.

Analytical components, not measured full-point durations:

| Component | Community | Candidate with nominal 125-ms conversion |
|---|---:|---:|
| Successful average/window | 225 ms explicit delays plus bus/CPU | Three actual conversions; 375 ms of acquisition |
| New coarse decision after a move | 1 + 225 = 226 ms explicit delays | 1-ms settling + 1-ms admission spacing + 125 ms = 127 ms |
| New fine decision after a move | 100 + 225 = 325 ms explicit delays | 100 + 1 + 125 = 226 ms |

These are not interchangeable complete latencies. Existing ADC phase,
dispatch, motion, bus time, retries, baseline and retreat remain relevant.
The candidate first polls status after 120 ms and then every 5 ms, with a
200-ms timeout; a faster converter therefore does not automatically publish
after its shorter physical conversion duration.

Speed is expected to benefit from larger bounded coarse increments, faster
coarse release, sample reuse only across motion-free transitions, and local
retry instead of repeated homing for transient instability. Fresh baseline
windows can cost more acquisition time. The net whole-HBS factor is not
the ratio of ADC read counts or coarse increments.

## Robustness: concrete changes and remaining uncertainty

| Mechanism | Community | Current candidate | Supported assessment |
|---|---|---|---|
| Acquisition validity | Status register and transfer result not checked by the immediate DMS reader; no conversion-start timestamp | Transfer success, configuration, busy state, timeout and age checked; start/read timestamps | Better explicit rejection of invalid or incorrectly attributed data |
| Point preparation | Local mean already present; normal point window lacks the initial scan's separate idle-range check | Requires fresh stable local preparation and allowed idle range at every point | Stronger admission, not a newly invented local zero |
| Temporary instability | Point retry can lift, home Y/Z and return | Same-place preparation retries, then bounded deferral/revisit of missing cells | Better isolation and less unnecessary homing for that failure class |
| Sensor fault | No separate status from the old immediate reader | Contact faults abort; bounded recovery is admitted only at caller-established clearance | More precise failure handling; no approach during recovery |
| Pressure/motion protection | Travel limits and a general pressure emergency stop already exist | Explicit per-probe corrected/relative limits and headroom reserve; guarded motion returns actual completion | Stronger software admission; physical stiffness/peak-force limits remain uncalibrated |
| Point publication | Cell written before retreat; failed retreat averaging can still fall through to XY queueing in that dispatch | Publish only after successful retreat/window, before advancing XY | Concrete sequencing correction |
| Abort follow-up | Lift attempted, then homing; heaters switched off afterward | Heaters off first; homing depends on completed lift and fault class | Error cause constrains subsequent movement |
| EEPROM publication | Valid marker written before payload; HBS cannot use a returned write status | Invalidate and verify first, payload next, valid marker last; propagate errors and validate load geometry | Better data integrity; not a whole-payload checksum or universal power-loss-atomicity proof |
| Extruder interaction | General scan-time manual movement guard exists | Additionally drain motion/Advance, turn all E motors off, guard relative E entry points around waits | Removes active holding-drive contribution; passive filament forces remain |

Primary code references:
[old acquisition][old-adc], [old local zero/retry][old-hbs],
[old point/retreat sequencing][old-publish], [old storage][old-storage],
[new acquisition][new-adc], [new pressure windows][new-pressure],
[new admission budget][new-budget], [new HBS][new-hbs],
[new storage][new-storage], [new movement entry points][new-printer].

The old code is not described as having no limits or no local zero.
Conversely, stronger error handling is not a measured improvement in
physical noise rejection, real repeatability or complete-scan success rate.
The larger new coarse movements can excite a different mechanical response.
Quiet stable values can still be biased, and a prior genuine contact does
not bound the height of a later release.

## Retained full-caller results for the current unmodified policy

The prior 63-case tables combine three research landing policies. For the
current code without a landing experiment, the relevant subset is
`observe` with policy `old`, **21 cases**. The word `old` here means the
unmodified current probe request; it never means Community source.

| Current reference result | Value |
|---|---:|
| Complete saved grids / attempts | 15 / 21 |
| Aborted attempts | 6 / 21 |
| Saved grids within ideal +/-5-um node remainder | 6 / 15 saved, 6 / 21 attempts |
| Within ideal +/-10-um remainder | 7 / 15 saved, 7 / 21 attempts |
| Worst absolute saved node error | 1493.359375 um |
| Worst ideal remainder after global correction | 746.484375 um |

Four quiet elastic/relaxation cases have a spatially common +0.390625-um
error and zero PTV. Three noise cases have ideal remainders 1.5625, 6.25 and
2.34375 um. Eight saved wave cases remain counterexamples. These deliberate
stress cases are not a statistical printer population. The separate
late-release challenge still has a 12.109375-um ideal remainder and is
outside the 21-case denominator.

The four archived quiet full-caller model times are 418.283, 342.860,
497.372 and 418.272 s for 100 points. They use modeled 125-ms acquisition,
200-us Z steps and idealized XY/homing. Their source is the retained
`7612ca456e7c5b1527e39029822461ee776fae82` experiment, with equivalent
consumed probe inputs established by later integration audits. They are
neither new runs on bc7 nor Community speed comparisons.

## Direct paired probe-core experiment

The [actual CI audit](../../research/scan-community-comparison-ci.json) binds
[Research #33][comparison-ci], its exact source, the downloaded comparison
archive, all input blobs and independent arithmetic checks. The unchanged
[permanent ZIP](../../research/scan-community-comparison-results.zip) includes
complete per-point JSON/JSONL, source provenance, generated source includes,
the host binary and job output. This is a new focused host experiment, separate
from the earlier offline first-layer post-processing.

The narrow comparison executes the historical point functions extracted
from pinned RF.cpp and the current ScanPressure/ScanProbe/StrainGauge
implementation on the same independent timed plant. The historical ADC
runs continuously and holds its most recent completed result. The current
ADC retains its actual single-shot controller. The adapter does not replace
old register reads with new conversions.

The comparison begins at commanded Z=+1000 um with a relaxed surface at
-499.609375 um: the actual initial free distance is 1499.609375 um. A
configured 1-mm lift is not a 1-mm physical gap in this chosen frame.
Following points retain plant/ADC state and start after the previous point's
measured endpoint plus the same 0.2-mm nominal retreat.

The experiment reports preparation, measurement and retreat separately,
plus the first point and the subsequent continuous point series. It is not
a complete old/new HBS run: heating, XY travel, homing, full-caller retries,
matrix preparation, EEPROM and AVR/ISR/bus execution costs are outside it.
Force maxima are model digits, not calibrated nozzle forces.

### Fixed comparison conditions and fidelity checks

The shared conditions are 1280 steps/mm, a 200-us ideal step interval,
125-ms ADC apertures, unloaded code 500, compression polarity -1 and a
200-um retreat. The actual RF1000 source defaults admit 0.8 mm of maximum
scan depth in both arms. This is not the 1.3-mm setting used by the earlier
full-caller research fixture. Current foreground acquisition service advances
in 1-ms ticks; its point dispatcher advances every 10 ms or when a result
becomes available. I2C bus duration is zero in both adapters.

Both arms start without a valid ADC result; acquisition, clock and physical
state persist between points. The historical adapter implements continuous
conversions with integer-microsecond completion boundaries, immediate restart
and a held quantized register. Its 15 register reads do not trigger 15 new
conversions. Both arms use the same physical integrator and quantizer.

Nine historical functions are extracted byte-for-byte, including acquisition,
averaging, local limits and all four approach/release helpers. The current
probe and gauge bodies are also unmodified. All three historical files,
14 current inputs, nine extracted historical functions and five generated
includes have independently checked hashes. In the first Community smoke
point, 1350 register reads consume 175 distinct result identities from 176
completed conversions; none occurs before the first valid result.

The 20 records comprise a smoke pair, four quiet 100-point pairs, one noise
pair, one wave pair and three extra single-point pairs with 31/62/93-ms
acquisition prelude. Analytic ramp and multiple-aperture checks qualify the
continuous-ADC adapter. Prelude controls vary acquisition timing, not the
chosen fractional geometric surface position. These deterministic cases
are not a sampled printer population.

### Quiet controls: similar endpoint, lower kernel time, higher peak

Every arm below completes all 100 points, including retreat.
K is model stiffness in digits/um; the relaxation cases have a 73-ms
relaxation time and relaxed stiffness fraction 0.5.

| Model | Community seconds | Current seconds | Time reduction | Community peak | Current peak |
|---|---:|---:|---:|---:|---:|
| Elastic, K=65.536 | 1057.3934 | 399.9860 | 62.17% | 947.2 | 2636.8 |
| Elastic, K=131.072 | 1057.3934 | 321.8120 | 69.57% | 1894.4 | 5273.6 |
| Relaxation 73 ms, K=65.536 | 954.6994 | 477.6440 | 49.97% | 936.0226 | 2549.6915 |
| Relaxation 73 ms, K=131.072 | 1058.0434 | 399.9860 | 62.20% | 1872.0452 | 5099.3831 |

This is about 2.0-3.3 times the throughput for the stated repeated-kernel
workload, not a measured whole-HBS speedup. Peak columns are instantaneous
physical-model force expressed in digit equivalents, not filtered ADC codes
or calibrated newtons. They must not be converted into a claimed nozzle
force using the owner's downward hanging-load calibration.

Every current quiet point has +0.390625 um geometric error. Community has
the same value except for one +1.171875-um point in the higher-stiffness
relaxation case. Its error PTV is then 0.78125 um and the ideal globally
centered remainder is +/-0.390625 um. In the other quiet series the fixed
+0.390625-um bias has zero PTV. This very favorable result is conditional
on the stated quiet model and fixed substep phase.

| Model | Community first point s | Current first point s | Community mean points 2-100 s | Current mean points 2-100 s |
|---|---:|---:|---:|---:|
| Elastic, K=65.536 | 22.0184 | 8.1048 | 10.45833 | 3.95840 |
| Elastic, K=131.072 | 22.3434 | 6.5568 | 10.45505 | 3.18440 |
| Relaxation 73 ms, K=65.536 | 21.6934 | 9.1368 | 9.42430 | 4.73240 |
| Relaxation 73 ms, K=131.072 | 22.9936 | 8.1048 | 10.45505 | 3.95840 |

In the elastic K=65.536 case, all preparation phases together take
47.5000 s Community / 66.7230 s current; measurement takes
982.1734 / 281.7630 s, and retreat 27.7200 / 51.5000 s.
The current preparation and retreat cost more, while measurement costs much
less. The first point's peak is 281.6 Community / 2636.8 current, about
9.36 times higher; later-point maxima are 947.2 / 1817.6. Across each complete
series in the table the peak ratio is about 2.7-2.8. Both views are retained
because a series maximum alone hides the first-point difference.

### Noise counterexample: successful completion with a false point

The owner subsequently identifies a possible useful effect of the higher
peak: displacement of soft residual filament. The current plant has no
such layer, so its peak comparison establishes neither that benefit nor
its opposite. Peak, dwell, temperature and material flow require distinct
interpretation. The [pressure-window follow-up](pressure-window-research.md)
records this hypothesis and separates continuous acquisition from temporal
averaging in the noise investigation. It is now complete in
[Research #34](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47177462617):
two fresh values per afterStep decision, with unchanged single-shot
acquisition, remove this fixed noise counterexample and improve all three
full-caller noise cases. In the 100-point noise kernel, maximum error falls
from 116.796875 to 1.953125 um; time rises from 423.8378 to 588.4922 seconds,
still below Community's 1057.1204 seconds. All previously good caller cases
and modeled peak loads are retained. The wave failures remain, including
one already-bad saved grid whose error PTV worsens. The original results
below remain unchanged; this is a host prototype, not a production patch
or proof that hardware continuous mode caused the original advantage.

The noise control uses amplitude 8 digits, 73-ms time bins and seed 7 at
K=65.536, retaining the same 125-ms acquisition aperture and all shared
conditions. It is an uncalibrated sensitivity case, not a measured RFx000
noise distribution.

| Metric | Community | Current |
|---|---:|---:|
| Completed points | 100/100 | 100/100 |
| Total kernel time | 1057.1204 s | 423.8378 s |
| Minimum geometric error | +0.390625 um | +0.390625 um |
| Maximum geometric error | +4.296875 um | **+116.796875 um** |
| Error PTV | 3.90625 um | **116.40625 um** |
| Ideal global correction | -2.34375 um | -58.59375 um |
| Ideal remaining maximum absolute error | 1.953125 um | **58.203125 um** |
| Remaining error with hypothetical correction limited to +/-50 um | 1.953125 um | 66.796875 um |

Current point index 33 (the 34th point) has measured Z=-490 steps and is
reported both measured and completed. Its geometric error and free gap
are each **116.796875 um**, while both release force and peak force during
the entire point equal zero. It is a **contactless false acceptance within
this model**, not a confusion between transient surface recovery and the
relaxed geometric surface.

The point sequence is on one flat surface; it is not an actually sampled
spatial mesh. The error PTV nevertheless shows why a constant height
adjustment cannot repair such inconsistent point results. The hypothetical
+/-50-um correction limit is only a comparison scenario, not a claimed UI
hard limit. Even unlimited ideal correction leaves +/-58.203125 um.

The result is enough to reject an unconditional claim of better signal
robustness. It does not estimate a real failure probability or establish
which kernel is better for every possible disturbance. Source inspection
shows a relevant tradeoff between old temporal averaging and the current
single fresh post-move decision; the comparison does not isolate a unique
causal contribution from every algorithmic difference.

### Wave control: retain the incomplete outcomes

With amplitude 12 digits and period 1700 ms, Community completes one point
and current completes two before the driver stops at a retry request.
The completed points are contactless in both arms. Their geometric errors
are +1461.328125 um for Community and +1396.484375 to +1494.140625 um for
current. Time to this boundary is 5.9954 / 9.7358 s.

Both records explicitly say `retry_requested_partial_series` and
`first_retry_request_no_recovery`, with `retry_requested=true` and
`abort_reason=0`. These are **not final HBS aborts or complete scan times**.
The adapter stops at the first failed helper. Historical HBS state 53
can additionally execute fine release after a failed fine approach; its
full failure timeline and retry-home policy are outside this adapter.
The successful quiet comparisons are unaffected by that scope difference.

### Actual CI and retained bytes

[Research #33][comparison-ci] runs on exact source ac199669 and reports
all five jobs successful. The actual comparison ZIP is 86844 bytes,
SHA256 `bfcccfd2543eff5142df560d363fa3cebc57d1eb1b4f619dc2ff7f4f68b5ba2e`,
matching GitHub's artifact digest. All nine extracted members were checked.
The other four jobs' success is reported separately from this archive audit;
their new artifacts were not additionally downloaded for this comparison.

The raw JSONL SHA256 is
`cb15285c058a57ead65b618fed63cb270457f1a6d2ee08bbb6e47348eb78791f`.
It is byte-identical to the final local diagnostic output, although hosted
GCC 15.2 and local GCC 14.2 differ. The JSON metadata correctly records
the hosted source commit and compiler. All 20 phase sums, counts,
geometric errors and global-correction statistics were independently
recomputed, including the negative noise point and partial wave sequences.

Passing this research job means that the fixed controls and counterexamples
are reproducible. It does not mean that all recorded points are accurate,
that the provisional first-layer target is met, or that a firmware image
has gained new hardware qualification.

## Decision

The geometry/command resolution is already comfortably finer than the
provisional 5-10-um budget in both implementations. The current candidate
has demonstrably better defined data validity, movement admission,
publication and storage failure paths. The current paired noise control
demonstrates worse accepted-height accuracy under one shared disturbance.
Uniformly improved physical noise response and complete-scan availability
are therefore not established. The quiet-model speed gain comes with a
higher physical-model peak load and cannot compensate for false good points.

Use the direct paired model result only for its stated kernel workload and
parameters. Keep false accepts and aborts visible when comparing speed.
Retain the known full-caller counterexamples; do not select a directional
witness, change a pressure tolerance or tighten the landing step solely to
make a timing/accuracy table look better.

[comparison-ci]: https://github.com/Nibbels/Repetier-Firmware/actions/runs/47146136978
[old-board]: https://github.com/Nibbels/Repetier-Firmware/blob/49a60a97eefb5dbd5b5eeea4344f090979c2d070/Repetier/RF1000.h#L777
[old-hbs]: https://github.com/Nibbels/Repetier-Firmware/blob/49a60a97eefb5dbd5b5eeea4344f090979c2d070/Repetier/RF.cpp#L842
[old-adc]: https://github.com/Nibbels/Repetier-Firmware/blob/49a60a97eefb5dbd5b5eeea4344f090979c2d070/Repetier/RF.cpp#L286
[old-publish]: https://github.com/Nibbels/Repetier-Firmware/blob/49a60a97eefb5dbd5b5eeea4344f090979c2d070/Repetier/RF.cpp#L992
[old-storage]: https://github.com/Nibbels/Repetier-Firmware/blob/49a60a97eefb5dbd5b5eeea4344f090979c2d070/Repetier/RF.cpp#L5184
[new-settings]: https://github.com/Nibbels/Repetier-Firmware/blob/bc7f925f306b07f089607f56139d8043d3101ff7/Repetier/ScanSettings.cpp#L22
[new-probe]: https://github.com/Nibbels/Repetier-Firmware/blob/bc7f925f306b07f089607f56139d8043d3101ff7/Repetier/ScanProbe.cpp#L159
[new-adc]: https://github.com/Nibbels/Repetier-Firmware/blob/bc7f925f306b07f089607f56139d8043d3101ff7/Repetier/StrainGauge.cpp#L5
[new-pressure]: https://github.com/Nibbels/Repetier-Firmware/blob/bc7f925f306b07f089607f56139d8043d3101ff7/Repetier/PressureMeasurement.h#L16
[new-budget]: https://github.com/Nibbels/Repetier-Firmware/blob/bc7f925f306b07f089607f56139d8043d3101ff7/Repetier/ScanApproachBudget.h#L7
[new-hbs]: https://github.com/Nibbels/Repetier-Firmware/blob/bc7f925f306b07f089607f56139d8043d3101ff7/Repetier/HeatBedScan.cpp#L350
[new-storage]: https://github.com/Nibbels/Repetier-Firmware/blob/bc7f925f306b07f089607f56139d8043d3101ff7/Repetier/BedMeshStorage.h#L9
[new-printer]: https://github.com/Nibbels/Repetier-Firmware/blob/bc7f925f306b07f089607f56139d8043d3101ff7/Repetier/Printer.cpp#L398
[ti]: https://www.ti.com/lit/ds/symlink/ads1100.pdf
