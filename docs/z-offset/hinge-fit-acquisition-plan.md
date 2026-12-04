# Next bounded acquisition candidate: reuse coarse withdrawal

This is a concrete design for the next active-caller experiment, not an
implemented or executed motion change. It introduces no new allowed load,
downward travel or global retry budget. All sample selection and stopping
rules must use observed digits, executed positions and timestamps, never
the observer's physical force or true contact coordinate.

## Proposed sequence

1. Retain the current guarded coarse approach and the existing mandatory fresh
   coarse-release measurement at its reversal coordinate. Use that release
   window as the beginning of the fit trace. Keep the preceding fast-approach
   window as a separately labelled diagnostic: the same position can have a
   substantially different signal after the extra relaxation time. Do not
   silently pool those two histories as equally settled release samples.

2. Before spending a large first upward release move, reserve one intermediate
   spatial observation if three potential loaded coordinates have not yet been
   acquired. Split the already admitted positive move into two positive integer
   submoves when it has at least two steps. The intermediate target lies between
   the original start and admitted endpoint. Recheck ordinary force/travel and
   position admission after its fresh window before the remainder; do not
   blindly finish a previously planned displacement after an intervening fault.

   In the retained elastic K=131.072 example, the old coarse withdrawal visits
   -675, -641 and -636 steps, with only the first two physically loaded.
   Splitting the existing -675 to -641 upward displacement at -658 creates
   another spatial observation before -641. This illustrates the placement;
   it is not an executed candidate result or a guarantee that the midpoint
   remains loaded for an unknown physical curve. Whether useful loading is
   supported must be assessed from signed raw observations and fit diagnostics.

3. Keep withdrawing within the existing coarse-release bounds. After the first
   threshold-free window, obtain corroborating observations further upward.
   Reuse the eventual clearance endpoint and its existing three-reading average.
   For a three-position plateau check, split that same clearance displacement
   once, for example at its integer midpoint, and take one additional fresh
   window there. First threshold-free position, intermediate clearance position
   and final clearance position then supply three distinct candidate free
   locations without an additional descent or larger configured clearance move.

4. Evaluate A only after the required observations are available. A constant
   plateau can also be studied with the first and final free positions, avoiding
   the intermediate free window; that is the minimum-data alternative, not the
   primary three-position corroboration. Do not re-zero the acquisition service
   while touching. The fitted baseline is an estimator parameter; raw overload
   checks continue to use their existing independent references and extrema.

5. In a later selected replacement, this monotone coarse withdrawal could
   replace the current fine reapproach/fine release. This is the potential
   source of a net time saving. An additive experiment must initially account
   for every retained old phase; no savings can be subtracted before the active
   caller actually executes the replacement and preserves its outcome checks.

The compact experiment allows at most one extra split in the loaded portion
and at most one inside clearance. If that still leaves insufficient or ambiguous
data, report it through the existing bounded failure/retry handling. Do not
create an unbounded “keep collecting until the fit succeeds” loop or add descent
merely to obtain a third loaded point. A tiny first move may be unsplittable;
very low initial load can remain unidentifiable.

## Source bounds and ownership to preserve

The current coarse release remains limited by start height, signed coordinate
representation, previous-point proximity and twice the configured fast retreat
distance. The final clearance move retains its existing shared guarded-motion
admission and configured displacement. Dividing a positive segment does not
authorize moving beyond its original admitted endpoint. Exact physical travel
and clearance completion must be verified before XY movement.

The relative 8000-digit and absolute 10000-digit checks, fresh post-settle
acquisition, finite window retries, sensor fault handling, heater/foreground
service and external cancellation remain independent of the fit. Raw violations
must survive averaging and discarded windows. A positive withdrawal can still
change later signals through recovery and elapsed time; unchanged movement
direction alone does not establish an unchanged peak or a physical safety proof.

Publishing the fitted mark after the final clearance observation changes the
current state boundary: the present measured height is set before retreat.
The actual withdrawal start/endpoint must remain separate from the fitted mark.
Do not use an extrapolated mark to relabel an unexecuted position, silently alter
lastProbeZ/frame ownership, shorten clearance or assume mesh save semantics.

## Added ADC work, lower bounds only

At the model's nominal 125-ms conversion time, N fresh non-overlapping
conversions require at least 125*N ms of conversion time per new position.
The existing final clearance window remains three readings in both variants;
it is not counted as new work in this table.

| Added positions | Additional conversions N=1 / N=2 | ADC-only lower bound per point N=1 / N=2 | ADC-only lower bound over 100 points N=1 / N=2 |
|---|---:|---:|---:|
| One loaded midpoint; reuse existing final clearance for the second plateau location | 1 / 2 | 125 / 250 ms | 12.5 / 25 s |
| One loaded midpoint plus one clearance midpoint; three candidate plateau locations | 2 / 4 | 250 / 500 ms | 25 / 50 s |

These are nominal conversion-time floors, not actual added whole-scan times.
Retaining a full 100-ms slow-settle interval at each added stop contributes
another 100 or 200 ms per point for the one-/two-stop designs, before trigger
alignment, minimum spacing, movement, dispatch, bus service or unstable windows.
Under that non-overlapped settling design the corresponding nominal floors are
225/350 ms for one stop and 450/700 ms for two stops (N=1/N=2).
The real ADS1100 rate tolerance and firmware scheduling require actual caller
timing; neither these floors nor hypothetical removal of old fine phases is a
printer performance forecast.

## Why start with coarse withdrawal rather than final fine release?

The coarse path already records appreciable unloading range. In the retained
quiet K=65.536 series it supplies five loaded positions; K=131.072 supplies two,
so one added intermediate position addresses the concrete support gap.
Most final fine releases offer only two loaded positions plus one free point,
with just a few microsteps of loaded span. Extra withdrawal after release cannot
recover loading positions already skipped. Collecting another loaded point
there would require changing the preceding approach or subdividing its
already-minimal one-step withdrawal, which is not generally possible.

The coarse curve also sees more relaxation and potentially nonlinearity. This
is a tradeoff to measure, not a reason to assert it is already more accurate.
The same timestamped tuples must support A/B arithmetic comparisons before
introducing additional trajectories. A requires only a plateau level; B still
needs independently observed free spatial slope and may conflate time drift
with the nonuniform space/time schedule.

## Ambiguities that more points do not automatically solve

- A load-like electrical disturbance can produce a fitted kink without contact.
- Temporary recovery moves the free-contact surface; its fitted root need not
  be the relaxed geometric bed. Existing load history and timing matter.
- Different compliance, residue compaction and transition curvature can turn a
  common offset into spatial shape error or a scan-to-scan offset change.
- More measurements at one position do not create spatial support. The current
  eight-entry gauge history cannot automatically be assumed to retain an entire
  multi-position N=2 trace; a bounded representation and actual resource costs
  need explicit implementation assessment.
- Plateau agreement across positions is evidence under an assumed nuisance
  model, not an uncalibrated universal proof. Failures and missing marks remain
  in the full-scan denominator.

The active experiment should compare the unchanged current/N=2 controls with
this bounded acquisition candidate, including previous noise, wave and late-
release counterexamples, actual source guards, complete caller/save behavior,
fixed-offset transfer across independent repeated scans and measured resources.
