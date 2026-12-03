# Contact validity before publishing an HBS point

## Scope and stable baseline

Host-only follow-up to [the dynamic model research](dynamic-model-research.md).
The owner confirms that the current candidate has never been flashed. The
immediate objective is a stable software baseline. The first
[physical load and thermal observations](empirical-load-observations.md) now
provide conditional force/readout scales from an installed community firmware;
time-stamped acquisition/motion traces still do not exist. Those observations
do not establish stiffness or nuisance bounds for the synthetic experiments.

The starting scan head is `f086c4c68bd3c0118e322b3dbe1e7cb76c2936c2`, synchronized
with target `75b8538e3a94385f75a7a55375e0eec4e54f1fd5`. Its exact PR test merge
`30fff6f1e119bd212657d7a56e0449221d63c084` passed [Canonical #1826](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47099605441),
[Native/CMake/Pair #262](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47099605451)
and [Supplemental #782](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47099605499).
The [retained integration record](../../research/scan-model-integration-f086c4c6.json)
contains actual archive digests, exact source identities and separate resource
comparisons against the target and the previous scan head.

Task0032/0039 remains the sole production integrator. Work here uses a short-lived
`research/zscan-contact-witness` branch and is consolidated into `update/zscan`.
No production scan edit, landing choice, new probing movement, height estimator,
clearance reduction, hardware experiment or release is selected by this protocol.

## Question and decision boundary

Can the directional loading/unloading evidence already present in an ordinary
scan reject the retained false contacts before `HeatBedScan::recordPoint`, while
preserving the quiet positive controls and existing fault/retry protections?

The candidate is a publication veto **after successful retreat**. The first
comparison isolates the positive directional witness used by the earlier
[`both`/`repeat_both` research](joint-contact-interval-research.md). It does not
silently inherit that estimator's common-root, stiffness, finite-height interval
or error-radius claims. A valid contact witness is not a height-accuracy proof.

Start with passive observation. Existing dynamic-caller outputs must remain
byte-identical to the retained 63-case raw file, SHA256
`d7a0fef2cd207f07a2fd323a802acaa3bfabeceeff27820a535e96c7ccbd83e3`.
Observation records go to a separate file. Only after this check may a host veto
alter publication through the caller's existing finite retry/abort path.
The witness adds no movement of its own. Existing recovery can still cause
additional complete probe attempts; their total travel, time and load must be
reported rather than described as zero added descent.

## Observable information

Record the ADC values actually consumed by the scan, including raw and corrected
digits, sequence identity, conversion start and published read time. Add the
commanded scan Z, completed movement and direction, coarse/fine/loading/unloading
phase, local-baseline epoch, resets/retries and successful retreat boundary.

The published `StrainGauge::Sample` has no exact physical conversion-completion
timestamp. Start/read times bound an acquisition interval; the observer must not
substitute the plant's exact aperture endpoint. A sample reused at a phase
transition remains the same observation. Host collection can retain a complete
trace for analysis, but that is not a proposed second firmware sample history.

Actual plant position, force, free surface, gap, disturbance identity, seed and
hidden mechanics parameters belong only to the independent evaluator. They may
score false acceptance and load, but must never decide whether to publish a point.

## Fixed controls and assumptions

Use the existing cases without searching for easier parameters:

| Role | Existing dynamic-caller cases | Required interpretation |
|---|---|---|
| Quiet positive controls | 0/1 | Complete meshes and unchanged raw heights; rejecting everything fails. |
| Mechanical challenge | 6/7 and 14/15 | Retain every rejection, failure and availability loss. |
| Wave counterexamples | 2-5 and 16-19 | Keep the exact free-contact counterexamples, including delayed onset and finite XY. |
| Noise counterexamples | 12 and 20 | Keep the original three landing policies as research controls, not selected firmware alternatives. |
| Existing signal ambiguity | Persistent free offset and offset disappearing on withdrawal | Reuse the earlier witness counterexamples; do not call a change of direction sufficient evidence. |
| Fault/publication controls | Existing acquisition, overload, retreat and retry cases | No publication after failure, no new retry allowance and no descent after a terminal fault. |

The previous pairwise difference envelope `22 + 0.005 * elapsed_ms` digits follows
from stated noise/drift/rounding assumptions. Those component assumptions are not
measured hardware facts. For the new temporal processes, check both their premise
status and the actual difference envelope: violation of one component assumption
alone does not establish that every combined difference bound is violated.
Use conservative acquisition timing and do not fit thresholds to the retained
counterexamples. No stiffness or common-root inference is required for a purely
directional signal witness; any later geometry claim needs its own valid premises.

## Directional rule and its limited conclusion

For two distinct consumed sample identities `(sequence, startedAtMs, readAtMs)`
in the same monotone leg and baseline/zero epoch, require different commanded Z.
Order the pair by Z and let `q_high - q_low` be the corrected-digit difference.
Use the conservative span `h = max(read_i, read_j) + 1 - min(start_i, start_j)`
in milliseconds, after unwrapping from a fixed relative time anchor. The extra
millisecond is the upper edge of the integer read-time bin, not a fitted noise
allowance. Intervals must be shorter than 2^31 ms and arithmetic must be wide
enough for `5*h`.

A positive directional witness exists when any eligible pair satisfies

    1000 * (q_high - q_low) > 22000 + 5 * h.

Let L0/L1/L2/L3 denote positive witnesses in coarse-loading, coarse-unloading,
fine-loading and fine-unloading. The candidate rules are:

- `directional_both`: `(L0 || L2) && (L1 || L3)`.
- `directional_repeat_both`: `(L0 || L1) && L2 && L3`.

These names intentionally differ from the earlier complete interval estimators.
Under `q = baseline - averaged_contact_load + nuisance`, a difference larger
than the nuisance envelope implies positive averaged contact load at the lower
sample. No stiffness or common-root estimate is needed. It still proves neither
the final zero-force height nor the physical peak load. An offset change,
inconsistent sample metadata or an invalid time epoch cannot supply a witness.

### Why the new wave is covered without changing the envelope

For the specified 12-digit/1700-ms sinusoid, the largest raw-signal difference
within a span h is at most

    24 * sin(pi * min(h, 850) / 1700).

Its continuous onset at zero preserves that bound; averaging within ADC
apertures cannot enlarge the signal range. Even after adding two conservative
digits for quantization, this bound remains below `22 + 0.005*h`. Differentiating
the difference gives its worst point at h = 788.866241898 ms, with a remaining
margin of 0.097328369 digits. A single nearest-integer quantizer actually needs
at most one digit for a pair, so the two-digit allowance is conservative.

This verifies the combined difference bound for this specific temporal process
despite its larger individual amplitude and maximum slew. It does not establish
an arbitrary 12-digit/high-slew hardware domain. The other fixed cohorts have
pre-quantization nuisance differences bounded by zero (elastic/relaxation),
`0.004*h` (drift), 16 digits (noise) or `8 + 0.001*h` (combined). These separate
case proofs belong to the evaluator; the witness cannot read case parameters.

## Passive evidence and active comparison boundary

[Research #29](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47107282275)
passed all four focused jobs at exact source
`8c26a11394834a4bef0294beb933ec942a0553dc`. The downloaded witness artifact
[15720631551](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47107282275/artifacts/15720631551)
has ZIP SHA256 `f4ca46ea76424872fc06b3cc370da31d78efa3b1fd69888081922e9475417b87`.
Its 28 input hashes and Git blob identities match that source. All old raw
results remain byte-identical. The [retained passive CI audit](../../research/scan-contact-witness-passive-ci.json)
records all four downloaded artifacts and input/result checks. Observation SHA256 is
`8190ab1d1a5d9c2e3d3b8be3e53bd9f6a469f2fa34dde26aa3b09a1d27b465a6`, also identical
between the local GCC 14 diagnostic and hosted GCC 15.2 execution.

An independent offline evaluation of these unchanged traces, using the upper
read-time edge above, finds 4628 pre-publication points: 2360 with the existing
diagnostic false-contact flag and 2268 without it.

| Rule | Accepted points | Accepted points with false-contact flag | Additional rejected points without that flag |
|---|---:|---:|---:|
| directional_both | 2267 | 0 | 1 |
| directional_repeat_both | 2144 | 0 | 124 |

All 600 elastic and 600 Relax73 positive-control points pass both rules. The
stricter rule accepts only 56/100 points in noise case 12 with 25-um landing,
versus 99/100 for `directional_both`; in timed-XY noise case 20 with that same
policy it accepts 50/100 versus 100/100. These are retrospective classifications,
not an active scan yield. Removing a publication invokes recovery and changes
the subsequent temporal trajectory, so the real caller must be executed again.

There are 93757 sample-use events but only 84471 distinct consumed identities;
9286 events reuse the same sample at a motion-free phase transition. They are
not additional independent measurements. All observed local zero offsets are
constant within their attempts. The original 20-um false-contact flag remains
a diagnostic marker, not a newly selected accuracy requirement.

## Required evidence and current status

The experiment must retain the exact source SHA, hashes of consumed inputs and
golden results, passive output equality, new observations, candidate decisions,
all incomplete outcomes, elapsed model time, retries, Z travel, physical model
peak load and the actual commit/save outcome. Existing force/travel, fresh-ADC,
retreat-before-publication and finite-retry invariants remain independently active.

**Passive implementation qualified; active hosted qualification pending.** The new
[`scan-contact-witness.py`](../../tools/scan-contact-witness.py) imports the existing
dynamic caller unchanged and instruments only its extracted host source.
Local diagnostics reproduce all 63 raw results byte for byte, including 46
saved and 17 aborted outcomes. Separate observations contain 110907 accepted
samples, 93757 phase uses and 4628 successful measurement/retreat/publication
boundaries. No veto is active in the qualified 8c26 checkpoint.

The next source checkpoint adds the two isolated host veto modes, C++ boundary
checks under UBSan and an independent Python all-pairs oracle. The only change
to the existing dynamic caller extracts its unchanged per-result validation
into `validate_result`; its default behavior and golden output remain unchanged.
The active experiment retains candidate rejections rather than aborting the
entire result collection at a failed positive case.

Seven integration controls per mode cover ADC loss, indefinitely busy ADC,
ADC rail, partial retreat, cancellation and one-shot/persistent injected veto.
The five terminal faults must not reach publication or permit subsequent
negative Z motion. One injected veto must recover through one existing retry;
persistent veto must exhaust budgets 5 through 0, with five retries and no cell.
Control injections remain distinct from the actual directional rule decision.

Local diagnostics for all three 63-case runs and all 21 controls pass. Observe
retains both original raw and observation hashes. The candidate results are:

| Mode | Saved | Aborted | False raw/saved cells | Vetoes |
|---|---:|---:|---:|---:|
| Observe | 46 | 17 | 2360 / 2360 | 0 |
| directional_both | 22 | 41 | 0 / 0 | 147 |
| directional_repeat_both | 21 | 42 | 0 / 0 | 235 |

All quiet elastic and Relax73 controls keep their heights. The stricter rule
loses the previously completed combined case 14 with 12.5-um landing; in timed
noise case 20 with 25-um landing it adds 428.316 seconds of model time and 36
vetoes. Both repairs the three previously false saved noise grids with one
veto/retry each. The 24 wave grids terminate within the existing retry budget.
These are local diagnostics pending exact hosted artifacts, and do not select
a production rule or establish a final-height accuracy guarantee.

The focused workflow now executes all three modes with exact source/input
provenance, the independent oracle and the fault/retry controls.

A passing research job establishes reproducibility and stated software
invariants. It does not certify physical parameter bounds, actual scan timing
or printer accuracy.
