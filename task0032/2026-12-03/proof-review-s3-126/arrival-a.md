# Task0032 role A — independent E arrivals and signed residual capacity

## Result and qualified reference

The useful new result is a **service-independent signed-excursion bound for
`Q = pendingSteps - leadSteps`**. It replaces the existing sufficient
capacity argument's whole-chain positive/negative totals with maximum
signed command excursions. This can prove that the Advance two-step
reservation never rejects, and supplies a smaller independent carry-in
bound to the joint analyzer. It proves neither successful timely delivery
nor an acceptable mechanical deviation.

Only source `7c4f5c6064f1130f30f4ba297d42db8ba93c0558`, tree
`63418c2d9c588787136836ba95deae896c4419d0`, is used: canonical #1836,
native #272 attempt 2, supplemental #792. Original canonical archive:
`/workspace/scratch/2e28a56222cc/ci-s3-125/firmware-evidence-7c4f5c60.zip`,
SHA256 `f82dff72792569bd6597122a38b859dd5170890c014ee080d173975340c129c0`.
The later root ACK/G1 work is not a proof reference here.

`arrival_review.py` checks the checkout SHA, archive summary, all four ELF
hashes against `task0032/linked-advance-debt.json`, and 22 relevant source
files against every board's archived build copy. The sole normalization is
removing the exact expected first Arduino `#line 1` directive. Source,
archived-member, model and report hashes are in `results.json`.

The reproducer also has a portable retained-material mode. Supply
`--package` for the S3.125 package and `--reference-canonical` for the
immutable canonical1825 ZIP, omitting `--source` so the pinned
`package/source` is used without Git. Its manifest SHA256 is
`de296b7bdfcaae6b73b3965d2968f8f2506a8977af1bef6bef04ff2593ecca64`;
the reference ZIP SHA256 is
`220a47715571555ef60a739347d3573fd8a1635eff36f68c0180f777b52172c0`.
That route verifies every required source/model byte against the
source/tree-bound manifest, the retained canonical1836 reports and ECMP
build copies, and all four mapped ELF identities. It does not pretend the
other expiring original build-source copies are retained. The original
`--canonical` route keeps its complete build-copy checks; optional
`--source` additionally verifies checkout HEAD/tree and Git blob bytes.
`retained-results.json` and `reproduction-equivalence.json` record the
portable result and equality of all mathematical outputs with the original
route. The input-location provenance remains explicitly different.

The actual source root is
`/workspace/scratch/2e28a56222cc/Repetier-Firmware`. The authoritative
automatic-ratio argument is `coordination/tasks/Task0032-ecmp-rounding.md`
with its mesh-owner companion; each board's retained
`ecmpRoundingProof.maximumAutomaticFadePublication` is 419430. Its valid
geometry/owner premises are retained. The generic ratio domain is still
0..8388608. No runtime clamp or production change is proposed.

## 1. New theorem: signed residual envelope independent of service

Use mathematical integers at **coherent E-owner publication states**.
Intermediate bytes of a masked multibyte store are not independent
physical-owner states. Let:

- `P` be the signed pending physical steps;
- `L` be the published nonnegative Advance lead, with `0 <= L <= Lmax`;
- `Q = P-L`, with explicitly supplied initial value `Q0`;
- `B` be the ordered signed nominal-plus-ECMP additions, before physical
  delivery and excluding lead publications;
- `D+` and `D-` bound the greatest positive and negative signed sums over
  every contiguous interval of that addition sequence, including empty.

Then throughout the declared sequence, for any permitted physical-service
schedule, including no service:

\[
\min(Q_0,-L_{max})-D_- \le Q \le \max(Q_0,0)+D_+.
\]

Consequently, a conservative pending range is
`[Qlower, Qupper + Lmax]` and a carry magnitude is
`max(-Qlower, Qupper+Lmax)`, intersected with an independently established
representation bound where appropriate.

### Proof

`ExtrusionOutput::setLeadSteps` adds exactly `newLead-oldLead` to pending,
so coherent lead publications do not change Q. `HAL.cpp`'s physical owner
only delivers the sign of nonzero P; a physical pulse changes Q by one
unit **toward -L**, never past it. Thus service cannot increase Q above 0
or decrease it below -Lmax. Alignment, chunk and disarm operations do not
change Q. Above `max(Q0,0)`, take the last crossing of that level: subsequent
service cannot increase the excursion, so it is bounded by the signed
base additions on a contiguous suffix. The negative argument is symmetric.
No invocation rate, elapsed time, E supply or desired backlog limit is
used in this argument.

