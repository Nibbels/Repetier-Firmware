# Fresh pressure windows after probe movement

The subsequent [continuous-fit second opinion](hinge-fit-research.md) reuses
these exact N1/N2 trajectories without changing any original result. It
separates additional ADC values from missing spatial support and selects A
on settled coarse withdrawal as the next acquisition experiment. Its passive
fit results do not replace the complete-caller results retained here.

## Owner question and bounded experiment

The owner asks whether the Community noise advantage comes from continuous
measurement and whether the current algorithm can inherit it. The owner
also points out a possible useful effect of the higher contact peak:
displacing soft residual filament instead of measuring its apparent height.

The qualified firmware candidate remains bc7f925f. The direct comparison
and its negative noise point are retained at e6107baf. This follow-up starts
as an isolated host experiment: no firmware, ADC configuration, pressure
limit or production selector changes.

The current gauge already acquires successive samples. Single-shot describes
explicit conversion starts, not a sensor read only once for the whole scan.
Its bounded trigger hold aligns acquisition with movement/settling. Hardware
continuous conversion, sustained acquisition, temporal averaging and contact
decision are distinct mechanisms.

The narrow host experiment keeps the current single-shot controller,
movement rules, plant, existing 20 comparison cases and all source constants.
It changes only the extracted host copy of ScanPressure::afterStep:

- N=1: unchanged reference, requiring byte-identical raw results to the
  retained comparison.
- N=2: average two different fresh post-settle conversions, with the existing
  pressure-window tolerance.
- N=3: average three such conversions with the same tolerance.

Reuse PressureMeasurement and the existing generators. Do not copy the whole
probe implementation, add a shipping selector, change the random seed or tune
the physical model to obtain an improvement. Compare accepted-height errors,
contactless accepts, incomplete series, total kernel time and peak load.
The existing 21 full-caller cases with the unchanged current landing policy
provide the next comparison: a repaired single noise seed is not sufficient.

The variants change the number of samples and enable a real multi-sample
range test. They also change decision time, future disturbance phase and
physical dwell. Their result is not a separately identified estimate of
averaging alone, nor of hardware continuous-mode acquisition.

The separate trace investigation reconstructs the local baseline, sample
starts/reads, phase transitions and commanded Z of the existing false point.
Hidden model force and geometry score the result; they never control the
candidate.

## Protection and qualification questions

The absolute overload check evaluates every raw sample. The local relative
limit and approach budget use the decision value supplied by ScanPressure.
For N greater than one, that value becomes an average. Keeping the same
protection source text does not prove identical protection semantics.

For example, baseline 500 and samples -7500/-7488 have range 12, below the
existing tolerance 15. The first sample reaches the local 8000-digit limit,
but their mean -7494 is only 7994 digits from the baseline. A transient
violation must also remain visible when an unstable window is discarded.
Any selected patch must retain raw/extrema-based protection and conservative
movement admission, together with finite retries and additional dwell review.

Freshness remains mandatory: only conversions whose starts follow the
settling deadline may enter a post-move window. A continuous-mode register
change cannot simply preserve single-shot timestamps. The ADS1100 does not
report a conversion identity or exact start timestamp for its held result;
ST/BSY stays set in continuous mode. Its nominal 8-SPS setting has a specified
6.5-11.5-SPS range, so 125 ms is not a guaranteed maximum conversion time.
Do not invent a missing observation from the physical model.

The existing baseline, retreat, sensor-fault, force/travel, service and finite
retry requirements remain independent. Passing research tests means the
stated cases are reproducible, not that every output is accurate or that the
model's disturbance envelope is a measured printer property.

## Higher peak and residual filament

The higher modeled peak is not automatically detrimental. A yielding or
viscous residual layer could be displaced by loading and leave a lower
apparent surface. That is a plausible owner hypothesis, not a demonstrated
benefit of the present comparison: the plant has no deposited polymer layer.

