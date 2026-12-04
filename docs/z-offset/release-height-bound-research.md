# Conditional physical gap bound during fine release

## Status and question

**Mathematical research proposal under the existing host model.** This note
selects no firmware guard, tolerance, new movement or height estimator. It does
not establish calibrated RFx000 mechanics or a hardware accuracy guarantee.
The [physical load observations](empirical-load-observations.md) do not identify
the stiffness, play or dynamic assumptions used here.

The [contact-witness research](contact-witness-research.md) retains a fixed
bounded-offset counterexample: genuine loading/unloading evidence passes both
directional rules, but the caller publishes a point with a 24.609375 um free
gap. The next narrow question is whether existing consumed observations can
also bound the distance from a positively loaded fine-release position to the
measured endpoint. A contact witness alone does not provide that distance.

## Definitions and premises

Use increasing Z for withdrawal. Let `u(t)` be commanded Z in model um, `Z(t)`
the actual coordinate of the plant's play output, and `t_f` the instant at which
the scan records its measured Z. `u_f = u(t_f)` is that measured coordinate,
not the later position after the publication retreat.

The theorem requires all of the following:

1. The XY point, coordinate frame, step-to-distance mapping and relaxed surface
   `H0` remain fixed from the possible loaded acquisition until `t_f`. There is
   no homing/reference change, thermal surface shift or other surface motion.
2. The mechanics are exactly the nonadhesive, massless SLS in
   [scan-dynamic-plant.h](../../tests/scan-dynamic-plant.h), with constant
   `K > 0`, `tau > 0`, `0 <= alpha < 1` and `q >= 0`. Its contact force and
   instantaneous zero-force surface are

       c = H0 - Z
       y = alpha * q
       F = K * max(0, c - y)
       H_free = H0 - y

   During contact, `q' = (c - q)/tau`; while detached,
   `q' = -(1-alpha)*q/tau`. At `c = y`, both derivatives agree. The model starts
   at `q = 0` and preserves `q >= 0`. Commanded position changes do not reset or
   jump `q`. There is no adhesion, plastic set, extra preload force or separate
   mechanical memory outside this specified model.
3. Actual motion follows the persistent centred play operator with fixed
   half-width `rho >= 0`:

       Z_new = max(u_new - rho, min(Z_old, u_new + rho)).

   Its initial state is consistent: `u - rho <= Z <= u + rho`. From the
   positively loaded instant through `t_f`, commanded motion is nondecreasing.
   The play output is then also nondecreasing. Independent motion, overshoot,
   lost steps or a frame change are outside this premise. When the loaded
   instant is unknown, the observation audit must establish this monotonicity
   for every possible such instant; a leg label at consumption alone is not
   sufficient.
4. The actually consumed ADC values have valid identity, timing and correction
   epochs, compression decreases their digits, and the declared pairwise
   nuisance envelope is valid. Each force observation is a normalized average
   with nonnegative weights over its actual acquisition support. Unmodelled
   non-contact loads must be covered by the nuisance premise; they cannot be
   silently attributed to bed contact.

`F` may remain in the model's digits-equivalent force units. Only its sign and
the stated dynamics enter this proof. No stiffness or force scale is learned
from an attached mass here.

## From an ADC pair to an actual loaded instant

For two distinct consumed acquisitions in one valid epoch, write their
corrected readings as

    d_i = b - Fbar_i + e_i
    d_j = b - Fbar_j + e_j.

Here `Fbar` is the nonnegative aperture average of contact force, and all allowed
offset variation and quantization belong to `e`. Suppose the directed pair
satisfies `d_j - d_i > E_ij` and `abs(e_j - e_i) <= E_ij`. Then

    Fbar_i - Fbar_j > 0, hence Fbar_i > 0.

A positive average of a nonnegative integrable force implies that `F(t) > 0`
on a set of positive acquisition weight. In particular, there exists an actual
instant `t_*` in acquisition `i` with `F(t_*) > 0`. It does not identify that
instant, the force at read/consumption time, or an exact conversion endpoint.
Let `Z_* = Z(t_*)` and `u_* = u(t_*)`.

The existing time envelope uses the conservative interval
`I_i = [startedAtMs_i, readAtMs_i + 1)` after valid clock unwrapping. The upper
edge includes the whole integer read-time bin. The duration/order checks remain
bounded to less than `2^31` ms. No physical ADC endpoint from the plant may be
substituted for these software observations.

For spatial inference, establish a conservative value `u_min_i` with

    u_min_i <= u(t) for every possible t in acquisition i.

One sufficient construction is the minimum commanded Z over the entire
conservative time interval, including every compatible intermediate movement
and both endpoint positions of a movement whose time bin overlaps it. This
requires complete movement/frame information. The minimum of the consumed
sample positions alone is not automatically such a bound. If a separate causal
argument proves that the actual acquisition was motion-free, its constant
commanded position may instead be used directly.

The signal and spatial arguments use different information: the broad time
interval makes `E_ij` conservative, but does not imply constant Z throughout
that interval. If subsequent motion may descend after a possible `t_*`, this
theorem is blocked even when a numerical minimum Z can be computed. It must not
be rescued by assuming that the consumption phase also describes the entire
acquisition history.

## SLS invariant after genuine contact