This is also a non-circular no-retry induction. Analyze the mathematical
requested transaction sequence without overflow. If its bound satisfies
`Qupper <= 16382` and `Qlower >= -32765`, then every actual Advance admission
test has the reserved two-step capacity, and induction transfers the
mathematical sequence to the actual admitted sequence. These are sufficient
conditions; failing them does not prove a rejection or an overload.
They are not the no-Advance admission rule, which instead requires P=0.

### Dynamic ECMP: exact weighted-excursion construction

Set `U=8388608`, and independently justify `0 <= r_i <= R <= U` for each
nominal transaction. With normalized residue `0 <= rho < U`, the source's
complete nominal/extra transaction is equivalent to Euclidean division:

\[
e_i=\left\lfloor\frac{\rho_{i-1}+s_i r_i}{U}\right\rfloor,
\qquad
\rho_i=\rho_{i-1}+s_i r_i-Ue_i,
\]

where `s_i` is +1 or -1 and `e_i` is either 0 or `s_i`.
Therefore on **any complete-transaction interval**,
`U*sum(extra) = rho_start + sum(s_i*r_i) - rho_end`.
For a positive excursion, replace each positive transaction by weight
`U+R` and each negative transaction by `-U`. Let M+ be the maximum
contiguous sum of that weighted sequence, allowing empty. For a negative
excursion exchange the signs and obtain M-. Then:

\[
D_+=\lceil M_+/U\rceil,\qquad D_-=\lceil M_-/U\rceil.
\]

Every same-sign segment can be compressed to `E_count * weight`, since
the extremum occurs at a segment boundary. Memory is independent of the
number of primary slots. This includes arbitrary ratio publications within
the declared range and publications during E-free segments.

An extremal positive interval in the ordered atomic base/extra sequence
can extend to include the complete positive transactions at its ends;
negative endpoint transactions can be discarded. Hence the complete-
transaction bound also bounds the greatest atomic signed excursion.
This observation concerns the **whole declared sequence**, not timestamps
inside an arbitrary window. It does not remove the existing finite-window
split-store or intersecting-vector charges.

If the ratio is genuinely constant for the entire epoch, the stronger
formula is `D± = N± + ceil(N±*R/U)`, where N± is the maximum directional
excursion of the signed nominal transaction sequence. This formula must
not be used for merely bounded, changing ratios.

### Boundaries and carry-in

The theorem requires a complete declared base-addition sequence, its
direction order, a lead range, a normalized starting ECMP residue, and
the supplied Q0 **before the first complete transaction in that sequence**.
It permits arbitrary delays, cancellation by opposite
base additions, lead jumps, and E-free transitions. It does not assume
that the sequence is already resident in the 24-entry queue.

A newly analyzed window may instead begin between the nominal and extra
stores of an already started predecessor. Its nominal addition is already
in Q0 and must not be counted again. Carry the remaining extra separately:
delta in `{0,s}` for known predecessor direction s, or exact delta if the
pending branch is known. After that completion normalizes the residue,
the supplied complete-transaction sequence begins. **Complete this carried
extra first, before any physical service or lead publication:** the source
still has interrupts excluded across the nominal/extra pair, and neither
`addSteps` nor `startTimer` re-enables them. The safe bound is then
`Qlower=min(Q0,Q0+deltaLow,-Lmax)-Dminus` and
`Qupper=max(Q0,Q0+deltaHigh,0)+Dplus`. Unknown sign uses delta in[-1,1].
The helper exposes this as `initial_extra`; its default0 requires no
unfinished predecessor. There is only one possible unfinished pair in
the current single-slot, IRQ-excluded E transaction. The new negative
control Q0=0, no future complete transactions, unfinished extra+1 shows
why simply omitting that carry would give the wrong upper bound0.
An incoherent mid-byte or mid-lead-update snapshot first needs reconstruction
of its coherent owner state and uncommitted publication; it is not a legal
initial Q input. This clarification does not change the whole-chain Q0=0
examples, whose complete sequence already contains the predecessor.
The source mask premise is material: Q0=-9, Lmax=L=10, carried extra-1
gives lower-10; illegally inserting a forward physical pulse before
completing that extra would reach Q=-11. The actual source excludes this
interleaving. The finite split-carry controls also complete the carry first.

Remainder reset/restore starts a new ECMP epoch. `publishRatio` does not
reset residue; `Homing.cpp`'s reset and `StartLine.cpp`'s restoration do.
Split at these owners and carry Q explicitly, or separately charge the
residue jumps. A normalized restore is not a direct E addition, but can
change subsequent quantization. `clearSteps`/inhibition also changes the
external commanded-to-delivered ledger; record discarded pending work
instead of calling it delivered. Tool, drain, pause, direct and terminal
transitions need their actual source contracts. No general lifecycle
closure is inferred from this theorem.

