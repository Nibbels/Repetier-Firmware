# Release evidence and 10×10 traverse replay

Research continuation of [the contact interval and traverse derivation](scan-contact-and-traverse.md).
Firmware reference 4039b7b on draft PR #127. The following are deterministic
host experiments. The grid uses the branch's existing point sequence; the
two experimental release policies run separately in the actual-source ADC
point fixture. No printer-specific noise, stiffness or surface envelope has
been measured. Neither experiment changes an AVR image.

## Where the point acquisition fails

[Matched comparison](../../tools/scan-release-comparison.py) at 5cfb118.
1,920 attempts per policy and noise amplitude, identical case keys and
fixture reset, 17,280 total. Distinct trajectories consume conversions at
different positions/times even with the same seed. The unmodified coarse
approach triggers at either polarity outside its frozen idle ±10 digits.
The test knows where physical contact begins; controllers cannot use that
information. At noise 0, ±5 and ±10 respectively, 192, 444 and 1,068
attempts began release at a position still free of the bed. These counts
match the absence of a loaded witness on the plateau traces. In particular,
a longer release cannot recover those attempts by sampling more free space.

All alternatives use the same one-step maximum accepted height error
criterion. The plateau column uses the earlier offline interval re-estimate.
The one-step and load-bounded policies evaluate the interval incrementally
on the host, including the independent Python comparison on each accepted
trace. The latter policy chooses the greatest integer up to 32 that fits
(load − 22 − 0.005 × elapsed_ms)/102.4, with a minimum one-step withdrawal.
Here elapsed begins before the frozen local-zero window; the upper
stiffness and drift/noise allowance bound travel inside contact under the
model. Both stop on ambiguity after four steps without a loaded witness,
four steps beyond the upper bound, or 96 samples. Existing release travel
checks can end an attempt sooner. No extra compressive approach was added.

| Noise | Plateau + offline interval | One-step withdrawal | Load-bounded withdrawal |
| --- | ---: | ---: | ---: |
| 0 | 648 / 5.405 s | 632 / 18.546 s | 616 / 6.540 s |
| ±5 | 635 / 5.042 s | 654 / 15.671 s | 715 / 5.899 s |
| ±10 | 441 / 4.009 s | 608 / 9.099 s | 512 / 4.433 s |

Each cell gives accepted count and mean elapsed time **over all attempts**.
Cheap failures can lower that mean. At ±10, mean conversions were 25.48,
57.26 and 28.06 respectively. Maximum error among accepted points was 0.875
step in all three policies at ±10. Of the 1,920 load-bounded attempts there,
1,068 lacked a loaded witness, 340 had a height interval too wide, and 512
were accepted. At zero noise the corresponding counts were 192, 1,112 and
616. Finer withdrawal is costly and does not resolve a low-information curve
by itself. Do not select either trajectory as a shipping replacement.

## Falsification outside the linear plant

[Stress replay](../../tools/scan-release-stress.py) at b90ba72; load-bounded
policy, 256-step initial gap, 125 ms nominal conversion, ±5 noise, drift
−2/0/+2, four phases and seeds. Each disturbance is isolated. The height
oracle uses the original unloaded surface in the approach frame.

| Disturbance | Accepted / attempts | Accepted error >1 step | Largest error (steps) |
| --- | ---: | ---: | ---: |
| Nominal | 75/144 | 0 | 0.625 |
| Entirely free | 0/144 | 0 | — |
| Four-conversion blocks of signed noise | 80/144 | 0 | 0.625 |
| Conversion jitter +0/12/24 ms | 76/144 | 0 | 0.625 |
| Lost conversion on withdrawal | 0/144 | 0 | — |
| +40 digit step at first withdrawal move | 42/144 | 0 | 0.625 |
| +50 digit offset decaying with 500 ms time constant | 27/144 | 5 | 10.875 |
| +60 digits over three free steps (adhesion model) | 79/144 | 0 | 0.875 |
| Three steps of reversal play | 60/144 | 60 | 3.625 |
| Half minimum or above maximum stiffness | 0/48 each | 0 | — |

All 144 lost-conversion attempts aborted. Observed zeros for other
disturbances are limited to these cases. Reversal play makes encoderless
motor Z an inaccurate physical coordinate: once slack has been taken up,
the unloading curve can look exactly like a surface displaced by the play.
Denser reads on that branch alone cannot identify its datum. The 500 ms
relaxation violates the assumed baseline envelope near the reversal;
timestamp freshness does not distinguish it from a force change caused by
Z. Both results defeat a blanket one-step claim for the printer.

## What happens between measured points

