# Z-scan contact-fit study: alternatives and decision (2026-12-05)

**Decision: retain the existing all-point hinge estimator (A).**
The independent studies did **not** justify a second numerical fit,
unconditional rejection of weak-force points, more measurement positions or
deeper penetration. This is a **research disposition, not a printer
calibration, release qualification or permission to flash**.

Read [the mathematical and mechanical model](contact-curve-mathematics.md)
first for the actual two-line/hinge equations, intersection and error
propagation. The selected firmware is
[`ProbeTrace`](../../Repetier/PressureMeasurement.h); the
[scan protocol](scans-and-persistence.md) remains authoritative.
The detailed, immutable experimental summaries are preserved under
[the 2026-12-05 evidence folder](https://github.com/Nibbels/Repetier-Firmware/tree/279a48d8f241e0899b0c3d7bf87dfbbe9436d388/zscan/2026-12-05/mechanics-approach-envelope).
Only **documentation** changes follow from this research.

## 1. Initial problem and competing ideas

The Z-scan measures DMS response at a sequence of Z positions while
**withdrawing** from contact. A loaded straight line's slope describes
the combined local hotend, support and bed compliance in DMS digits per
physical step. Its intersection with an unloaded plateau predicts a
geometric contact coordinate without having to obtain a sample at exactly
zero contact force.

A weak first-contact sample can have disproportionately large disturbance
from molten filament, first surface seating, stick/slip or transient DMS
noise. This suggests removing it to estimate a cleaner loaded slope.
But the weakest readings also constrain *where the loaded branch begins*.
A perfectly straight, more deeply loaded line may extrapolate to the
wrong first-touch height if the onset is curved.

The discussion therefore produced **three distinct research questions**;
their conclusions must not be conflated:

1. **Loaded-line sample selection:** exclude one/two weak loaded points
   (or a low-force fraction) from slope estimation while evaluating
   candidates against all original points.
2. **Acquisition redistribution:** delete weak measurements but replace
   them with equal numbers of stronger loaded measurements, either
   within **the same maximum depth** or farther into compression.
   An extra distinct Z location costs actual ADC and waiting time;
   adding without replacement may exceed the current 24-point trace.
3. **Two-stage crosspoint-guided refit (owner's precise suggestion):**
   find a first intersection from all points, *then* identify and remove
   one or two points around that **estimated** intersection, refit both
   plateau and loaded line, and compute a **new intersection**. This
   is not equivalent to freezing the first intersection and changing
   only the slope.

The primary engineering objective is the **repeatability and geometric
accuracy of a full bed mesh**, not minimal squared residual for selected
data, a higher nominal slope or just a low median on the accepted subset.
A common uniform Z offset can be adjusted later; spatially different
bias can distort the mesh and cannot be removed by one offset.

## 2. Conditions shared by the independent numerical experiments

The studies were written as independent **Python/double-precision synthetic
estimators**, inspired by the current continuous-knot C++ fitter. They
are not compiled \`PressureMeasurement.h\` executions, exact binary32
equivalence proofs, real ADS1100 time-aperture traces or complete HBS
motion/retry/saving runs. No new firmware is qualified by these studies.

The main research inputs deliberately used **24 artificial Z positions**
at **2.5 µm spacing** across \`-17.5..+40 µm\` relative to a
*known synthetic metal contact at Z=0*. The resulting theoretical
partition, **seven free + one boundary + sixteen loaded**, exists
because the simulation grid was explicitly constructed that way.
It is **not the occupied point distribution of the real Z-scan**:
the source supports up to 24 positions, but requires only 3 loaded
and 2 free at publication. The actual probe takes settled observations
on the way out, not this arbitrary fixed-coordinate schedule.

The independent models varied effective stiffness, curved onset widths,
Gaussian sensor noise, depth-related softening, and several hypothesized
filament/adhesion disturbances. No statistical frequency of
contaminated printer nozzles, actual spatial bed stiffness or permitted
indentation depth can be inferred from these chosen ranges. No physical
force, surface damage or timing guarantee follows from simulated
forces staying below 8000 digits.

## 3. Experiment 1: change which points determine the slope

A preliminary **4800-trace, same-position** experiment compared A
(all assigned loaded points), B (drop one weak loaded point),
C (drop two) and D (use only a strongly loaded fraction). All
candidates were scored against the original full-trace constraints
in an independent mathematical approximation.

| Slope estimator | Median absolute contact-Z error | 95th percentile |
| --- | ---: | ---: |
| **A: all loaded points** | **1.224 µm** | **5.176 µm** |
| B: remove one weak loaded point | 1.331 µm | 5.500 µm |
| C: remove two | 1.440 µm | 5.500 µm |
| D: restrict to stronger loaded fraction | 1.614 µm | 5.500 µm |

For paired identical inputs, B was better on 851 traces, worse on
3800 and tied on 149. C was better on 906 and worse on 3745;
D was better on 1389 and worse on 3262.
Some subsets improved their upper error tails, but **no unconditional
exclusion improved the total corpus**.

### Consequence for a varying bed mesh

Separate research synthesized six repeated **10×10** scans for
each of four surface families, with smoothly spatially varying stiffness
and zero true geometric bed relief. After subtracting **one mean per
whole mesh**, the median mesh-shape RMS was:

| Surface family | A | D |
| --- | ---: | ---: |
| Linear response | **0.077 µm** | 0.131 µm |
| Mixed onset curvature, 1–8 µm | **1.048 µm** | 1.326 µm |
| Almost uniformly high onset curvature, 6–8 µm | 0.207 µm | **0.063 µm** |
| Depth-dependent softening | **0.387 µm** | 0.419 µm |

The high-curvature uniform-bed improvement for D is real **inside that
model family**, but it occurred alongside a larger common absolute
contact offset. When onset curvature changes with XY position, D gave a
worse mesh shape. Thus a fit can be excellent for a uniformly compliant
bed yet perform worse on varying surface mechanics.

[Single-point study](https://github.com/Nibbels/Repetier-Firmware/blob/b5ca2630c48430c0deb8a3631ba58d036c5fe044/zscan/2026-12-05/mechanics-approach-envelope/POINT_SELECTION_RESULTS.md)
· [mesh-shape study](https://github.com/Nibbels/Repetier-Firmware/blob/279a48d8f241e0899b0c3d7bf87dfbbe9436d388/zscan/2026-12-05/mechanics-approach-envelope/MESH_REPEATABILITY.md)

## 4. Experiment 2: replace deleted weak samples with stronger ones

A separate **3200-paired-trace-per-variant** study kept the same
synthetic metal contact and a maximum depth of **40 µm** in the
baseline. One weak \`+2.5 µm\` sample was replaced by a distinct
\`+26.25 µm\` sample, or \`+2.5/+5 µm\` by
\`+26.25/+33.75 µm\`. Replacements were within the **same peak
compression** and preserved 24 points. Explicitly deeper samples at
\`+42.5/+45 µm\` increased force.

| Variant | Median / mean absolute error | Worst peak digits in model |
| --- | ---: | ---: |
| Original 24 | **1.250 / 2.039 µm** | 5243 |
| Replace one weak point | 1.375 / 2.058 µm | 5243 |
| Replace two | 1.375 / 2.103 µm | 5243 |
| Extend compression by one point | 1.375 / 2.082 µm | 5571 |
| Extend by two | 1.500 / 2.181 µm | 5898 |

Here redistribution **did not generally help**, while deeper
measurements added modeled load without quality benefit. This is
consistent with losing geometric transition information; it does not
prove that every transition reading is reliable.

### Dirty-nozzle sensitivity is a genuinely different condition

The owner then identified an important omitted premise: **molten
filament residue ("Sabber")** can make early-contact readings much
noisier and can sometimes transmit load *before the actual metal tip
touches the bed*. The same acquisition-redistribution question was
therefore rerun with deliberately **heteroscedastic** noise and
filament-like early-contact loads. Each disturbance family contained
192 paired synthetic traces:

| Disturbance | A mean absolute error | Replace **one** weak point |
| --- | ---: | ---: |
| Uniform noise control | 1.772 µm | 1.743 µm |
| Strongly concentrated onset noise | 1.820 µm | **1.763 µm** |
| Hypothetical pre-metal filament contact | 1.939 µm | **1.835 µm** |
| Local onset-force bump | 1.920 µm | **1.804 µm** |

In the pre-metal-filament family, replacing one weak point was better
on **126**, worse on **5** and equal on **61** inputs. Replacing two
was not robustly beneficial. Adding one or two extra strong points
*without addressing contaminated original points* hardly changed the
estimate in this small least-squares model.

**Interpretation:** point quality is not constant across load levels.
The preliminary general-corpus rejection of all sample redistribution
was too broad; a selectively unreliable onset can make a single
replacement useful. However, the physical onset contamination was
*constructed*, not measured. A consistent filament contact law can
still fool any fitted intersection. Neither unconditional deletion
nor a higher force target is justified.

[Redistribution study](https://github.com/Nibbels/Repetier-Firmware/blob/c9f9e4eca7a51904b7a796816c111bd419635222/zscan/2026-12-05/mechanics-approach-envelope/REPLACEMENT_SAMPLES.md)
· [dirty-nozzle sensitivity](https://github.com/Nibbels/Repetier-Firmware/blob/b434d500cc81843dbfe5ca448e72dda44d96383a/zscan/2026-12-05/mechanics-approach-envelope/SABBER_CONTAMINATION.md)

## 5. Experiment 3: the actual two-stage, crosspoint-guided proposal

This is the owner's **specific mathematical proposal**, not the earlier
simple trimming experiment:

- Initial all-point two-branch fit gives \`(b0,k0,c0)\`.
- Exclude selected point(s) **nearest the fitted c0** from the **second
  numerical fit only**; no physical readings are deleted from the
  safety history.
- Recalculate the unloaded constant \`b1\` and the strongly loaded
  straight line \`y=a1+k1*x\`.
- Compute the **new** intersection \`c1=(b1-a1)/k1\`, with explicit
  support/span/positive-slope/position checks.
- Refuse rather than silently fall back to A when support fails,
  so availability stays measurable.

A–F were evaluated on the same curve:
A = unchanged first pass;
B = first loaded point removed;
C = one point on each side removed;
D = first two loaded points removed;
E = two spatially nearest points removed, whichever side;
F = **only the single spatially nearest point** removed, whichever side.

The paired corpus included **five disturbance families** (clean,
concentrated onset noise, early filament-like load, onset force bump,
adhesive tail). Training comprised **16,000** traces. An
**independently parameterized holdout** comprised **4320** further
traces, for **20,320 distinct curves and 121,920 A–F candidate results**.

| Variant | Holdout ready / 4320 | Median absolute Z error | P95 absolute Z error | Paired improvement / degradation vs A |
| --- | ---: | ---: | ---: | ---: |
| **A: no second pass** | **4320** | **1.641 µm** | 5.479 µm | — |
| B: first loaded removed | 4240 | 1.792 µm | 5.778 µm | 984 / 3256 |
| C: one each side | 4320 | 1.693 µm | 5.594 µm | 1110 / 3210 |
| D: first two loaded | 4230 | 1.986 µm | 5.888 µm | 854 / 3376 |
| E: nearest two | 4320 | 1.690 µm | 5.594 µm | 1132 / 3188 |
| **F: nearest one** | **4312** | **1.758 µm** | **5.331 µm** | **1880 / 2432** |

The 95th percentile includes **only accepted** results. Rejections are
reported separately; a rejected result is **never** a zero-error
measurement. The model's source-like first pass lacks AVR float
rounding, exact ambiguous-tie behavior, ADC time integration, actual
motion and full caller recovery.

### Why A and F are close but not interchangeable

F's median is only **0.117 µm worse** and its P95 is
**0.148 µm better** than A's, in the chosen synthetic holdout.
It improves **1880** of the paired cases and worsens **2432**,
with **8 additional fit refusals**. Thus F deserves to remain
visible as a potentially useful *specific* dirty-contact research
hypothesis; it is **not a demonstrated universal upgrade**.

The initial estimated knot c0 is itself noisy and controls which
point F deletes. The deleted point may be genuine *geometric
onset evidence*, so re-estimating the lines after the deletion can
shift the intersection in the wrong direction. The mathematics and
a concrete curved-onset counterexample are in
[contact-curve-mathematics.md](contact-curve-mathematics.md#4-why-deeper-straighter-points-need-not-locate-the-first-touch).

[Complete recorded two-pass result](https://github.com/Nibbels/Repetier-Firmware/blob/19261cb00393867f8d0194504c76ac6d982d6862/zscan/2026-12-05/mechanics-approach-envelope/TWO_PASS_CROSSPOINT_RESULTS.md).

## 6. Chosen implementation and remaining limits

**Choose A**, keeping the existing single cooperative hinge fit with
its full-trace validation. A is at least as accurate in the median
of the holdout, retains more successful fits and avoids a second
complex candidate/state/time budget. We have **not** shown that
deleting one weak point could *never* help a particular nozzle,
nor that a physical printer has the modeled noise/filament
distributions. No new feature switch or alternative production
fitter should be added for a research-only marginal gain.

Also **do not** increase penetration or digit limits. The physical
bed may be softer than the DMS support and lower the effective
load-vs-Z slope, but heat-softened coatings and loaded nozzle tip
geometry can cause permanent indentation even below a
strain-gauge damage threshold. The [mechanics derivation](contact-curve-mathematics.md#6-mechanical-compliance-relaxation-and-peak-force-caution)
separates the series-spring argument from actual material limits.

To justify a future refit change, it would take **independently
grounded true-metal contact**, clean and dirty temperature-conditioned
raw DMS windows, real per-point loaded/free support and coordinate
spans, direct source-linked candidate comparison, full caller
retry/abort and no-contact safety evidence, and all four linked
AVR timing/resource/stack gates. The owner has explicitly **stopped
further loaded-point-count analysis for now**; no additional
measurement run or production patch is authorized by this page.

### Research archive and provenance

- [2026-12-05 mechanics and load envelope](https://github.com/Nibbels/Repetier-Firmware/tree/752a91492b15f71bfcea8480b1bc3348c59f80da/zscan/2026-12-05/mechanics-approach-envelope)
  contains model premises, ideal-elastic budget and relaxation state checks.
- The four individual results above are frozen by the linked,
  commit-specific evidence pages. These are **research-only
  independent numerical approximations**.
- The separate [full HBS noise/ADC replay](https://github.com/Nibbels/Repetier-Firmware/blob/2601d7cc2b5538196e6b7b80d517da3d08405df5/zscan/2026-12-05/noise-availability-253946ca/full-grid/README.md)
  *did* execute actual HBS caller and ScanProbe source with a dynamic
  sensor plant; **it did not compare A–F**. Do not mix its
  measured acceptance outcomes or durations with the artificial
  A–F fixed-coordinate grids.
- The deterministic two-pass generator and raw 121,920-row data
  were originally produced as a conversation artifact, **not
  checked into the repository**. This document and the
  immutable archived summary preserve the tested numbers
  without claiming that the raw CSV lives in Git.

The final software and real-printer calibration status is governed by
[the scan checkpoint](update-checkpoint.md) and
[Task0032](../../coordination/tasks/Task0032.md), **not** this
research selection.
