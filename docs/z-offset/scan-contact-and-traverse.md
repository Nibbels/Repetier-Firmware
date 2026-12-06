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

## Whole-grid geometry and the traverse contract

The regular mesh is acquired in alternating Y directions with a one-stride X
move at the column change. Default stride is 20 mm. After measurePoint,
finishMeshPoint waits for retreat and its settled pressure window, then
writes the raw cell. ScanProbe::retreat records the current executed Z and
moves **relative to that position** by fastRetreatSteps. RF1000 and RF2000v2
headers specify 0.2 mm, RF2000 0.1 mm. A replacement returning an estimated h
after further unloading must account for the difference between h and the
actual Z. Lifting a fixed distance from the estimate and commanding that
same distance from the current position are different operations.

| Transfer | Existing branch path | Planning obligation |
| --- | --- | --- |
| First point | Home, wait, start lift, X move then Y move | Establish the initial coordinate frame and admit both legs. |
| Within a column or into the next | Successful point retreat, then advanceGrid or advanceColumn | Price the entire new segment including the column turn at the actual stride. |
| Unstable initial window on first pass | Before approach, mark missing, liftForRevisit, forget previous point | No measured anchor at this point. Keep the missing sentinel out of all estimates. |
| Revisit | Seek missing cell, lift to at least absolute start clearance, potentially diagonal XY | Use the full path length and both axes in the current frame. No stale adjacent-point shortcut. |
| Full retry or abort | Dedicated lift, homing/return or fault-specific retreat | Re-establish clearance and coordinate validity on each lateral leg. Cancellation, truncated lift or lost home invalidates a prior decision. |
| Final home / thermal calibration | Home after mesh, later XY to thermal site before the two additional Z lifts | The later lifts cannot establish clearance for that earlier XY leg. Audit homing and tool references separately. |

Define H(x,y,t) as surface height in the scan Z frame; higher is closer to
the travelling nozzle. In the following equations use mm for all lengths.
Along path P a constant travel coordinate Z must satisfy

    Z ≥ sup H(P(s),t(s)) + g + e_z

where g > 0 is the desired actual air gap and e_z covers bounded Z tracking,
backlash/recovery and vibration. Include XY tracking uncertainty, nozzle
footprint and other fitted nozzle tips/offsets in the swept region. Account
for temperature and time-dependent geometry since each anchor was taken.
A stable DMS after retreat describes the departure site only. Detecting
contact during horizontal motion is too late to guarantee no scraping.

Given a *qualified* maximum spatial grade S (mm/mm), one measured departure
upper bound U0, path length d and maximum positive surface growth B over
the observation horizon, a conservative upper surface is U0 + S*d + B.
Use positive Z quantization rounded upward, compare to the executed Z and
request only the positive deficit. Admit XY after the complete guarded
lift and a valid settled state. Never clamp an unreachable required height
downwards and then authorize travel. Existing retreat remains necessary for
the pressure check; evaluate the cost of combining the two lifts only after
qualification. A default lift is a legacy operating assumption until its
physical coverage is established. Unknown grade or unknown obstacles give
no mathematical warrant to shorten it. If an unconditional no-scrape
contract is required and no qualified route or clearance is available,
withhold XY. The sensor cannot see ahead.

For two *already measured* endpoints on a straight segment, let U0,U1
be their upper bounds in the same frame and thermal state. Each anchor
gives a cone, so at distance s use min(U0+S*s,U1+S*(d−s)).
The tight worst-case peak is the maximum of this minimum on [0,d],
at s = clamp((U1−U0+S*d)/(2*S),0,d) for S>0. S=0 is constant height.
A normal first-pass next point has no U1. Example with equal anchors,
d=20 mm and hypothetical grade 0.01: possible rise is 0.20 mm from
the departure anchor alone and 0.10 mm with both endpoints. These are
rises **before** gap, footprint, thermal and tracking allowances. An
unseen narrow ridge can match both measured endpoint heights and exceed
either legacy lift if the grade assumption fails. A measured neighbour
difference gives a lower bound on possible maximum grade, never an upper one.

Once all cells are available the existing print sampler interpolates in X
and then Y. Inside a cell ideal bilinear weights are nonnegative and sum
to one, so node-height errors bounded by ε contribute at most ε locally
before integer interpolation rounding. This says nothing about an unmeasured
interior ridge. For twice differentiable H, one-dimensional interpolation
remainders applied successively give interior error ≤
(Mxx*dx² + Myy*dy²)/8 plus node/rounding errors, if |Hxx|≤Mxx and |Hyy|≤Myy.
Without qualified curvature or grade and an applicable domain, neither a
completed map nor a partial mesh certifies the next traverse.

## Replay result and implementation decision

