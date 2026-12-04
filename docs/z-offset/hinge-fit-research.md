# Continuous piecewise-linear contact marks: second opinion

## Owner objective and scope

The owner supplied a [brainstorming handover](evidence/hinge-fit-owner-handover.md)
and asks the Z-scan owner to assess what is useful. Preserve a correct mesh
shape and repeatable height between scans; a fixed common offset may be
adjusted once through the existing manual ZOffset. The example 0.03 mm is
not a selected correction or a new firmware threshold.

The useful distinction is between a stable common offset, a varying common
offset between scans, and an error varying across the bed. The latter two
cannot be dismissed by independently centering each result. A false measured
tilt remains an error; do not subtract a fitted plane during scoring.

Research starts from `c7aa2003df84b5b5d64159d52581ad56cabdb5c6`. The qualified
firmware remains `update/zscan` at bc7f925f with qualified target f4e2f556.
The live integration target was inspected at
`932c8e20076d0e23095c01db708e154d7a0383e1`, including AGENTS.md, task ownership
and manager handover. Its later joint-DMS/CI-budget changes are not imported
or qualified with this scan candidate. The existing production owner remains
Task0032/0039; this work has no firmware, hardware or flashing action.

## Two candidates and the exact question

Use compression-oriented position x and pressure p. Fit the same observed
tuples to:

- A: p = b + k max(0, x-c), k > 0.
- B: p = b + m x + q max(0, x-c), q > 0.

A estimates a plateau and a loaded line jointly. B adds a slope to the
unloaded branch. Both branches meet continuously at c; arbitrary independent
line jumps are a different model. B's positive slope change does not by
itself guarantee positive total loaded slope m+q; retain both quantities.

For fixed observations, A and B have exact vertical-offset/positive-scale
invariances in ideal arithmetic. B can additionally absorb an affine trend
in x. Those statements do not prove invariance of a pressure-controlled
acquisition trajectory: signal scale or stiffness can change the selected
Z coordinates and observation times. Time drift need not be affine in x.

The earlier [unloading](unloading-curve-research.md) and
[elastoplastic](elastoplastic-curve-research.md) studies already identified
small line/plateau estimators and shifted-root/creep counterexamples. The new
contribution is a shared multipoint fit with a complete continuous-knot
search and explicit repeated-mesh scoring, not discovery that a line can be
extrapolated. A perfect fit may still locate a shifted unloading root.

## Bounded first-stage investigation (completed)

1. Implement the two pure host estimators with centered/scaled arithmetic.
   For each support split, check an admissible independent-line intersection
   and refitted continuous models at interval boundaries. Include the
   no-kink model; a completely straight or flat curve must not receive an
   invented contact mark. Preserve the raw constrained minimum separately
   from numerical identifiability and physical acceptance.
2. Verify against an independent fixed-knot dense reference on exact,
   irregular, quantized, rounded and degenerate examples. An exact least
   squares minimum is a mathematics result, not a physical contact proof.
3. Passively record fresh Z/time/DMS tuples from the existing current N=1 and
   N=2 point-kernel cases. Require the complete original result to remain
   exactly identical. Preserve acquisition apertures, actual phase and
   direction boundaries. Hidden plant force/geometry score results only.
4. Evaluate both fits on exactly those recorded tuples. Require at least
   three distinct coordinates per side for the initial diagnostic; duplicate
   ADC conversions at one position do not increase spatial support. Report
   unsupported branches and coverage rather than relax support until a fit
   is produced. Do not mix loading and unloading across a reversal.
   In addition, explicitly assess A with one left-side coordinate and three
   right-side coordinates as a separate sensitivity: estimating a constant
   plateau level does not require estimating a free-branch slope. Preserve
   the original 3+3 comparison and do not call reduced support a physical
   robustness guarantee. Samples exactly at the knot are reported separately
   from strictly loaded samples.
5. Use a small analytical same-tuple mesh experiment to isolate sensitivity
   to shifted roots, rounded transitions, spatially varying stiffness and
   time drift. Retain every individual error and one correction determined
   on training scans, then freeze it for separate phases/repetitions.
   These examples are not a full scan, calibrated plant or motion policy.