[10×10 traversal replay](../../tests/heat-bed-scan.py) at 28ca24f, opt-in
`--traverse`. Real HBS and point state dispatch, 10 ms mock service ticks,
20 mm XY stride, 10 µm per Z step, ideal compression switch at the local
surface. Two noisy first-pass cells require revisits. A complete case has
103 nonzero commanded XY segments including two diagonals. The independent
oracle checks endpoints and analytical interior extrema of each segment.
The surface fixtures represent a single point-like nozzle, rigid tracking,
stationary temperature and no debris. Axis homing is mocked, queued XY
displacement is instantaneous, and elapsed ticks exclude physical travel
duration. These ticks compare sampling and recovery costs only.

| Test surface | Minimum gap with 100 µm lift | Minimum gap with 200 µm lift |
| --- | ---: | ---: |
| Flat | +100 µm | +200 µm |
| Plane rising 180 µm per 20 mm | −80 µm on first infeasible request | +20 µm |
| Same plane, opposite sign | −80 µm after direction reversal | +20 µm |
| Bilinear saddle | 0 µm on first infeasible request | +100 µm |
| 300 µm triangular ridge between adjacent rows | −200 µm, 10 crossings | −100 µm, 10 crossings |

For planes and saddle the oracle refuses the first intersecting request,
before movement. That refusal is a test instrument. For the hidden ridge
the oracle records collisions without applying mechanical damage or
interrupting mock travel, to show exactly what the sampled mesh could miss.
Both ridge runs stored 100 correct node heights; the largest ideal bilinear
error over 81 cell centers was 300 µm. Flat and ridge had identical service
ticks and conversion counts (34,930 ticks and 2,590 starts for 100 µm;
37,618 and 2,782 for 200 µm). A valid mesh and identical point timings
therefore cannot distinguish these two routes. All completed grids tracked
98 single visits plus two recovered cells. An injected partial inter-point
lift produced no subsequent queued XY segment or save. Fault handling still
uses its own retreat and homing rules. The original HBS host suite also
passed with the opt-in geometry disabled.

## What the approach already tells us without another move or ADC conversion

[Approach observation replay](../../tools/scan-approach-witness.py) records
the reading at the preceding coarse position, the contact-stop reading and
the mandatory fresh slow-settled reading at the unchanged stop position.
With compression-negative digits, require the decrease from the preceding
position to **each** stop reading to exceed 22 + 0.005 × elapsed_ms.
Each elapsed interval runs from the preceding sample start to the
corresponding decision time. Under the assumed noise/drift bounds an
entirely free signal cannot pass. This uses a common prior reading and
does not treat the two comparisons as independent votes. The rule only
supports that compressive force changed during approach. It supplies
neither the precise bed height nor permission for more descent.

On the matched ±10 matrix, requiring both stop readings to be more than
10 digits below the frozen idle still supported 192 of 1,068 free stops.
The displacement comparison supported **0/1,068 free and 852/852 loaded**
stops. Crucially, none of those 852 loaded stops was within one step of
first touch. We therefore varied initial gap across 290, 291, 292, 293
steps to straddle four approximately 73-step coarse increments. With this
independent geometry (125 ms conversion, same stiffnesses, four phases and
seeds, drift −5/0/+5), the distinction is much less complete:

| Noise | Loaded supported / loaded | Free supported / free | Supported among contacts ≤1 step deep |
| --- | ---: | ---: | ---: |
| 0 | 532/576 | 0/0 | 64/108 |
| ±5 | 521/576 | 0/0 | 69/122 |
| ±10 | 388/432 | 0/144 | 42/81 |

Across both matrices this comparison had no supported free stop in its
assumed model. Weakly loaded and entirely free remain indistinguishable
in some observations. A failed comparison must preserve the touch stop.
The result supports reusing already available readings before paying for
additional samples. It does not fix a wide unloading height interval.

## Decision and restart point

Keep the existing HBS sequence and clearance. The replay provides no
physical bound justifying a shorter lift. A normal first-pass next cell
remains unmeasured; positive gap must cover maximum rise over the whole
route including XY uncertainty, other fitted nozzle tips, thermal and Z
tracking error. Revisit diagonals need their own route bound.

For the next point experiment, retain every existing contact stop and force
limit. Use the measured displacement witness above as the first classification.
On ambiguous cases compare one additional stationary observation and a
bounded retry from established clearance, including the shallow-contact
matrix. Do not silently resume compression when confirmation fails.
Score full retry cost, false contacts and position relative to the original
approach datum. Before committing to AVR, challenge any successful design
against relaxation and reversal play; a mechanically justified play bound
or independent position evidence is needed for a physical precision claim.

[Next investigation: ambiguous coarse stops, stationary confirmation and bounded retry outcomes](ambiguous-contact-stops.md).