## 2. Concrete improvement and independent controls

All examples below use `R=419430`, `Q0=0`, `Lmax=99`; they are input-derived
capacity bounds, not observed maxima or accepted filament deviations.

| Declared nominal E sequence | Old positive/negative total bound | New D+/D-, dynamic ratio | Q range | Conservative P range |
| --- | --- | --- | --- | --- |
| 3 x 192 forward | 1152 / 0 | 605 / 0 | -99..605 | -99..704 |
| +96, E-free, -31, -96 | 192 / 254 | 101 / 134 | -233..101 | -233..200 |
| 10000 repetitions of +1,-1 | 20000 / 20000 | 501 / 501 | -600..501 | -600..600 |
| Same repetitions, constant ratio | 20000 / 20000 | 2 / 2 | -101..2 | -101..101 |

The first two improve the existing signed-excursion model's independent
carry upper bounds 1411 and 458 to 704 and 233 respectively. All four pass
the sufficient Advance reservation test. The repeated-chain illustration
does not assert actual host publication/refill, a finite completion time,
or a simultaneous ready chain larger than the queue.

The private executable checks all 296626 sign/ratio/carry cases for residue
rings U=1..5, lengths 0..4, and every ratio bound and permitted ratio.
It compares an independent quotient/remainder oracle to the source branch
recurrence and verifies both excursion formulas where applicable. A further
12000 randomized full-Q23 traces check 3143809 arbitrary lead/service/base
transitions with nonzero Q carry. These are controls for the algebraic
argument, not the general proof. A further 269990 delayed-vector window
checks cover the signed finite-window interface; exact counts are in
`results.json`.

Preserved negative controls:

- Constant ratio **1 Q23 unit**, residue0, nominal `- + - + - +` yields an
  extra on every transaction. Absolute extra work is 6, while a blanket
  automatic `ceil(6*R/U)` claim is 1. Reversals invalidate an absolute +5%
  work bound, even with a tiny constant ratio.
- 100 repetitions of `+1,-1`, with ratio R for forward and0 for reverse,
  have signed extra4 and positive excursion5 from residue0. The constant-
  ratio excursion bound2 fails; the dynamic weighted bound6 covers it.
- Repeatedly restoring normalized residue U-1 before one forward step at
  ratio1 gives one extra per transaction. This generic interface control
  explains why reset/restore must split the epoch; it is not alleged to be
  an ordinary reachable print schedule.
- Beginning after a nominal store without carrying its unfinished extra
  can violate the stated initial bound even with no later complete
  transactions. `initial_extra` preserves that boundary obligation.
- A 20000-step forward sequence without ECMP fails the sufficient capacity
  test. The theorem does not manufacture useful supply or rate admission.
- Deliver lead20 forward, then publish lead19: P=-1, Q=-20, direction+1.
  With Advance and no drain, the reverse singleton may remain forever.
  The source guard is invariant under arbitrarily many service attempts.
  A finite eligible-service delay cannot become a general wall-clock age.

## 3. Arrival/mutation interface: reuse the selected models

No new timing model is introduced. Use these exact pinned tools:

- `e-demand-window.py::base_count`: phase-exact Bresenham count from the
  admitted integer primary/E geometry, or the phase-independent ceil bound.
- `ecmp_upper`: `ceil(n*R/U)` per same-sign run, arbitrary normalized carry,
  including dynamically changing ratios. Split at sign changes and
  residue-owner changes; never sum absolute work as blanket +5%.
- `fragment`: separate nominal, ECMP, ordinary lead variation, boundary
  lead jumps and atomic mutations. `fixed_target_run_bound` bounds positive
  and negative variation from the energy/root contract. Split runs at
  target/scale, braking, gain or owner changes.
- `advance_arrival.py::NominalChainEnvelope`, `PreparedQueueEnvelope`,
  fixed lead/profile functions and `weighted_slot_window`: keep their
  complete prepared-chain, lower-anchor and carry premises. The fixed
  profile path needs stable zero scale, immutable profiles, ready joins,
  no refill/suspension/extra lead owner, and normal initial/final lead0.
- Existing `direction_upper` and fixed signed-excursion alignment envelopes
  remain conservative. The fixed signed model permits favorable optional
  ECMP at every nominal slot, so it does not yet exploit the full R bound.
  No weakened direction charge is proposed here.

