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

## Bounded first-stage investigation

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

## Decision state

A is the first candidate to assess. Select B only if its additional baseline
slope gives a demonstrated benefit on the relevant observation schedule and
does not merely lower residuals by fitting noise. No production selector,
new load target or contact threshold is selected.

The mathematical oracle, actual observation-coverage audit and bounded
repeatability examples are in progress. Their exact results, negative cases
and GitHub Actions provenance will replace this status before concluding the
second opinion. The existing N=2 sampling candidate and its raw-overload
integration requirement remain separately documented in the
[pressure-window report](pressure-window-research.md).
