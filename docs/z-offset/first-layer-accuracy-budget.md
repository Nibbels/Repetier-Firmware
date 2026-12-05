# First-layer gap accuracy budget

Status: derived engineering targets and offline analysis of retained CI data,
2026-12-03. No firmware tolerance or candidate has been selected. No new plant
run, firmware build, CI qualification or hardware action is claimed by this
offline analysis. The later [Community comparison](community-scan-comparison.md)
has a separate new host-CI run and retained actual archive.

## Requirement and decision

The owner supplies a nominal nozzle-to-bed gap of 0.1 mm on a smooth bed and
occasional adjustments of roughly +/-50 um to change first-layer compression,
accommodate adhesion/material, or compensate a mesh error. This is a process
requirement, not a measured printer capability. The stated adjustment is
neither an error allowance nor a confirmed menu limit or resolution.

A useful provisional objective is **at most +/-10 um of remaining actual gap
error**, after a suitable global height calibration, over the relevant print
area and first-layer time. This corresponds to 10% at a 100-um target gap and
20% if the intended target is actually reduced to 50 um. Allocate at most
**+/-5 um to the original measured-node scan shape error** as a working design
budget, leaving at most 5 um for all remaining effects combined. Neither
allocation has been qualified on this printer.

The retained research results make this scale plausible for selected quiet
model conditions. They do not establish it generally: a retained saved-grid
counterexample still needs +/-12.109375 um even with the best possible global
correction, before interpolation, later movement or thermal changes. A
directional contact witness by itself is therefore still not selected as a
height-publication qualifier.

The subsequent direct historical/current probe-core experiment adds a
separate noise counterexample: both cores complete 100 points, but the
current core accepts one without contact at +116.796875 um geometric
error. Its point-sequence PTV requires at least +/-58.203125 um even after
an ideal global correction; Community's remainder in that same case is
+/-1.953125 um. This does not change the retained full-caller tables below
and is not an actually sampled spatial mesh. It strengthens the conclusion
that fine command resolution alone does not establish reliable gap accuracy.

## 1. From the desired gap to an explicit accuracy target

Let the intended gap be $h_* = 100 + p$ um, where $p$ is an intentional process
offset. Let $e(x,y,t)$ describe unintended geometric error and $c$ a constant
correction for a common height bias:

$$
h(x,y,t)=h_*+e(x,y,t)+c.
$$

If a -50-um adjustment only removes a +50-um bias, the intended physical gap
can remain 100 um. If it intentionally presses the deposited material more,
the new intended gap may instead be 50 um. These uses must not be conflated.

No universal allowed relative error follows from the nominal gap alone.
Material, deposited volume, surface condition and the desired result also
matter. We choose 10% and 20% as explicit engineering comparison levels:

| Intended physical gap | 10% maximum gap error | 20% maximum gap error |
|---|---:|---:|
| 50 um | +/-5 um | +/-10 um |
| 100 um | +/-10 um | +/-20 um |
| 150 um | +/-15 um | +/-30 um |

Thus +/-10 um is a useful total working target for the stated operating range.
+/-20 um at 100 um is a broader comparison band, with less process reserve;
it is not a guaranteed adhesion limit. Requiring 10% even at a genuine 50-um
gap would instead require +/-5 um total. Merely avoiding nozzle contact,
$E<h_*$ for an otherwise smooth reference, is much weaker than obtaining
uniform first-layer deposition.

### Geometric sensitivity of the deposited line

The official [Slic3r flow model][slic3r] represents a flattened line by a
rectangle and two semicircular ends. For width $w\ge h$,

$$
A=hw-(1-\pi/4)h^2,\qquad
w(h)=A/h+(1-\pi/4)h.
$$

As an illustration only, take nominal height 100 um, nominal width 400 um,
and constant deposited volume per unit length. The 400-um width is not an
assertion about the owner's nozzle. Approximating gap by deposited height:

| Gap | Model width | Change from 400 um |
|---|---:|---:|
| 80 um | 490.343 um | +22.59% |
| 90 um | 439.914 um | +9.98% |
| 100 um | 400.000 um | 0% |
| 110 um | 367.733 um | -8.07% |
| 120 um | 341.202 um | -14.70% |