`results.json` retains the existing all-window bound for W=640,4096,16383,
16384,160000 and adds separate sign-specific nominal/ECMP counts, lead
increases/decreases, lead mutation counts and signed additions. These new
sign-specific rows count complete intersecting vectors, including both
boundary-vector carries; they are not first-store-only counts. General
ratio publication alone is not an E pending mutation. Source ECMP base
and extra stores remain separate additions for CPU/event accounting.

For the unchanged dense 3x192, V5000, acceleration228570, gain1310,
zero-scale prepared fixture, the selected model gives:

| W cycles | Nominal first-store upper | Absolute base+ECMP upper | Lead variation upper | Absolute all-additions upper | Atomic additions upper |
| --- | ---: | ---: | ---: | ---: | ---: |
| 640 | 1 | 4 | 23 | 27 | 7 |
| 4096 | 2 | 5 | 23 | 28 | 9 |
| 16383 / 16384 | 6 | 9 | 27 | 36 | 16 |
| 160000 | 50 | 55 | 64 | 119 | 95 |

These are deliberately conservative **conditional input envelopes**. The
nominal maximum5000 is an input to that prepared profile, not a result
inferred from actual serviced slots or permission to run at that rate.

### DigitFlow and publication owners

`Motion.cpp::prepareQueueMove` samples M221 flow times DigitFlow extrusion
factor into the accepted integer E geometry through
`ExtrusionPlanner::prepareSteps`, then commits its signed half-step carry
only with accepted geometry/profile (or valid zero-step command). Queue
execution must use that admitted geometry; do not apply the amount factor
a second time. M220 participates in host feed preparation and mechanical
axis limits before the prepared profile is published.

At execution, DigitFlow publishes the neutral sentinel0 or Q10 scale
1024..20480. `StepExecutor::armQueuedEnergy` samples it for X/Y primary
moves and changes the target to `floor(vMax*1024/scale)` (zero sentinel
means vMax). A changed target may reverse a ramp, so a whole move is not
automatically monotone. With independently bounded S scale publications,
the existing whole-chain lead variation bound
`2*(sum(segment maximum lead) + S*global maximum lead)` is available;
ordinary fixed-target runs provide a sharper bound when justified.

Source producer counts can be exposed without observed maxima: automatic
ratio recomputation consumes `compensationTick`, produced after alternating
62/63 **serviced** PWM vectors; ordinary pressure-feature work consumes
`featureTick`, produced after alternating196/195 serviced vectors.
With an independently supplied PWM-completion envelope NB(W), expose the
automatic-ratio publication count as `Cratio+1+ceil(NB(W)/62)` and ordinary
feature-driven scale count as `Cfeature+1+ceil(NB(W)/195)`. The1 covers an
initially pending flag; C separately bounds all foreground activations that
already consumed a flag before the window but have not yet published.
Set C=1 only after proving the relevant non-reentrancy/call-stack premise.
In particular, the compensation flag is consumed before `uid.slowAction`,
so do not silently assume one pending consumer across arbitrary foreground
waits/settings callbacks. Coalescing/lost flag updates cannot create more
source ticks. Scan observations, `resetFlow`, M3000, settings/lifecycle and
residue-owner changes are separate inputs. This is a candidate conditional
producer interface, not a closed wall-clock16/50ms publication proof:
delayed PWM flag service, callback carry and actual hardware chronology
belong to the joint proof.

E-free segments add no nominal/ECMP steps and preserve residue; normal
gain0 activation/retirement releases lead as already modeled. The real
planner sets gain0 for retracts and E-only moves as well. Existing synthetic
mixed fixtures with nonzero reverse gains are legitimate owner stress, but
do not demonstrate actual host-planner output. The private gain-compatible
comparison changes those synthetic reverse gains to0 only in analysis.

## 4. Domain and carry prerequisites

Do not treat persisted settings as all-runtime invariants. The exact
persisted tool-motion validator requires normal-positive steps/mm S and
acceleration a, `0<a<=10000`, binary32 `62<=a*S<1024000000`, `.25*S` in
`[.5,65535.5)`, and `1*S<2^31`. Thus its broad S range is `[2,262142)`
before the other coupled constraints. It also checks feed in
`(0,99.99999f]`, persisted jerk in `(0,feed]`, Advance0 or20..250, and
microstep exponent0..8. These are **persisted admission rows**, not newly
selected limitations or a universal live-settings proof.