Peak alone cannot establish this effect. Residue temperature, viscosity,
contact footprint, loading duration, displaced volume and later unloading
matter. A very short force spike and a sustained load can have different
results. The final accepted height still needs a geometric justification;
mechanical deflection can disappear on unloading while displaced material
may remain displaced.

Keep the useful-load hypothesis separate from an instruction to raise force.
No new force target, dwell, material law or hardware experiment is selected.
The owner's observation does not calibrate the current stiffness model.

## Exact host experiment and actual CI evidence

The experiment is complete on source
`09c83cae18d88c2f76158b80ff4dc236799bed20`. All six jobs of
[Research #34](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47177462617)
completed successfully, including the new pressure-windows job. This is
focused host research, not a new AVR-image or printer qualification.

The [generator](../../tools/scan-pressure-window-research.py) changes only the
extracted host copy of `ScanPressure::afterStep`:

- N=1 retains `{1, 0, 1}`.
- N=2/3 use `{N, 0, uint16_t(probeSettings().pressureTolerance)}`, with the
  unchanged configured tolerance of 15 digits.
- Existing `PressureMeasurement` performs the mean, min/max range check and
  finite window retries. Baseline and retreat, single-shot conversion starts,
  movement, overload source text, settling and all plant parameters remain
  unchanged. The first-approach baseline-sample reuse also remains unchanged.

The job executes 20 original comparison records for each N, including the
unchanged Community arm, and the 21 current full-caller cases for each N:
**60 point-kernel records and 63 full-caller records**. The caller's policy
label `old` means the unchanged current landing policy, not historical
Community firmware. Its actual HBS/probe/acquisition/mesh-preparation and
save-admission paths execute with idealized motion and mocked storage; this
is not an EEPROM/reload or hardware run.

All six raw-result files match the final local diagnostic bytes. Both N=1
files also match the retained original references. The actual generated
point-kernel sources were checked: only the intended afterStep line changes.
Full-caller generated-source hashes are retained and checked against the
reference hashes; the temporary full-caller source bytes are regenerated by
the script rather than included in the archive. No other firmware/fixture
input changed; the maintained caller driver's metadata difference from its
older reference is explicitly recorded.

The actual downloaded artifact is retained unchanged as
[scan-pressure-window-results.zip](../../research/scan-pressure-window-results.zip):
479590 bytes, SHA256
`ae9e53f6dc0ab5c147df75d672995415000a0675ce0a559007524d09c0939d10`.
Its digest agrees with GitHub's artifact metadata. The
[independent CI audit](../../research/scan-pressure-window-ci.json) checks
57 archive members, 31 source bindings, all point geometry/count/time
summaries and all 45 saved caller grids from their original Z steps and final
coordinate frame. It also retains the six job conclusions. The other five
jobs' artifacts were not independently downloaded/audited in this new record.

### Point-kernel results

The original noise case keeps seed 7, amplitude 8 digits, 73-ms disturbance
bins, a 125-ms acquisition aperture and stiffness K=65.536. These are fixed,
uncalibrated sensitivity assumptions, not a measured printer distribution.

| Metric, 100 original points | Current N=1 | N=2 | N=3 | Community reference |
|---|---:|---:|---:|---:|
| Completed points | 100 | 100 | 100 | 100 |
| Contactless accepted points | 1 | 0 | 0 | 0 |
| Maximum absolute geometry error, um | 116.796875 | **1.953125** | 3.515625 | 4.296875 |
| Error PTV, um | 116.406250 | 1.562500 | 3.125000 | 3.906250 |
| Best globally centered remainder, +/-um | 58.203125 | **0.781250** | 1.562500 | 1.953125 |
| Kernel time, seconds | 423.8378 | **588.4922** | 763.0664 | 1057.1204 |

N=2 takes 38.85% more time than N=1 in this case, and 44.33% less time than
the original Community kernel. The point-kernel comparison excludes XY
travel, homing and complete HBS overhead. It is not a forecast of the owner's
whole-bed scan time. N=2's point 33 now has +1.171875 um error with physical
contact, but occurs at a different disturbance time; it does not demonstrate
rejection of the identical time-aligned impulse.

The four quiet cases retain 100/100 completions and +0.390625 um error at
every current point for all N. Times expose the extra dwell explicitly:

| Quiet model | N=1 seconds | N=2 seconds | N=3 seconds |
|---|---:|---:|---:|
| Elastic, K=65.536 | 399.986 | 571.463 | 742.940 |
| Elastic, K=131.072 | 321.812 | 454.202 | 586.592 |
| Relaxation 73 ms, K=65.536 | 477.644 | 766.389 | 1002.724 |
| Relaxation 73 ms, K=131.072 | 399.986 | 767.550 | 1003.756 |

All four modeled peak loads are unchanged across N: respectively 2636.8,
5273.6, 2549.69154863 and 5099.38309726 digit equivalents. The noise peak
also remains 2636.8. The window experiment therefore does not require
reducing the current modeled peak. This says nothing yet about displacement
of real polymer residue or actual nozzle force.

The periodic wave control is still wrong. N=1 accepts two contactless points;
N=2 and N=3 each accept one before requesting retry. Their N=2/N=3 erroneous
heights are +1387.109375 and +1448.046875 um. A one-point partial series has
PTV zero by definition and is not an accurate completed grid. These are
retry requests, not a claim about a final full-HBS abort.

### Complete current-caller results

All three N variants save the same 15 of 21 cases and abort the same other
six. The saved set comprises four quiet, three noise and eight wave cases.
Per-case modeled peak loads remain unchanged across N. The saved grids use
all 100 original nodes; edge padding and reload do not replace their errors.

In the three noise cases, the ideal best constant correction leaves:

| Case | N=1 remainder, +/-um | N=2 remainder, +/-um | N=3 remainder, +/-um |
|---|---:|---:|---:|
| 12: K=65.536 | 1.562500 | **0.781250** | 1.171875 |
| 13: K=131.072 | 6.250000 | **1.171875** | 1.953125 |
| 20: K=65.536, timed XY | 2.343750 | **1.171875** | 1.562500 |

Corresponding N=1 to N=2 full-caller times are 442.280 to 610.908,
388.0412 to 493.679 and 482.702833 to 654.934833 seconds. The
globally centered remainder is PTV/2, an optimistic calculable floor; an
operator is not assumed to know the exact optimal correction.

With the provisional 5-um measured-node budget, N=1 has 6 passing cases out
of 21 attempts (6/15 saved); N=2 and N=3 have 7/21 (7/15 saved). Only case
13 is added. Every previously passing case remains in the passing set.
At 10 and 20 um, all variants retain the same 7/21 passing cases.
The four quiet grids are unchanged. These corpus counts are not physical
success probabilities or proof of a universal 5-um bound.

All eight saved wave grids remain incorrect. In particular, already-bad
case 16, K=65.536 with zero onset and 1000-ms home wait, becomes less uniform:

| Case 16 metric, um | N=1 | N=2 | N=3 |
|---|---:|---:|---:|
| Minimum error | 1380.078125 | 1280.078125 | 1324.609375 |
| Maximum error | 1484.765625 | 1483.203125 | 1492.578125 |
| Error PTV | 104.687500 | **203.125000** | 167.968750 |
| Best globally centered remainder | 52.343750 | **101.562500** | 83.984375 |

N=2's maximum absolute error is slightly smaller here, while its shape error
after ideal correction is worse. Retaining all previously good cases does
not mean every already-bad case improves. The worst globally centered
remainders across the saved corpus are still 746.484375 / 741.796875 /
746.093750 um for N=1/2/3. N=3 also changes four drift-case abort reasons
from StepDeltaOutOfRange to AboveStart; these remain aborted, not repaired.

## Exact cause of the original contactless noise point

The [observation-only trace generator](../../tools/scan-pressure-noise-trace.py)
replays the original N=1 case. Its complete result, including all 100 points,
is exactly equal to the original reference. It changes no decision or
physical input. The actual archive includes the event trace, accepted
acquisition apertures, independent noise integration and summary.

At original point index 33 (the 34th point):

1. Three fresh baseline codes 495, 498 and 496 give integer mean **496**.
   The true unloaded model signal is 500. The range is only 3 digits.
2. The two-sided contact rule accepts a value below 486 or above 506.
   A fresh **507** after coarse movement therefore declares contact while
   the physical gap is still 143.359375 um.
3. A fresh 498 declares coarse release without another Z move.
4. Fine approach reads 505, 498, 499, 503, 504, 496 and **507**. The second
   false contact occurs at 116.015625 um free gap.
5. After one fine withdrawal step, fresh **500** satisfies the strict release
   interval 491 < digits < 501. The accepted height is **+116.796875 um**
   above geometric truth. Force remains zero for the entire point.

This is a low local baseline followed by a higher fresh sample, not a stale
register or a conversion window spanning a movement. The critical coarse
sample aperture starts 2 ms after the preceding movement; the false fine
contact and final release apertures start 128 and 129 ms after their
preceding movements. The baseline apertures start after the point's
settle/spacing requirement, with no movement during preparation. The prior
point's retreat is outside this trace. Independent integration reproduces
the modeled pre-quantization codes within 1.3e-9 digits.

Compression is negative in this fixed plant, whereas the two false contact
excursions are positive relative to the local zero. That observation does
not authorize a universal one-sided production rule; directional witnesses
and their late-release counterexample remain separately documented.

Even arbitrarily many averaged samples cannot establish contact under the
amplitude bound alone. A force-free code in this model can lie in [492,508];
the baseline and a later window can occupy different ends of that interval,
giving a 16-digit difference against a 10-digit contact threshold. A nearly
constant shifted window passes its internal range test. Fresh samples are
not necessarily statistically independent, so a generic 1/sqrt(N) accuracy
claim is unsupported.

## Decision and next implementation boundary

**N=2 is a useful candidate for a small sampling patch.** In this fixed corpus
it repairs the original contactless noise point, improves all three caller
noise cases, retains every previously good case and preserves modeled peaks.
N=3 costs more time without a compelling additional benefit in these cases.
No hardware continuous-mode replacement is needed for these observed gains.

This is not evidence that continuous conversion was the sole cause of the
Community advantage. The original implementation averages 15 register reads
over about 225 ms; at nominal 8 SPS these represent only about 2-3 distinct
conversions, with unequal repetition depending on phase. Current acquisition
also proceeds repeatedly, but a normal afterStep decision uses one fresh
conversion. Window length, actual range validation, timing and physical dwell
all change in the tested candidate.

Before a production patch is selected, the existing service must preserve
per-sample relative overload and conservative movement headroom independently
of the decision mean, including unstable/discarded windows. Reuse its
existing raw/min/max state; a second smoothing subsystem is unnecessary.
The existing baseline/retreat/retry/freshness/service requirements remain.
Mean windows alone do not repair the retained periodic-wave and late-release
height counterexamples. A stronger observable height/contact argument must
be evaluated against them rather than declared solved by green host CI.

No `Repetier/` source, production selector, force target, ADC mode or firmware
image changes in this research. The qualified firmware candidate remains
bc7f925f with target f4e2f556. The later target fe7f6740 was inspected but
not imported or qualified with it. Research remains isolated from
Task0032/0039 production ownership. No flashing or hardware action follows.

## Primary sources

- [Current pressure/probe source](https://github.com/Nibbels/Repetier-Firmware/blob/bc7f925f306b07f089607f56139d8043d3101ff7/Repetier/ScanProbe.cpp)
- [Current acquisition source](https://github.com/Nibbels/Repetier-Firmware/blob/bc7f925f306b07f089607f56139d8043d3101ff7/Repetier/StrainGauge.cpp)
- [ADS1100 SBAS239B, pages 3, 7 and 10](https://www.ti.com/lit/ds/symlink/ads1100.pdf)
- [Winter, Almdal and Kramer: polymer melt squeezing flow](https://orbit.dtu.dk/en/publications/determination-of-polymer-melt-viscosity-by-sqeezing-flow-with-con/)