At `t_*`, positivity of force gives

    D = H0 - Z_* > y_* >= 0.

In particular `D > 0`. Subsequent nondecreasing actual Z gives `c(t) <= D`.
Consider the candidate upper barrier `y = D`. During contact,

    y' = (alpha*c - y)/tau
       <= (alpha*D - D)/tau
       = -(1-alpha)*D/tau < 0.

While detached,

    y' = -(1-alpha)*y/tau,

which is also negative at that barrier. The state starts below the barrier and
is continuous through position jumps and contact transitions, so it cannot
cross upwards: `y(t) <= D` through `t_f`. For `alpha = 0`, `y` is identically
zero and the same conclusion is immediate. Therefore

    H_free(t_f) = H0 - y(t_f) >= H0 - D = Z_*.

This argument does not assume that `H_free` itself is monotone. In particular,
the SLS state may initially continue evolving during withdrawal; the barrier
above is the property required for the bound.

## Play displacement bound and observable conclusion

For nondecreasing `u` after `t_*`, the centred play solution is

    Z(t) = max(Z_*, u(t) - rho).

Because `Z_* >= u_* - rho`, it follows that

    0 <= Z(t_f) - Z_* <= u_f - u_*.

Combining this with the SLS invariant bounds the positive free gap at the
measurement instant:

    g_f = max(0, Z(t_f) - H_free(t_f))
        <= Z(t_f) - Z_*
        <= u_f - u_*
        <= u_f - u_min_i.

Thus a correctly localized positive fine-release acquisition supplies a
**one-sided physical free-gap bound at the measured endpoint**. No numerical value of `K`, `tau`,
`alpha` or `rho` is needed to evaluate its right-hand side, but the structural
model assumptions remain necessary. Among independently valid acquisitions,
the largest certified lower position gives the smallest such bound.

## Fixed late-offset example

The retained counterexample contains these consumed fine-release observations:

| Observation | Commanded Z, steps | Corrected digits | Start ms | Read ms |
|---|---:|---:|---:|---:|
| Lower acquisition i | -640 | 466 | 11959 | 12088 |
| Higher acquisition j | -639 | 492 | 12217 | 12346 |

Their conservative pair span is `12346 + 1 - 11959 = 388 ms`.
The difference is `26` digits, exceeding `E = 22 + 0.005*388 = 23.94`.
It therefore certifies positive averaged load in acquisition i under the valid
nuisance premise. Its conservatively localized commanded lower position is
`-640` steps. The measured endpoint is `-608` steps at 1280 steps/mm, giving

    u_f - u_min_i = 32 * 1000/1280 = 25 um.

The independent plant reports an actual free gap of `24.609375 um`, consistent
with this upper bound. The corresponding quiet example ends at `-639` steps,
one step above the same last positive-load position. The historical 20-um
comparison remains a research metric, not a tolerance calibrated by this note.

The acquisition audit must preserve an important distinction. In the offset
trace the next upward move, `-640 -> -639`, has the same integer time 12088 as
the read/consumption of the first row. Therefore commanded Z is **not constant
through the full numerical interval** `[11959, 12089)`. Its conservative minimum
nevertheless remains `-640`. A causal argument may separately establish that
the physical acquisition completed before that move. Using the shallower
edge `-639` instead would give only `31 * 1000/1280 = 24.21875 um`, already
contradicted by this trace's actual `24.609375 um` gap. The lower spatial edge
is therefore essential.

The source audit supports causal acquisition-position assignment for the current
extracted caller: FineRelease requests one sample after the preceding synchronous
move, acquisition start must follow measurement-begin plus settling plus one
millisecond, and there is no reentrant scan/pressure dispatch during that move.
Acquisition acceptance/consumption precedes the next move. The first FineRelease
use may reuse the terminal FineApproach acquisition through a motion-free
fallthrough; a new phase label does not create a new acquisition. These claims
depend on the actual [probe](../../Repetier/ScanProbe.cpp),
[measurement](../../Repetier/PressureMeasurement.h) and caller/fixture control
flow. A/S/M observations alone do not prove movement beginnings, an unchanged
XY point or a common frame epoch. No general trace qualification may replace
those source-dependent premises with blanket time-box stationarity.

## Limits and bounded next question

The bound concerns `max(0, actual_Z_f - H_free_f)` at measured-Z time. The caller
publishes commanded `u_f`; this is not automatically an absolute height bound
for that raw value. In a common frame,

    u_f - H0 = (Z_f - H_free_f) + (u_f - Z_f) - y_f.

The theorem bounds only the positive part of the first term. It neither supplies
a numerical bound for the play term `u_f - Z_f` without known `rho`, nor bounds
the recovery deformation `y_f` or remaining compression when the gap is zero.
Consequently it does not establish `abs(u_f - H0)`, a common global Z root, or
later thermal/print accuracy. An unknown constant reference offset can cancel
from a local distance while still corrupting an absolute datum. Non-contact
offset imitations outside the nuisance premise remain counterexamples to the
initial contact claim.

The bounded next research question is whether the existing observation and
movement contract supports the required conservative position and monotonicity
checks for each eligible fine-release acquisition. Only then can an offline
endpoint-distance result be interpreted under this theorem. No guard,
threshold selection, force fitting, additional descent or hardware action is
chosen here.