Role C found the relevant distinction: runtime Advance command admission
permits every finite value0..250, including (0,20); actual settings
application may raise E jerk above the persisted feed. Its actual-source
four-board replay accepts persisted S2, acceleration10000, feed1, jerk1,
then derives jerk141. A subsequent UI edit can transiently publish feed141
before persistence rejects it; the actual failure path then revokes outputs
and blocks movement. This is a transient RAM-domain counterexample, not
evidence of continued admitted motion at141mm/s. The accepted cold runtime
jerk141 above feed1 already invalidates a universal jerk<=feed invariant.
See sibling `reviews/counter-c/runtime-domain-results.json`. No E supply
bound here assumes the persisted feed ceiling holds across every runtime
path; terminal exclusion and the actual valid calibration matter.

For ordinary successfully prepared queued profiles, the independent
source fences are V in1..31250 and gain0..16384. Actual published root
remains0..V, so queued Lmax can be bounded by `floor(V*gain/65536)`, at most
7812. The generic owner reserves the broader0..16383 range. The 31250
representation fence is not sustainable performance admission. Likewise
the1 nominal primary-step/s host floor is not a positive executed-speed
floor after reduction, ramps and braking.

The sole production physical-period publication is
`Extruder::applyCurrentSettings -> PhysicalEClock::prepareInterval ->
ExtrusionOutput::setStepInterval`. Use the **actual valid stable integer
period** and selected tool calibration; nonrepresentable periods fail
closed. Keep the existing conservative full-width interval domain when
runtime ingress and changes are not completely classified. Factory E
calibration is280 steps/mm (RF1000/RF2000/X44) or256 (RF2000v2), with periods
36/40 respectively; configured calibration may differ.

For a joint window, Q0 alone is insufficient service state. Also record
P/L, physical direction, cooldown and partial arm, drain/inhibit/policy,
ECMP residue/ratio epoch, active/reserved profiles and Bresenham phase,
queue/refill and target publications. Keep nested/masked/resumed CPU,
transport, DMS/ADC, thermal/watchdog and foreground carry with role B/C.

## 5. What remains open and smallest integration step

**Closed mathematical sub-obligation:** the weighted signed-excursion and
Q-capacity implication above, for declared source-compatible inputs.
Existing prepared-chain absolute/mutation windows remain conditional and
are reused, not replaced. Finite controls and retained exact-image source
bindings are diagnostics, not release qualification.

**Still required for bounded time/backlog:** an independent actual planner
and refill envelope with admitted signed geometry, profiles and publication
gaps; complete ratio/scale/control bounds; queue starvation/reservation and
owner transitions; joint supply over every relevant eligible busy suffix;
and initial/carry constraints. A sufficient backlog/age calculation must
use A arrivals and B supply with identical scope. Fixed-sign eligible
supply cannot service-charge a permanently held opposite singleton, and
Q/P balances are not an ordered outstanding-request age ledger.

**Still required for mechanical acceptance:** identify whether the target
is base extrusion or base plus accepted pressure lead. Base residual is
Q/S; error against the current lead target is P/S. Intended Advance lead,
electrical timing, quantization and accepted filament/path tolerance are
separate. One physical quantum is1/280mm or1/256mm at factory calibration;
neither it nor the proved capacity range is automatically an acceptable
printing deviation. No accepted maximum filament/path deviation, pressure
policy error or request-age criterion is supplied by the common source or
these finite reports. Do not select one from the green bounds.

The smallest useful root integration is to add the new compressed
excursion/Q function beside the existing `zero_correction_other_upper`
argument, retaining the old conservative fallback, with source contracts
and independent controls. Use the resulting no-retry/carry bound in the
same already selected prepared-chain analysis. Qualify that host-only
change on the exact next source before carrying it forward. Do not change
firmware grouping/rates or declare real refill complete. A subsequent real
G1 fixture should check actual prepared signed geometry/profile publication
and capture the planner/refill inputs that the independent model requires.

### Transfer checklist

Rebind exact source/tree, tested runs and archived reports; compare all
relevant source and ELF fingerprints. Re-review ECMP add/consume atomicity,
ratio/reset/restore callers and valid automatic-fade domain; base/lead/pulse
owner algebra, inhibit/discard semantics and representation admission;
profile gain/rate/root and scale-target bounds; quantized geometry/flow and
planner publication/queue barriers; lower anchor and periodic producer
chronology; selected model assumptions and linked report layouts. Changed
compiler/helper code needs fresh linked arithmetic review even if controls
pass. The theorem does not depend on instruction addresses, but its source
premises and any linked timing composition do. Preserve every negative
control and keep `releaseProof=false`.
