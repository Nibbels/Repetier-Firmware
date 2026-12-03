# Fresh pressure windows after probe movement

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

## Current status

Local N=1/2/3 point-kernel diagnostics are available; the focused full-caller
check and hosted qualification are pending. Exact results, counterexamples
and CI provenance will be recorded before any production decision.
Research remains isolated from Task0032/0039 production ownership.

## Primary sources

- [Current pressure/probe source](https://github.com/Nibbels/Repetier-Firmware/blob/bc7f925f306b07f089607f56139d8043d3101ff7/Repetier/ScanProbe.cpp)
- [Current acquisition source](https://github.com/Nibbels/Repetier-Firmware/blob/bc7f925f306b07f089607f56139d8043d3101ff7/Repetier/StrainGauge.cpp)
- [ADS1100 SBAS239B, pages 3, 7 and 10](https://www.ti.com/lit/ds/symlink/ads1100.pdf)
- [Winter, Almdal and Kramer: polymer melt squeezing flow](https://orbit.dtu.dk/en/publications/determination-of-polymer-melt-viscosity-by-sqeezing-flow-with-con/)