At the a520ac6 firmware baseline the committed drift and plateau wrappers
both ran to completion locally. The adaptive plateau reproduced the
805.875-step error at +2 and +5 digits/s and ±10 digits of noise.
[The offline interval experiment](../../tools/scan-contact-interval.py)
instruments only the research plateau's release function. It records
executed z, signed digits, the accepted conversion start and current
dispatch time as a conservative end. It makes no movement decision.
The original candidate must first have accepted; the replay then computes
a new integer estimate or abstains. The −640-step fixture root and fractional
phase are used solely for scoring. Each amplitude has 1,920 attempts:
three stiffnesses, two ADC intervals, two initial clearances, four substep
phases, eight seeds, five drift rates (−5,−2,0,+2,+5 digits/s).
Inference always assumes ±10 digits, 5 digits/s, Q=2 and stiffness
25.6–102.4 digits/step at 1280 steps/mm, even on quiet traces.

| Noise (digits) | Plateau accepted | Plateau error >1 step | Interval accepted | Interval error >1 step | Worst accepted interval error (steps) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 1728 | 0 | 648 | 0 | 0.625 |
| ±5 | 1476 | 0 | 635 | 0 | 0.625 |
| ±10 | 828 | 98 | 441 | 0 | 0.875 |

At ±10 noise and +2 drift, 128/384 were accepted versus 244/384 by the
plateau; 35 of those 244 had errors above one step. At zero noise and zero
drift the interval accepted just 160/384. Across all plateau-accepted
traces the interval before the width/free-position test contained the true
root (including unbounded intervals). This is a falsifiable check on signs,
timestamps and rounding in this plant. It does not cover changing h, loose
mechanics or nonlinear time effects outside the assumptions. The interval
estimate can also correct a height, so the two error columns are not a count
of vetoed attempts. Do not select this conservative veto as production HBS.

## Next worker: reversible execution order

1. **Acquire information where it is missing.** Build a host-only release
   policy using the same actual-source fixture, with the interval method as
   an independent observer. Start by classifying all attempts by first
   failure: no compressive witness, no upper bound, too-wide interval,
   no free sample, or earlier preparation/approach failure. Compare the
   reference and plateau at identical slope, phase, drift, noise and seed.
   Baseline recovery may improve more than tuning interpolation.
2. **Control the sampling locations.** During unloading, a long stride is
   informative deep in contact, but crossing the entire transition in one
   stride loses localization. With a trusted lower surface bound L, a
   completed move ending below L stays loaded in the model. Compare a
   stride capped at floor(L − z) there, followed by short settled
   increments near the bracket, against the historical fine reapproach.
   If a broad stride already crossed the root, extra free samples alone
   cannot reconstruct the skipped geometry. Use only a bounded existing
   retry/reapproach or mark the result unresolved. Price every extra
   conversion, including failed attempts. Do not assume narrower N merely
   because three nearby readings agree. Use withdrawal data for D-out;
   loading plasticity/hysteresis can make D-in a different slope.
3. **Attack the assumptions.** Generate no-contact traces, slow and sudden
   additive offsets, adhesion, creep, reversal slack, stiffness outside
   bounds, ADC jitter, conversion loss, correlated and adversarial bounded
   noise, and temperature-dependent root shifts. Record false acceptance,
   false rejection, signed error and largest accepted error by cause.
   A shifted physical root plus an equal load offset can be indistinguishable
   on an entirely loaded linear branch. Use independent evidence or return
   an unresolved measurement. Keep fixed nominal cases passing and reject
   unidentifiable cases before optimizing speed.
4. **Replay a complete mesh before changing clearance.** At every actual
   XY enqueue, independently evaluate minimum true gap over the swept path
   including inter-node ridges, diagonals and column transitions. Include
   tilted planes of both signs, saddles, an unseen bump, skipped first-pass
   cells, revisit, failed/partial lift, homing, cancellation and terminal
   stop. Assert no invalid publication, no motion after failed admission,
   no interpolation over missing cells, bounded retries, no stale frame.
   Count completed 10×10 scans, retries/revisits, rejected and incorrectly
   published nodes, interpolation errors at interior holdouts, minimum
   clearance, total time incl. XY and failed attempts, ADC conversions
   and Z travel. Compare identical full-grid workloads. Multiplying an
   accepted-point mean by 100 omits most of the cost in a poor candidate.
5. **Decide on firmware from those results.** ScanProbe owns executed Z and
   the local bracket; HeatBedScan owns the next segment, revisit and cell
   publication; BedMesh keeps final interpolation. PressureMeasurement
   should own a reusable *signal-only* operation if the replay demonstrates
   one. Prototype all-pairs floating-point arithmetic only as a host oracle.
   For an AVR candidate compare minimal streaming witnesses to the oracle
   (conservative outward rounding, wide intermediates, timer rollover);
   avoid another raw history, per-ADC work or a permanent second estimator.
   Verify HBS, ZOS and hot-nozzle callers separately, plus four linked
   images/stack/IRQ and canonical, native and supplemental CI. Physical
   bounds for stiffness, noise, drift and traverse geometry remain open.
   The next deliverable is the host comparison in steps 1–3. Production
   replacement and shortening the traverse are separate decisions.

[Next research round: matched release policies, falsification and 10×10 swept gaps](scan-release-and-grid-results.md).
