# Task0032 — independent arrival/service composition and adversarial review

## Common reference and retained evidence

The three independent reviews use qualified source
`7c4f5c6064f1130f30f4ba297d42db8ba93c0558`, tree
`63418c2d9c588787136836ba95deae896c4419d0`: canonical#1836, native/CMake/pair
#272 attempt2, supplemental#792. Their shared interface fixes nominal16MHz
integer cycles, half-open windows, carry-in, permitted loads, E eligibility
and the distinction between pending balance, absolute work and request age.

The [retained review bundle](https://github.com/Nibbels/Repetier-Firmware/blob/c8731fcdfbc832b49d4f26575ab7193a0cd80edc/task0032/2026-12-03/proof-review-s3-126/README.md)
contains that interface, full source-bound A/B/C reports, executable
controls, preserved counterexamples and the root transfer record. The
individual reports retain their original reference; they are not relabeled
as measurements of the newer G1 candidate.

The subsequent source `54202ab990b8ed54ae1b440774de795df60168f3` is separately
qualified by exact#1837/#273/#793, all attempt1. Its [complete archive](https://github.com/Nibbels/Repetier-Firmware/blob/51b1f6083e3861b4e36f6597b1268b11a3eb5295/task0032/2026-12-03/linked-commands-s3-126/README.md)
proves identity of all40 final image/recovery files and every older complete
Advance board object. Firmware, interpreter and all A/B-bound derivation sources
are unchanged. These identities permit the stated algebra/conditional
service transfer; they do not turn finite traces into universal bounds.

## A: closed service-independent residual/capacity implication

Let P be signed physical pending steps, L the published nonnegative Advance
lead, and Q=P−L. Supply the actual initial Q0 and an independent range
0≤L≤Lmax. Let D+/D− bound the greatest positive/negative contiguous sums
of the declared ordered nominal-plus-ECMP addition sequence. At coherent
E-owner states:

```
min(Q0, -Lmax) - Dminus <= Q <= max(Q0, 0) + Dplus
```

Lead publication leaves Q unchanged. Each physical delivery moves Q toward
−L and cannot drive it outside the baseline interval. The last crossing
of that interval reduces a larger excursion to a contiguous signed input
sum. This argument uses no assumed service rate. It applies even with
arbitrarily delayed physical service; it establishes capacity, not time.

For dynamic ratio0≤r≤R≤U, U=8388608, maximum-subarray sums of weights
`U+R` for positive nominal steps and `−U` for negative steps, divided upward
by U, bound D+. Exchange signs for D−. The normalized Q23 residue supplies
the exact carry argument. Same-sign segments can be compressed by their
integer E counts. Constant ratio permits a stronger separate formula;
merely bounded ratios do not. Reset/restore starts a new residue epoch.

For a complete declared transaction sequence, the bound also covers the
intermediate nominal/extra stores. Starting a new analysis after the nominal
store requires the still-pending extra δ∈{0,sign} as explicit carry. That
extra completes first under the same E-closed mask before service can resume.
Q0 and normalized residue alone do not describe that cut. The A/B crosscheck
preserves a counterexample to admitting service before this completion.

If the independently computed bounds satisfy Qupper≤16382 and
Qlower≥−32765, induction proves the actual Advance two-step reservation
cannot reject the declared sequence. NoAdvance's P=0 admission remains a
different rule. A failed sufficient inequality proves no overload.

| Inputs, Q0=0 and Lmax=99 | R bound | Q range | Conservative P range |
| --- | ---: | --- | --- |
| 3×192 forward E | 419430 | −99…605 | −99…704 |
| +96, E-free, −31, −96 | 419430 | −233…101 | −233…200 |
| 10000 alternating +1/−1 pairs, dynamic ratio | 419430 | −600…501 | −600…600 |
| Same pairs, constant ratio | 419430 | −101…2 | −101…101 |

These are source-compatible conditional capacity bounds. They are not
accepted mechanical errors, timed arrival rates, or a claim that20000
segments coexist in the24-slot queue. The original source-bound algebra
and portable retained-source run agree. Controls cover296626 small complete
ratio/sign/residue cases,12000 full-Q23 service/lead traces,269990 signed
window checks and4000 explicit mid-pair cuts. The general conclusion comes
from the proof, with these cases as controls.

Automatic fade R≤419430 keeps its complete geometry/owner and AVR rounding
premises. Reversals can produce an extra on each nominal step even at a
constant ratio of one Q23 unit. Thus no unconditional absolute-work +5%
multiplier follows. DigitFlow's amount factor belongs to accepted integer
E geometry once; runtime target-scale changes retain separate lead and
publication charges. Real retract/E-only/E-free planner entries have gain0;
synthetic reverse-gain stress entries do not establish host planner output.

## B: closed conditional response/service refinement

The qualified A73 Timer3 snapshot already provides a wrap-correlated
continuous foreground-mask bound for a valid object in nonterminal operation
with running Timer3. B composes that bound with the existing E response
and service functions. It preserves current-Timer1, mandatory resume,
carry-in, own-CPU, alignment, cooldown and window-edge terms.

| Board | Previous pending→selection | Refined | Gain | Conservative pulses/10ms example, before→after |
| --- | ---: | ---: | ---: | --- |
| RF1000 | 5243 | 5097 | 146 | 16→17 |
| RF2000 | 5804 | 5581 | 223 | 15→16 |
| RF2000v2 | 5804 | 5581 | 223 | 15→15 |
| RF2000-X44 | 5380 | 5208 | 172 | 16→17 |

Response values are CPU cycles from an already visible and continuously
enabled E flag to selection. The pulse examples explicitly use stable
factory intervals36/40 and the existing conservative extra64-cycle reserve,
two alignment charges and two edge blocks. The general formula accepts the
actual valid stable integer interval. It does not derive a runtime limit
from persisted settings or remove unknown foreground demand.

The separately archived result reproduces56 complete existing CI objects,
checks24 neighboring integer thresholds and rejects three invalid proof
inputs. Original P0/global fields are unchanged. Service remains conditional
on a continuously armed, eligible fixed-sign epoch and unchanged ownership,
calibration and lifecycle. An Advance reverse singleton can deliberately
remain ineligible without drain; it receives no invented finite wall age.

Independent arrival and alignment envelopes may later be composed with this
service curve. Neither side derives its premise from the desired backlog
or from observed throughput. There is still no general lower envelope for
parser, planner, DMS or thermal completions. A maximum CLI interval does not
bound an entire main-loop round. Hardware FIFO service and127-byte software
ring consumption are separate obligations; full-rate bursts, saturation,
ACK/recovery,2000-ms policies and terminal handling require their own bounds.

The [host-E sensitivity review](Task0032-refill-arrival.md#explicit-service-dependency)
identifies an additional explicit transfer condition for the calibrated
arrival/count bounds: a prior OCR match must not become effective after
W1C unless its short-gap class is independently covered. New-target phase
arithmetic and short linked read/write/clear paths alone do not prove this.
The two finite event-order hypotheses do not close the condition. Keep
calibrated rise/gap, partial-chunk and intersected service-count fields
conditional, including the pending-episode correspondence. The service
lower curves use upper waits and retain their own stated prerequisites;
no new unconditional validity or failure is inferred from this finding.

## C: counterexamples retained as completion constraints

| Finding | What it establishes | Required next closure |
| --- | --- | --- |
| Valid persisted S2/a10000/feed1/jerk1; actual derivation raises jerk141; UI feed edit publishes141 then fails checked persistence | Persisted, derived, proposed and motion-admitted states are different domains. The actual failure path performs zero EEPROM writes, sets blockAll, revokes outputs and locks motion. No unprotected continued-motion claim follows. | [S3.129 repair](Task0032-tool-motion.md) separates configured/derived jerk and validates/commits all five proposed fields before selected live publication.174 actual-source cases and exact-image Direct/cache, P0/IRQ and full #1846/#282/#802 workflows pass on46db48fa. The separate microstep/full-live capture finding has a separate [S3.130 repair and image gate](Task0032-microstep-persistence.md). |
| Timer phase0→1 raises RF2000 stack283→314B and response490→491; X44 stack313→314B and response597→600 | Previous finite maxima do not establish global stack/response bounds. | Structural context bounds or justified exhaustive phase classes, not a larger sampled maximum. |
| RF2000 TX phase43/RX start484 gives frame completion1131 during actual UCSR0A read1130–1131 | Strict model rejects an unqualified event ordering; this is no demonstrated RX loss. | Specific C3 closed by the [retained exact RX noninterference proof](https://github.com/Nibbels/Repetier-Firmware/blob/3f8ed5f2b254af0b768c2310cd1516a88f08fa7a/task0032/2026-12-04/rx-tx-status-s3-127/README.md): all TX-only bits disappear before dependent control/publication. No generic MMIO-order waiver; production model remains strict. |
| E flag3328, Timer1 RETI3356, actual resumed FG-CLI, selection3366 | Current Timer1 suffix and resumed FG mask can occur consecutively:28+10 cycles. | Retain additive terms unless a stronger source/control-flow exclusion is proved. |

All source/runtime probes preserve their explicit hardware/drain stubs and
finite scope. The C1 host result is not an AVR numerical timing bound. The
C2–C4 exact linked witnesses remain attached to their7c model/seed pins;
their exact timestamps require requalification if those pins change. The
underlying need for domain, phase and ordering proofs remains.

## Remaining Task0032 completion conditions

The new results close the stated conditional algebra/composition steps.
General closure still needs independently justified actual planner/refill
arrivals, calibrated speed/IRQ/group tables by board/axis/tool and ingress
stage, bounded ratio/scale/lifecycle changes, and compatible joint service
and foreground completion envelopes. Full ramps/profile costs, pacing,
safety services, faults/recovery and strict Timer0 wrap-to-ack<16384 remain
binding. Prove worst stack/recovery/reserves and P0 on the final images.

Mechanical acceptance must name the permitted filament/path deviation and
pressure-lead policy. Q/steps-per-mm and P/steps-per-mm describe different
tracking errors. Representation capacity, correct pulse spacing or a green
finite replay supplies no acceptable tolerance by itself. Bounded eligible
delay likewise does not bound arbitrary surviving-request wall age.

The [real G1 refill increment](Task0032-planner-refill.md) provides the next
finite shared chronology, with explicit newly published geometry/profile
and physical-step witnesses. It does not silently supply the missing general
inputs. Keep final rates/groups unselected, downstream tasks WAITING and
**`releaseProof=false`; FLASH FORBIDDEN**.