The existing Community/N=1/N=2 results and failed wave/late-release cases
remain reference evidence. An offline re-estimate does not change their
accepted/save/abort counts. Mathematical candidates do not receive hidden
contact labels or the true surface as fit inputs.

## Acquisition and cost gate

The existing release phase stops at its first in-band pressure observation.
Baseline preparation and retreat can take multiple ADC conversions at one
position. Therefore the proposed 8-20 spatial points, including a supported
free branch, may not exist in the original monotone trace. Determine actual
coverage before proposing an extra motion or measurement phase.

If sufficient support requires additional positions, evaluate a concrete
bounded acquisition policy next through the full caller, including every
fresh conversion, wait, movement, retry, saved mesh and final coordinate
frame. Host arithmetic timing is not AVR cost; no linked Flash/SRAM/timing
claim is made for an unimplemented firmware estimator.

Raw/extrema overload, conservative movement headroom, fresh conversion
starts after settling, force/travel, finite retry and retreat/clearance are
independent of a mean or a fit. Pressure arithmetic belongs in the existing
measurement service where appropriate, without a second permanent smoothing
or probing path. Preserve foreground/heater service.

## Completed mathematics and its interpretation

The [pure host estimator](../../tools/scan-hinge-fit.py) and
[independent test](../../tests/scan-hinge-fit.py) use only the Python standard
library. For each split, the fitted independent lines have coefficients
aL,mL and aR,mR. With q=mR-mL, continuity at a knot in [L,R] is equivalent to
q >= 0 and q*L <= aL-aR <= q*R. These are linear constraints on the line
coefficients. The quadratic least-squares objective is convex in those
coefficients; its minimum is the independent interior fit, a refitted
boundary at L or R, or q=0. Checking those candidates over the supported
splits therefore completes the knot search in exact arithmetic.

The numerical implementation centers/scales observations, reports rank and
tied minima, and keeps the raw constrained minimum separately from the
identified mark. The reference independently solves each fixed-knot problem
with twice-reorthogonalized QR on 4001 grid positions plus observed interval
boundaries. It does not call the estimator's covariance solver.

Actual host CI checks 56 primary A/B comparisons, nine invariances, eight
insufficient-support cases and seven explicit A-support sensitivities
(six additional dense comparisons and one exact 1+3 example). The largest
fixed-knot SSE difference is 5.684341886080801e-13 in squared input units.
The largest identified-knot distance to the dense grid minimum is
0.0026315789473696505 in the applicable input coordinates; the analytical
candidate is not constrained to that grid. The maximum dense-SSE excess is
4.6744% of the derived N*q^2*(grid_step/2)^2 allowance. These are numerical
checks, not a sensor resolution or physical accuracy statement.

Three details improve the original proposal:

- A's in-family no-kink model is a constant. A completely loaded straight
  line needs an additional affine competitor; otherwise forcing a plateau
  may invent an edge knot. That competitor is explicitly outside A's family.
- A point exactly at c has zero hinge contribution and is not an independent
  strictly loaded point. The closed 3+3 split and strict support counts are
  reported separately.
- A's constant level can be identified at one free coordinate; B additionally
  estimates a free-branch slope. The declared A1+3 sensitivity is therefore
  mathematically justified, while its weaker physical corroboration remains
  visible. It is not a production acceptance threshold.

B contains A at m=0. Its lower residual cannot alone show a better height.
For a sharp hinge plus an affine spatial trend v*x, with unchanged correct
split, A has bias

`c_A - c = v*(mean(x_free)-c)/(k+v)`.

B absorbs that trend exactly in ideal arithmetic. Conversely, when the
plateau is actually flat, B estimates an unnecessary slope. Under the
additional assumption of independent equal-variance errors, its first-order
extra free-branch contribution to knot variance is

`sigma^2*(c-mean(x_free))^2 / (k^2*sum((x_free-mean(x_free))^2))`.

That statistical illustration does not assume actual ADC independence.
Short free span or long extrapolation particularly penalizes B. Time drift
does not automatically have the required affine relationship with Z.