This explains why a 10-20-um height error can matter at a 100-um gap even
though it is small in absolute units. It is not a deposition or adhesion
simulation: neighbouring lines, material flow, temperature and surface
texture are absent. [Prusa's first-layer guidance][prusa-first] describes
the corresponding practical symptoms of excessive and insufficient gap;
it does not supply a universal +/-10-um tolerance. Its [Live Z guidance][prusa-z]
also supports distinguishing intentional compression/adhesion adjustment
from unwanted positioning error.

## 2. What one global adjustment can and cannot correct

For a finite measured error field define

$$
m=\min_i e_i,\quad M=\max_i e_i,\quad
a=(M+m)/2,\quad r=(M-m)/2.
$$

After adding a constant $c$, the largest absolute node error is

$$
E(c)=\max(|m+c|,|M+c|)=r+|a+c|.
$$

Consequently the optimal minimax correction and remaining error are

$$
c^*=-a,\qquad E^*=r=\frac{\mathrm{PTV}}{2},
\qquad \mathrm{PTV}=M-m.
$$

A common 30-um bias can be removed completely in this idealization. A local
30-um discrepancy against otherwise correct points cannot: the best
constant correction leaves +/-15 um. A node-error target $T$ requires
PTV <= 2T, even if the global correction is perfect.

This is an optimistic lower bound with known geometric truth, a continuous
correction and perfect application of that correction. An operator cannot
necessarily identify it, and finite menu/motion resolution is not included.
Subtracting the mean minimizes squared error, not maximum local error.
PTV refers to **error against the true surface**, not the height range of the
mesh itself: a strongly curved bed can be measured correctly.

For a purely hypothetical restriction $c\in[-C,C]$,

$$
c^*_{C}=\operatorname{clip}(-a,-C,C),\qquad
E^*_{C}=r+\max(|a|-C,0).
$$

The archived analysis includes $C=50$ um only as a sensitivity scenario.
There is no assertion that the firmware has that adjustment limit. If a
bounded total command $q$ must both produce intentional offset $p$ and
correct the bias, its residual would instead be
$r+\max(|p-a|-C,0)$ with $q^*=\operatorname{clip}(p-a,-C,C)$.
The owner's typical adjustment must not be spent twice in such a scenario.

## 3. Complete gap budget, interpolation and rough surfaces

A conservative budget sums bounds on separately defined contributions:

$$
E_\mathrm{gap}\ \le\
E_\mathrm{node}
+E_\mathrm{between}
+E_\mathrm{coordinates/arithmetic}
+E_\mathrm{reference/time/motion}.
$$

The last group includes the remaining error in global calibration, changed
homing/reference state, motion realization and scan-to-print changes, to the
extent they are not already counted in the other terms. Splitting terms
does not make their bounds known. Do not double-count the same mechanism.
Root-sum-square addition would need justified statistical assumptions; it
does not replace this worst-case budget for correlated drift or outliers.

Under the provisional +/-10-um total objective, a +/-5-um scan-node allocation
leaves only 5 um for **all** other terms together. A 6.25-um node error could
fit the total target only if all remaining error stayed within 3.75 um.
A 2.734375-um node error leaves 7.265625 um, subject to all the qualifications
about ideal global correction and the model.

### The space between measured nodes

For a twice continuously differentiable true surface $H$ within a measured
cell, suppose $|H_{xx}|\le M_x$ and $|H_{yy}|\le M_y$. Ideal bilinear
interpolation $I$ of the true corner heights then satisfies

$$
|H-IH|\le M_x\Delta x^2/8+M_y\Delta y^2/8.
$$

Write $I=L_xL_y$ and
$H-IH=(H-L_xH)+L_x(H-L_yH)$. The one-dimensional interpolation remainder is
bounded by $M\Delta^2/8$; inside the cell the weights of $L_x$ are
nonnegative and sum to one. This proves the bound. Functions
$a+bx+cy+dxy$ are represented exactly, but arbitrary mixed functions are not.
The same nonnegative weights ensure that uniformly bounded corner errors
are not amplified by ideal interpolation.

For illustration, a one-dimensional surface
$H(x)=50\cos(2\pi x/100)$ um with $x$ in mm has amplitude 50 um, full
height range 100 um and maximum curvature 0.197392088 um/mm^2. For a cell
centred on a maximum:

| Measured-node spacing | Curvature bound | Actual midpoint error in this example |
|---|---:|---:|
| 20 mm | 9.869604 um | 9.549150 um |
| 10 mm | 2.467401 um | 2.447174 um |

Even perfect corner measurements can therefore use most of a 10-um budget.
Halving node spacing quarters this curvature-bound term, but does not reduce
sensor drift or motion error by itself. Neither the example surface nor a
particular suitable spacing has been measured on the owner's bed. Outside
the measured domain, a clamped boundary extension has no guarantee from
this interior interpolation proof. Additional computed points do not supply
new measurements; see also [Klipper's description of bed-mesh limits][klipper-mesh].

### Current integer interpolation

Source inspected at the qualified candidate
`bc7f925f306b07f089607f56139d8043d3101ff7`:
[BedMeshInterpolation.h](https://github.com/Nibbels/Repetier-Firmware/blob/bc7f925f306b07f089607f56139d8043d3101ff7/Repetier/BedMeshInterpolation.h) and
[BedCompensation.h](https://github.com/Nibbels/Repetier-Firmware/blob/bc7f925f306b07f089607f56139d8043d3101ff7/Repetier/BedCompensation.h).

`depthAt` performs two X interpolations followed by one Y interpolation.
`scaledDelta` calculates its integer quotient with truncation toward zero,
with a 32-bit product in the bounded fast path and a 64-bit product otherwise.
For validated spans and stored signed 16-bit heights, these products fit:
the maximum fast-path magnitude is $65535^2$, less than $2^{32}$.
Each intermediate height stays between its endpoint heights.

Relative to ideal bilinear interpolation on the **same integer coordinates
and heights**, the X errors have magnitude <1 Z step. The Y stage averages
them with nonnegative weights and introduces another error <1 step:

$$
|\widehat I-I|
=|(1-v)\epsilon_\mathrm{front}
+v\epsilon_\mathrm{back}+\epsilon_y|<2\ \text{Z steps}.
$$

This is a two-stage bound, not a three-step sum. At the retained model's
1280 steps/mm, a step is 0.78125 um and this additional arithmetic error is
<1.5625 um. This does not establish physical positioning accuracy and
excludes prior coordinate conversion, generated edge supports, node
measurement error and mechanics. The new post-processing does not execute
interpolation or a print. This source-level arithmetic argument is separate
from the raw-node results below.

Combining the conditional interior terms gives

$$
|H-\widehat I|<
E_\mathrm{node}+M_x\Delta x^2/8+M_y\Delta y^2/8+2q_Z.
$$

The remaining coordinate, reference, temporal and motion terms must still
be supplied. At 1280 steps/mm, allocating 1.5625 um of the 5-um non-node
budget to this arithmetic bound leaves 3.4375 um for all other non-node
effects combined; no such combined physical bound is established.

### Texture and changing reference conditions

A rough plate does not justify an automatic larger error allowance. A
macro-surface reference, local asperity height and material filling of
valleys are different quantities. If the surface is represented by
$H_\mathrm{macro}+r$ and the relevant positive asperity bound is $r_\mathrm{peak}$,
then a geometric clearance bound would involve
$h_*-E-r_\mathrm{peak}$ over the nozzle footprint. That bound requires an
actual definition and measurement of the reference and asperities; no such
roughness data were supplied. A generic Ra value alone is not that maximum.

Different sheet calibration is supported by [Prusa][prusa-first], partly
because sheet thickness changes. It does not define a universal peak/valley
reference for all textured beds. [Klipper's probe guidance][klipper-probe]
separately discusses repeatability, location bias and temperature bias.
A quiet repeatable signal does not by itself establish geometric accuracy.

The owner's warm hanging-load increment of 1689 digits per reweighed
1000 g supplies an approximate **force** scale for that loading direction.
It supplies no displacement calibration, scan-direction symmetry or bound
on the first-layer gap. The short filament spacer in that observation has
no hotend/DMS contact. Conditional lasting zero shifts after strong bending
also cannot be interpreted as a known height shift. See the separate
[physical-observation record](empirical-load-observations.md).

## 4. Offline reanalysis of the retained raw grids

The [analysis script](../../research/scan-first-layer-gap-budget-analysis.py)
reads pinned retained artifacts and writes the
[complete results](../../research/scan-first-layer-gap-budget-results.json.gz).
It does not execute firmware or the mechanical plant. All 189 normal-case
records, including aborts, remain in the output; saved-grid metrics are
computed only for complete saved grids.

For each original saved node:

$$
e_i=1000z_{\mathrm{steps},i}/1280+H_\mathrm{final}-z_{\mathrm{truth},i}.
$$

All retained truths are the fixed plane -499.609375 um; initial, recorded
and final modeled homing origins are zero. The script explicitly checks
this restricted frame and independently reproduces every archived
maximum-error and final-frame-error value with available points. Each saved
grid must have exactly the 100 unique original node indices. The geometric
height error is not substituted with instantaneous modeled free gap:
those quantities differ under play/compliance. Stored Z-node quantization
is already included in these step-derived node errors; do not add it again
as a separate budget term. Later interpolation truncation is distinct.

The normal corpus has 63 attempts per mode and includes adversarial
disturbances and three historical landing policies. It is not a probability
sample and those policies are not selected production modes.

| Mode | Saved / attempted | Aborted | Saved grids within +/-5 um | Within +/-10 um | Within +/-20 um |
|---|---:|---:|---:|---:|---:|
| Observe | 46 / 63 | 17 | 18 / 46 | 19 / 46 | 19 / 46 |
| Directional both | 22 / 63 | 41 | 21 / 22 | 22 / 22 | 22 / 22 |
| Directional repeat both | 21 / 63 | 42 | 21 / 21 | 21 / 21 | 21 / 21 |

The budget columns use the best continuous global correction for each
saved grid. In terms of all attempts, the +/-5-um counts are 18/63,
21/63 and 21/63. An aborted grid is neither an accurate completed scan nor
a saved bad grid; rejection and useful completion must both be reported.

| Worst metric over saved grids, um | Observe | Both | Repeat |
|---|---:|---:|---:|
| Absolute node error before correction | 1493.359375 | 12.890625 | 5.859375 |
| Within-grid error PTV | 1492.968750 | 12.500000 | 5.468750 |
| Ideal minimax remaining error | 746.484375 | 6.250000 | 2.734375 |
| Remaining error with hypothetical +/-50-um correction limit | 1443.359375 | 6.250000 | 2.734375 |

The budget counts do not change under the +/-50-um correction scenario.
All 24 Observe wave grids needing more than 50 um of correction already
fail all three budgets even with unlimited correction. Three additional
Observe noise grids exceed 20 um after ideal correction.

In all modes, the twelve saved elastic/Relax73 grids have PTV zero and a
common +0.390625-um bias. They illustrate an ideally removable global error.
The only Both grid exceeding 5 um is noise case 13 with the old landing
policy: PTV 12.5 um, minimax remainder 6.25 um. Repeat improves that case but
aborts another case that Both saved. Both therefore achieve 21/63 within
the proposed 5-um node allocation. The retained
[contact-witness study](contact-witness-research.md) also records the extra
modeled time/retries. More repetition is not selected merely because the
worst error among the surviving grids is smaller.

### Separate late-release counterexample

This challenge is outside the normal 63-case denominator. All three modes
save the same original values:

| Quantity | Value |
|---|---:|
| 99 node errors | +0.390625 um each |
| One node error | +24.609375 um |
| Error PTV | 24.218750 um |
| Ideal added global correction | -12.500000 um |
| Remaining error range | -12.109375 to +12.109375 um |
| Mean original error | +0.6328125 um |
| Original RMS error | 2.4914404 um |

Thus a small mean or RMS does not establish the same uniform pointwise
tolerance. At known node count N, the general bound max(abs(error)) <=
sqrt(N) * RMS still permits the observed outlier. Correcting
to the 99 normal points instead leaves the outlier at +24.21875 um.
The minimax correction reduces its magnitude by shifting all other points;
it does not remove the spatial discrepancy.

Only if all subsequent transfer and other gap errors were zero would the
best-corrected stored error translate directly into 87.890625-112.109375 um
for a desired 100-um gap, or 37.890625-62.109375 um for 50 um. These are
geometric illustrations, not simulated or measured first-layer prints.
The node remainder is already 12.11% at 100 um and 24.22% at 50 um.
It fails the proposed 10-um total objective before other terms are added.
The historical raw 20-um diagnostic flag is not an acceptance criterion.

### Scope of the saved grids

The original measured nodes form a 10x10 grid from 20 to 200 mm. In the
archived RF1000 fixture, actual extracted grid preparation and save-admission
logic extend this to 12x12 depth supports over 0-245 mm, in 13x13 storage
including headers. The save mock checks preservation of the 100 original
values. The raw output is not a complete dump of the prepared grid.

Padding copies boundary heights and introduces no common frame shift.
In the counterexample, the bad original corner also produces three equal
edge supports. The known flat model and endpoint-preserving interpolation
permit a separate no-overshoot argument, but do not validate unknown real
interior bed curvature or mechanical realization. This reanalysis executes
neither between-node compensation nor first-layer printing. EEPROM transport
is mocked; every saved record has `reloaded_at_ms = -1`.

These are deterministic corpus results. Saved fractions are not estimated
printer reliability, aborts are not necessarily real-world frequency, and
the warm static load measurements do not calibrate the temporal plant.

## 5. Provenance, reproducibility and disposition

The script pins compressed input hashes, verifies every archive-manifest
member hash, checks raw-data hashes and records inspected source hashes.
Historical harness versions remain distinct; no old run is relabelled as
a run on the analysis commit.

| Input | SHA256 |
|---|---|
| `scan-dynamic-caller-results.jsonl.gz` | `a25a42341261b3e079f5b11ad8b9136929e2b2f1f33a690055f4793ecd2ab683` |
| `scan-contact-witness-active-results.tar.gz` | `560077c4cdcc14391a50a6ae60a7f1cfc6886b4bc63c91c5526f0ade1b6b5f39` |
| `scan-contact-witness-late-release-results.tar.gz` | `98f25c3c31aeb678e887a50f59d3c09c76eed1f4952e6f05f55b2ac6cb68ab94` |

Original Observe source:
`7612ca456e7c5b1527e39029822461ee776fae82`.
Active candidates:
`38e9c5f451241bfc299b4502ce58f38c7a56f2e6`,
[Research #30](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47111802711).
Late-release challenge:
`a95e5bf58e491e8079d920a0e906201b4e61596c`,
[Research #31](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47114544563).
Full raw hashes, manifests, per-grid distributions and source comparisons
are embedded in the result.

| New analysis artifact | SHA256 |
|---|---|
| Analysis script | `fd75d93477e980057f3d2bc088fc78b8563d278630006dd2f76fe259924909e5` |
| Compressed result, 14207 bytes | `621e0b1dc66899be70fc207ecaf0df047633745e1004ed4f8666dc9d0b4b1ab9` |
| Decompressed JSON, 298097 bytes | `a4b196863367350e9f42ddf3511ef33d0e7398762d49d9423e487011210f3e3a` |

For reproduction, the script accepts `--repository` for the retained source
root and `--output` for an uncompressed JSON destination. The checked-in
result uses gzip with mtime zero. The script's own SHA256 is included in
provenance. The numerical summaries, all per-grid results and the challenge
were also checked against the independently produced initial reanalysis;
adding the geometric examples changed none of those results.

This is an offline post-processing record. The exact qualified scan firmware
remains `bc7f925f306b07f089607f56139d8043d3101ff7` against target
`f4e2f5566666cbe6bb83874c8d60dc592aaea031`, with the separate
[integration audit](evidence/scan-integration-bc7f925f.json).
Target `3ad16afcfa982a5e7374b6d578edbfdf97bfbf0d` has not been imported or
qualified with this scan candidate. The research branch preserves this
analysis without changing the executable candidate or its resource costs.

**Next decision:** assess any proposed publication rule against an explicit
remaining-height budget, including residual compression, coordinate
reference and release delay, while retaining the counterexample and all
fault/retry controls. Keep the 5-um node allocation provisional until the
other terms can support the 10-um total objective. Preserve force, travel,
fresh-sample, retreat/clearance, service and finite-retry protection. No
arbitrary ADC threshold, added repetition or tighter landing target is
selected by this report.

[slic3r]: https://manual.slic3r.org/advanced/flow-math
[prusa-first]: https://help.prusa3d.com/article/first-layer-calibration-i3_112364
[prusa-z]: https://help.prusa3d.com/article/live-adjust-z_112427
[klipper-mesh]: https://www.klipper3d.org/Bed_Mesh.html
[klipper-probe]: https://www.klipper3d.org/Probe_Calibrate.html
