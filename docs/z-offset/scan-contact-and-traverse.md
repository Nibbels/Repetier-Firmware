# Bed mesh research handover: measuring a point and clearing the next path

Research design for draft PR #127, based on a520ac6. Source owners:
[point probe](../../Repetier/ScanProbe.cpp),
[mesh scan](../../Repetier/HeatBedScan.cpp),
[mesh interpolation](../../Repetier/BedMeshInterpolation.h).
The tested trajectory and all proposed bounds below belong to host research.

## Infer a contact interval from unloading

Let z increase away from the bed, h be the zero-compression surface coordinate
at fixed XY, and q be signed corrected DMS digits (compression lowers q).
For monotone unloading after mechanical settling, model q = b(t) − F(p) + e
with p = max(h − z, 0), F(0) = 0. Over the observed unloading branch assume
0 < k_min ≤ ΔF/Δp ≤ k_max. Separate time drift |Δb| ≤ R Δt and bounded sample
error |e| ≤ N. This permits variable unloading stiffness and an unknown idle
offset. It requires a stationary root, reversible unloading on this trace
and no tension, creep, stick-slip or step in filament load beyond the envelope.
A loaded plateau violates the positive lower stiffness assumption. These
are hypotheses to challenge, not measured properties of a printer.

For any earlier and later settled samples i,j with z_j > z_i, set
d = z_j − z_i, D = q_j − q_i and E = 2N + R Δt + Q. Q covers digit rounding
of model components. Bound Δt by latest possible end of j minus earliest
possible start of i when the conversion's effective timestamp is uncertain.
Use unwrapped relative time; drop stale, mixed-position or pre-settle reads.
The released compression x = min(d, max(0, h − z_i)) obeys

    max(0, (D − E)/k_max) ≤ x ≤ min(d, (D + E)/k_min).

Reject if left exceeds right. A strictly positive lower endpoint l implies
h ≥ z_i + l. An upper endpoint u strictly below d implies h ≤ z_i + u.
Intersect those constraints over distinct pairs; empty, one-sided or wide
results cannot publish a cell. In particular a completely free trace with
noise inside the envelope cannot produce a positive lower witness. Adjacent
differences share noise terms: adding them as independent votes exaggerates
the evidence. Longer baselines work because displacement can grow faster than
the bounded difference error. With N=10, R=5 digits/s, Δt=0.4 s and Q=2,
E=24 digits. One nominal 25.6-digit step may only provide a weak witness;
two loaded steps give 51.2 digits before nuisance. Do not add compression
merely to obtain evidence. A weak trace should cost availability.

If [L,U] survives, choose the nearest integer to its midpoint and check the
larger distance to either endpoint against the proposed **one Z step**
research error budget, including rounding. Also require an observed position
above U for evidence of point-local unloading. Neither the fitted surface
nor the estimated baseline owns overload protection. Freeze the original
idle reference and retain the independent signed relative/absolute force
limits, fresh conversions, travel limits, guarded motion and cancellation.
A time-slope filter alone cannot identify geometry during Z motion.

The observable bound assumes calibrated k_min, k_max, R, N and step units.
If they are unknown, a slowly relaxing force at a fixed clearance and a
moving contact can produce the same observations. A small fitted residual
cannot resolve this ambiguity. Evaluate identifiability on host traces before
selecting any estimator, cheaper streaming representation or AVR arithmetic.