## What the actual existing trajectories contain

The [passive observer](../../tools/scan-hinge-observations.py) replays the
ten original current records for N=1 and ten for N=2. Every original result
field is equal and both current raw-result subsets are byte-identical to
the retained pressure-window reference. The ten historical Community
controls are copied unchanged from that archive, not relabelled as new runs.

| Actual observation replay | N=1 | N=2 |
|---|---:|---:|
| Original cases | 10 | 10 |
| Original point attempts, including partial series | 507 | 506 |
| Fresh raw observations | 9945 | 18107 |
| Discarded unstable windows retained in the data | 0 | 602 |

Phase, integer position, physical-model acquisition aperture, firmware
timestamps/sequence and window status accompany each observation. All
model-only force/geometry fields remain outside the fitter's inputs.

Quiet coarse withdrawal has at most one actually free coordinate; final
fine withdrawal has exactly one. The later clearance observation provides
a second free coordinate, despite its three ADC readings. No quiet case
supplies the proposed three actually free plus three loaded coordinates
on the original monotone branch. The support truth is an offline diagnostic,
never a production-side classification.

For elastic K=65.536, coarse withdrawal has five loaded plus one free
coordinate. Fine withdrawal has five plus one only on the first point;
99 later points have two plus one. In the elastic K=131.072 case both withdrawal phases have
only two loaded plus one free coordinate. Thus even A1+3 cannot be promised
from every existing trajectory. More ADC readings at one coordinate do not
repair that missing spatial information.

### Results on identical observed tuples

The [offline comparison](../../tools/scan-hinge-passive.py) retains A3+3,
B3+3 and A1+3 as explicitly different diagnostics. It evaluates stable
windows alone and all fresh values separately. It also retains each
approach/release phase and the post-publication retreat extension separately.
It never selects whichever phase happens to have the smallest true error.

The added strict-withdrawal controls exclude the preceding approach window.
That matters: an earlier fast sample at the reversal coordinate can have a
different load from a fresh release sample at the same coordinate after
settling. The original boundary-seeded results remain intact. All 30390
original passive result records from Research #35 are preserved exactly
after filtering the added strict controls from the final 42546 records.

The following table uses **A1+3, strictly the coarse-release phase, stable
windows only**. All computed marks in these rows also have positive loaded
slope and the strict inferred 1+3 coordinate support. These are temporal
probes of one flat modeled surface, not spatial full-mesh trials.

| Model, 100 original points | N1 numeric marks | N1 max abs / PTV, um | N2 numeric marks | N2 max abs / PTV, um |
|---|---:|---:|---:|---:|
| Elastic, K=65.536 | 100 | 0.004202 / 0.005595 | 100 | 0.004202 / 0.005595 |
| Elastic, K=131.072 | **0** | insufficient support | **0** | insufficient support |
| Relaxation 73 ms, K=65.536 | 100 | 1.140121 / 0.248823 | 100 | 0.262464 / 0.032987 |
| Relaxation 73 ms, K=131.072 | 100 | 1.708573 / 0.321012 | 100 | 0.007300 / 0.008694 |
| Noise, K=65.536 | **99** | 0.123228 / 0.238768 | **100** | **0.102255 / 0.171888** |

The very small values result from fitting unrounded marks to idealized
observations. They are not real-printer micrometre or nanometre guarantees.
Actual mark quantization, reference adoption and stored/applied mesh remain
unexecuted for this candidate.

In the original N1 noise point 33, no tested phase produces a mark with any
of A3+3, B3+3 or A1+3: the fine-approach data have no positive kink; other
branches lack support. This removes its erroneous numeric result in the
passive diagnosis, but does not complete the point or account for an active
retry. N2 plus A1+3 produces all 100 noise marks here. Across the five full
100-point cases, A1+3 coarse coverage is only 399/500 for N1 and 400/500
for N2, because the steeper elastic case still lacks data.

For N1/relax65, removing the earlier fast-approach window changes the maximum
error from 5.705618 to 1.140121 um and PTV from 1.894868 to 0.248823 um.
No new motion or ADC observations are needed for that selection comparison.
This identifies a concrete observation-history issue, not a reason to
assume all remaining relaxation is corrected.

