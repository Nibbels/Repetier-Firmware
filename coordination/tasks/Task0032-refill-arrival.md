# Task0032 — nominal E arrivals with delayed queue refill

## Result and scope

The existing `NominalChainEnvelope` remains a valid nominal/base arrival
upper bound when publication of a **complete declared ordered manifest** is
delayed arbitrarily, provided each segment retains its geometry and maximum
rate, all its logical slots execute, and the qualified compare/anchor
contract holds. No lower bound on parser or planner speed is needed for
this upper bound. This extends the manifest's publication contract; it does
not replace the arrival calculator or transfer the prepared-chain lead,
profile, service or work-class bounds.

Source review is pinned to `46db48fa8dfacd26385158a315ecdb6a93f34361`.
`tests/task0032-refill-arrival.py` checks the reviewed source fingerprints,
160 complete manifests, 20,480 arbitrary half-open windows and 20,480
terminal-prefix windows. Three explicit counterexamples preserve the
exclusion of a changed rate ceiling, a removed E-free segment and a shortened
segment followed by its former successor. These are mathematical/source
controls, not AVR timing measurements. **`releaseProof=false`.**

The [immutable prepared package](https://github.com/Nibbels/Repetier-Firmware/blob/1e5176c17bcdb1cb88a10a33b0ee1ce023ea4883/task0032/2026-12-04/refill-host-e-prepared-46db48fa/README.md)
preserves the original11-file candidate, all16 new and8 old complete cases,
both strict rejected phases, independent numerical/peripheral controls and
the portable reproducer/verifier. It depends explicitly on the retained
S3.129 images/source; it is not relabeled as later-image qualification.
The integration adds the service-dependency clarification below without
changing the arrival calculation or existing report fields.

## Inputs and proof

Supply the complete finite sequence `(N, E, sign, V)` before execution:
positive primary count `N`, `0 <= E <= N`, fixed sign per segment and an
independently admitted maximum `1 <= V <= 31250`. The representation ceiling
is not a selected sustainable rate. A manifest can describe more than the
24 entries simultaneously resident in the queue, but no undeclared work,
reused generation or reordered entry may enter the epoch.

For each segment let `P = ceil(16000000 / V)`. The ordinary queued energy
profile retains both endpoint roots in `[0,V]`; its exact next interval is
`ceil(32000000 / (r_before+r_after))`, at least `P`. The rest-triangle and
DigitFlow reduction paths cannot shorten this bound. A legitimate old-tail
lookahead rewrite may change endpoints/ramp shape while preserving the
geometry and ceiling, so this result requires no guessed exact ramp shape.

`StepErrors::start` gives queued E zero initial phase. After `N` completed
logical slots its nominal E indices are
`floor((j-1)*N/E)+1`, for `j=1..E`. Thus internal nominal-E gaps contain at
least `floor(N/E)` logical slots. The last E index is
`floor((E-1)*N/E)+1`; trailing non-E slots, intervening complete E-free
segments and the first slot of the next E-producing segment all contribute
to the next join gap. The compressed lower chronology already calculates
these terms.

Base/extra stores occur before the completed slot's anchor. An ordinary
continuation and a continuous successor use the next interval plus that
anchor. Stationary retirement, absent successor, blocked preparation,
warmup and late publication add delay. Under the existing no-early-compare
and no-temporary-TOP-wrap premises, every actual pairwise nominal-store
distance therefore dominates the corresponding compressed distance.
`minimum_span`/`count_upper` then bound every integer half-open window,
including an arbitrary window origin and independently delayed publication.

`base_upper` retains its existing signed-ratio/residue and split-store
premises. Lead publication, lifecycle/control mutations, pending carry-in
and physical service are separate inputs. No unconditional absolute-work
"+5%" bound follows from the automatic ECMP ratio cap.

## Source and lifecycle obligations

| Source path | Required invariant |
| --- | --- |
| `Motion.cpp::prepareQueueMove` | The single foreground producer constructs an unpublished slot, quantizes E once, validates the profile and commits coherent logical state before publication. `setSegmentGeometry` makes `E <= N`. |
| `MotionPlanner.cpp` | `prepareCheckedMove` sets the admitted ceiling and acceleration. Ordinary-host admission excludes abort-at-endstop entries. `updateLookahead` preserves integer geometry, ceiling, acceleration and gain while excluding the active/reserved front. |
| `StepExecutor.h` | E phase starts at zero and advances exactly once per completed logical slot. Admission retries preserve phase and geometry. |
| `StepExecutor.cpp` | Initial/new-generation activation starts the phase. Arming/rearming does not consume a rejected slot. The next store follows the existing full-period anchor contract. `finishQueuedSegment` cannot take the continuous successor path from an incomplete segment. |
| `MoveQueue.h` | The producer publishes and Timer1 activates/retires in ring order. `releaseFront` before execution is a delayed activation, not completion. `clear` is a whole-queue discard. |
| `Printer.cpp` | Controlled stop drains and discards the suffix once stationary. Terminal cleanup inhibits motion and discards the queue. These end the manifest epoch; a subsequent print is a new epoch. |
| `ZMotion.cpp` and `Motion.h` | Ordinary queued limit suppression must not be relabeled as an abort-at-endstop continuation. The latter is excluded from this contract. |

A terminal stop may truncate the **entire remaining manifest**. Every
observed arrival before that epoch ends is a prefix of the declared
chronology, so the existing upper bound remains conservative. This does
not permit dropping an individual segment or its trailing non-E slots and
then immediately executing later manifest entries: that removes lower-time
separation. The numerical counterexamples explicitly reject this shortcut.

The real positive host-E replay requires complete slot counts and nominal
E counts, one publication/activation/retirement of the appended generation,
unchanged immutable fields through execution, and no observed abort/skip.
Pressure inhibition, reset/restore, direct E, pause/direct ownership,
unmanifested task entries and post-abort restart require their separate
actual sequence, control counts and carry-in. The present result does not
assign them zero cost or carry a pre-discard time separation into a new
epoch.

## Finite host-E binding

The prepared prefix remains three declared 144-slot, 144-E segments with
maximum 5000 and gain1310. A real numbered checked G1 appends eight X slots
and four positive nominal E steps, in ASCII and Binary V2. The E coordinate
and binary32 remainder are computed from the independently declared input
and calibration before the measured shared chronology. The new ingress
manifest conservatively uses the representation ceiling31250 for its last
segment; it does not fit an arrival rate to an observed execution trace.

The new fixture explicitly declares an already calibrated heater-off warm
state: matching sensor/power tune metadata and valid PID gains for every
controller, with zero target and duty. It then executes and records both
real `gcodeExtrusionCalibrated` guards with successful returns before actual
queue preparation. Calibration, EEPROM load, startup and positive heater
power are not executed or claimed. Old X-only and G21 cases retain their
zero tune stamps and original defaults.

The actual parser decodes both X and E. Actual queue publication must match
`delta=[8,0,0,4]`, gain655, the independent logical E/remainder and the stated
rate ceiling. Activation and each executed slot preserve geometry,
acceleration, ceiling and gain; normal final retirement clears the movement
bits. The existing scalar oracle checks prefix and appended arm periods and
the complete lead sequence. Physical E uses the existing signed ledger:
four extra nominal E steps need not mean four extra physical pulses, since
Advance build/release contributes forward/reverse work.

On all four retained `46db48fa` images, the final observer sources complete
all16 new cases (two formats times two explicit old-equality hypotheses).
Every case completes440 primary slots and650 physical E rises, with signed
physical balance436, zero pending/lead, both actual calibration guards
successful and the independently declared nominal arrival bounds respected.
The complete eight old `jointPlannerCases` reproduce their canonical
objects exactly, without removing or normalizing fields. The dataset audit
also verifies that every report names the final observer source hashes.

| Board | New cases | Exact old objects | Observed peak stack | Maximum elapsed cycles | Maximum pending magnitude |
| --- | ---: | ---: | ---: | ---: | ---: |
| RF1000 | 4 | 2 | 474B | 2970895 | 23 |
| RF2000 | 4 | 2 | 476B | 2976130 | 25 |
| RF2000v2 | 4 | 2 | 476B | 2980497 | 37 |
| RF2000-X44 | 4 | 2 | 476B | 2972926 | 22 |

These are finite targeted diagnostics on the named predecessor images,
not qualification of a later firmware image, global stack bounds or
accepted mechanical lag tolerances. The independent peripheral regression
retains16414 timer cases,128 ADC phases,4096 counter/latch cases and the
original ownership/clear/lock guards, and adds32768 explicit old-equality
outcomes. The strict default retains its original report shape.

The final integration observer sources were then rerun on all four exact
`651183640c70504711ed20f7461d340f3c19f332` images from green Canonical#1849.
All16 new cases also pass there with the same listed counts and finite
maxima. All four ELF digests match that artifact, and all114 observer-module
digests match the prepared integration tree. The local dataset audit is
SHA256 `97f8d4d2993fcbf5a3075792f0dff2761cab97b372804617343a13dc88751ada`.
Full exact-SHA CI and comparison of every pre-existing board field remain
the integration gate; the targeted replay does not replace them.

## Strict hardware-order exclusions retained

The same inspected RF2000v2 image rejects the new E case at two fixed
input phases under the unchanged strict Timer0 model:

| Format | Command start | Rejected cycle | OCR0A old → new | Counter plateau |
| --- | ---: | ---: | --- | --- |
| Binary V2 | 1936000 | 2794476 | 143 → 145 | 143 |
| ASCII | 1936032 | 2879414 | 190 → 192 | 190 |

Both are the explicit `OCR equality-plateau retarget outside model`
assertion. The retained runner's `zero` and `half` controls pin the exact
source SHA, board, input phase and exception tuple. They establish an
unqualified event-order coincidence, not demonstrated firmware loss or a
completed case. The half-prescaler-tick offset was a diagnostic, not the
selected canonical input schedule. No phase-robustness or silicon-order
claim follows.

The new canonical cases retain the original command start1936000 and execute
both explicit sensitivity hypotheses `cancel-old-match` and
`retain-old-match`. They opt in only for Timer0A retargeting the old OCR from
an interior equality plateau to a distinct value at least two ticks ahead.
The latter hypothesis retains one possible old match at the next timer
edge; that is a hardware flag event, not an injected ISR. Pending masks,
W1C and actual vector acknowledgement still execute normally. New-value
and timer-edge ambiguities, other channels and same-bit event/clear ties
still reject. The default model and all previous cases stay strict.

The targeted RF2000v2 diagnostic completes all four original-phase cases
(two formats times two hypotheses), with440 slots,650 physical E rises,
signed physical balance436 and zero pending/lead. ASCII encounters no
retarget and differs only in the three hypothesis labels. Binary V2
encounters the retained cycle2794476 witness and has302 differing raw paths,
including IRQ, foreground and edge timing and the final CPU/SRAM hash.
The other seven board/format pairs also encounter no retarget and differ
only in their three hypothesis labels. All existing per-case electrical,
signed-ledger, parser/FIFO2 and arrival assertions pass; the differing
chronology is retained rather than normalized away. This is sensitivity coverage, not a noninterference or
silicon-event-order proof.

## Explicit service dependency

The paired cases do not establish the fresh-compare premise used by
`calibrated_elapsed_bound` and the calibrated part of
`window_service_budget`. The phase calculation and linked five-to-seven
cycle read/write/clear paths bound the **new** OCR target; by themselves
they do not exclude an old match becoming visible after W1C. `takeOffset`
already deducts the armed chunk from `remaining`, so an early old match
needs a state-specific exclusion or a complete short-exception budget.
An offset of two can also mean one remaining cooldown tick, not only idle.

This qualification applies to calibrated physical-rise and ordinary-gap
minima, partial-chunk counts, and every count bound intersected with them.
Pending-episode counts additionally require the stated flag-to-selection
correspondence, including a match cleared before selection. Source review
and a passing finite chronology do not close these prerequisites. The
service lower curves use upper wait times and remain separately
conditional; this finding alone does not disprove them.

The nonnested vector's mandatory own work offers an independent basis for
the universal65-cycle entry gap: all four predecessor images contain16
mandatory PUSH and16 POP instructions, already64 cycles before other
instructions and RETI. Transfer requires checking the exact new images.
The same four-image check also passes on the exact651/#1849 images, with
three negative parser-state controls rejecting a missing POP, an inserted
SEI and an entry that skips an epilog POP. This establishes no calibrated
cooldown or direction-wait minimum.
The general proof must cover `startTimer` and vector21 rearm, including
prior flag/cooldown and disarm/rearm states. Either exclude old matches
after W1C in the calibrated classes, or account for all their effects,
including mixed choices across multiple events. The two fixed sensitivity
variants alone do neither.

A narrower source/image argument closes the **induction step only** for
an already freshly initialized compare in a continuously armed, eligible
epoch on651/#1849. Assume no pending or latent earlier-generation match,
unchanged valid calibration/lifecycle/ownership and all existing conditional
pending-admission premises. At the first visible flag, the old counter is
OCR+1; it cannot equal that OCR again for255 ticks, or16320 CPU cycles.
The exact pending-to-selection bound plus the entire nonnested vector's
own invocation allowance is5508/6087/6087/5642 cycles for the four boards,
strictly below16320. Thus no old equality can recur before that invocation
replaces OCR and clears its flag. Each of the three vector rearm paths
finishes the read/write/clear within7 cycles; its new offset2..255 cannot
reach equality before65 cycles after sampling. Reusing the same numeric
OCR value still denotes the intended future equality.

Consequently a fresh basis is preserved within that restricted epoch.
The bound uses exact static linked upper costs, not observed replay maxima.
It supplies neither the initial fresh basis nor `startTimer`, reset,
reactivation, arbitrary old-match histories or global pending-episode
closure. These remain the concrete transfer obligations.

After any firmware change, qualify the new exact images and preserve all
older board objects. The new canonical field is `jointPlannerExtrusionCases`.
Its four positive sensitivity cases per board must actually complete;
the retained strict rejected-phase controls are separate evidence and
cannot substitute for them.

## Still open

No sustained/full/wrapped queue admission, full old-tail rewrite sequence,
active ECMP/DigitFlow drift, arbitrary hardware phase, saturation/recovery,
positive heater load, global stack bound or general foreground completion
lower bound is established. The delayed-refill upper bound helps close one
independent arrival premise; its timer ownership premises and compatible
service/lag bounds still need exact-image joint closure. The prepared
`PreparedQueueEnvelope.fixed_profile`, fixed lead sequences and rare-work
counts do not automatically transfer. Final rate/group selection and all
general Task0032 C–H obligations remain open.