### Negative results remain part of the decision

The original 3+3 design is poorly matched to these short free branches.
B can still produce a mathematical knot by treating part of a loaded curve
as its first sloping segment. For example, on N2/noise with the preceding
boundary window included, B gives 100 numerical marks but only two satisfy
the strict inferred 3+3 support; error PTV is 7.480389 um. A lower residual
does not establish the intended plateau or contact transition.

A positive, strictly supported fit also does not universally establish
contact. In the retained N1 wave point 0, A1+3 on fine-release plus later
retreat yields c=-898.1608072916666 um, positive slope 4.096 digits/um and
one strictly left/five strictly right coordinates. Every selected physical
model force is zero. Its returned Z mark would be wrong by
**+1397.7701822916665 um**. This is a passive mathematical mark crossing the
original publication boundary; no active fit-based save is claimed.
The strict coarse-release controls produce no marks for the partial wave
cases, which remain incomplete. Their potential retry/abort behavior is
not evaluated by passive fitting.

## Mesh shape, repetition and a single frozen correction

The [same-tuple mesh study](../../tools/scan-hinge-mesh.py) contains nine
focused analytic conditions, a tilted 3x3 plane and a tilted bowl with a
local bump, six repetitions and twelve spatial observations per node:
972 input curves and 1944 A/B fits. Two training scans establish one scalar
correction; four later fixed phases are holdouts. No plane or slope is
removed from the errors.

These are estimator fixtures, not the physical probe/caller. The known
geometry centers their observation windows, a privilege unavailable to
real acquisition. Integer motor positions and integer ADC digits are
included, and isolated mark-to-step rounding is reported separately from
the floating mark. No actual mesh EEPROM or application path executes.

Let e be mark error, g_r the mean error in scan r, and s=e-g_r the shape
error. The study retains both s and the between-scan changes of g_r.
A second cross-state comparison freezes the correction solely from the
uniform-rounded reference and applies it to every changed rounded state;
it does not recalibrate separately after each physical change.

Selected actual results for the nonplanar geometry, floating marks:

| Fixture | A max centered shape error, um | B max centered shape error, um | A / B between-scan common-offset span, um |
|---|---:|---:|---:|
| Uniform rounded transition | 0.07022 | 0.07657 | 0 / 0 |
| Spatially varying rounding | 3.31937 | 3.41614 | 0 / 0 |
| Changing common load-history root | 0.10867 | 0.13981 | **19.81319 / 19.48627** |
| Affine pressure trend over Z | 3.71494 | **0.01894** | 7.55482 / **0.00135** |
| Correlated noise | 0.33028 | 0.35725 | 0.02882 / 0.03175 |
| Shifted observation window | 0.30590 | 0.52542 | 0 / 0 |

With the single frozen uniform-rounded reference, the maximum errors in
changed states are:

| Changed state | A max abs error, um | B max abs error, um |
|---|---:|---:|
| Spatially varying rounding | 3.84751 | 4.02161 |
| Changing common load-history root | 11.79206 | 11.55472 |
| Correlated noise | 0.32225 | 0.35900 |
| Shifted observation window | 0.37335 | 0.61070 |

Perfect repeated shape can still be spatially biased; an individually
centered, excellent shape can also hide about 20 um of global movement
between scans. This directly supports the owner's distinction.
These chosen cases and parameter sizes are sensitivity examples, not
measured disturbance distributions or observed printer failure rates.

An exact rounded-transition example makes the offset issue explicit:
the signal is zero before x=0, rises quadratically across width w, then
becomes k*(x-w/2). If observations avoid that rounded region, both fits have
zero residual and return c=w/2. Uniform stable w gives an acceptable common
mark offset. Changing w from 8 to 40 um shifts that mark from 4 to 20 um
without changing first contact; spatial or temporal variation then matters.

An additional exact eight-digit temporal disturbance can mimic a spatial
hinge with zero physical load and zero residual. The general contact
ambiguity is therefore not resolved by the least-squares mathematics.
At the same time, B's advantage for an actual affine spatial trend is real
and tested. It should remain a focused comparator rather than a default
chosen by residual alone.

## Actual CI and retained provenance

The first experiment at `3c05f09f281b2f85fb5ebf10f4c116d1a7fe8fa0` passed all
seven jobs in [Research #35](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47200969646).
The isolated strict-phase addition changes only the passive analysis script.
Its exact source `af0e514ab4d508bf8b4132f200ee141f32a54de6` passed all seven
jobs in [Research #36](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47202476619).

The actual final ZIP is retained unchanged as
[scan-hinge-fit-results.zip](../../research/scan-hinge-fit-results.zip):
7296402 bytes, SHA256
`a7c767777aeb76e46b4a5574f28b4d90826025ecde9443b4e9da00a6d6049a98`.
It contains 70 members. The [actual-artifact audit](../../research/scan-hinge-fit-ci.json)
binds source files and observed result identities, independently checks
passive geometry/coverage summaries and retains the fixed-reference results.
It verifies all 42546 passive records and 840 summary groups, including
selection, strict spatial support, fixed geometric truth and stored SSE.
All 20 original N1/N2 cases and their 1013 point attempts remain unchanged.
The other six jobs' final artifacts are not claimed independently audited
in this new record.

Raw integer observations and the evaluated fit results preserve the local
diagnostic inputs. Compressed bytes need not equal local bytes: Python's
GZIP OS-header field differs, and the earlier actual CI observer has only
tiny pre-quantization scoring differences in the relaxation cases. These
are recorded separately; do not claim every observational byte is identical.
The archived actual files, not a local recompression, are the retained evidence.
No source/AVR qualification is relabelled onto this documentation commit.

## Decision and concrete next candidate

**Adopt the objective and A as the preferred next acquisition candidate.**
The continuous-knot mathematics is valid and independently checked.
A1+3 has useful existing-data results on the settled coarse withdrawal.
B has a specific advantage for affine spatial trend but no general quality
advantage in these studies, and demands more free-branch information.

**A complete replacement is still not decided.** Some original paths lack
enough loaded coordinates, force-free fitted marks remain possible, and
same-state data fitting does not measure new full-scan retry, timing,
storage or hardware behavior. The stronger 3+3 design cannot simply be
imposed on the existing short free branches.

The [bounded acquisition plan](hinge-fit-acquisition-plan.md) starts at the
fresh settled coarse-release window. It permits at most one extra stop
inside an already admitted positive loaded withdrawal, then uses the
existing clearance endpoint to corroborate the free level. A separate
variant permits one extra stop inside that same clearance displacement.
It introduces no new descent or higher load target. If support still
fails, existing bounded retry/abort handling must account for the failure.
An intermediate point is not guaranteed loaded merely because it lies
between two old motor positions.

At nominal 125 ms per conversion, one extra observation position adds
125/250 ms of conversion work for N1/N2; two positions add 250/500 ms.
Retaining a full 100-ms settling interval at each added position makes
the corresponding model components 225/350 and 450/700 ms, before
movement, trigger alignment, instability, service and retries. These
are conversion/settling accounting examples, not a complete scan-time
forecast or actual ADS1100 worst-case limit.

Potential net speed benefit comes from later replacing the fine reapproach
with this single supported withdrawal, not from declaring its old cost saved
before an active caller executes the replacement. Publication after clearance
also changes a state boundary: an estimated mark must not be used as if it
were the actual executed position or silently replace lastProbeZ.

The next active experiment must retain the old noise, wave and late-release
counterexamples, raw overload/extrema, conservative headroom, fresh
post-settle acquisition, finite retries, motion/clearance and service guards.
It must score complete applied/stored mesh and one frozen user correction
across repeated runs, including missing estimates. The existing gauge's
eight-sample history is not automatically a complete multi-position trace;
bounded storage and exact AVR Flash/SRAM/timing remain to be implemented
and measured after selecting the small design.

No production fit, force target, tolerance, ADC change or shipping selector
is selected here. The N=2 sampling candidate and its raw-overload integration
requirement remain in the [pressure-window report](pressure-window-research.md).
