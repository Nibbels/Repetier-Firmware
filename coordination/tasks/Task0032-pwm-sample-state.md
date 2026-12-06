# Task0032 — maintained conditional PWM sample-state diagnostic

## Decision and scope

The reviewed sample-coherence research is now an optional maintained diagnostic
in `tools/task0034/pwm_sample_state.py`, called directly with the existing PWM
control-flow graph by `irq-mask-cfg.py`. The canonical independent IRQ inventory
enables it with `--pwm-sample-state`. No profiling hook, second disassembler or
firmware implementation is added. The production firmware is unchanged.

The new `sampleStateDiagnostic` subtree belongs to vector 22. Existing IRQ IDs,
unrestricted body/blackout/stack fields, event-cost envelopes, P0 analysis and
current demand-ledger consumers retain their existing meanings and values.
The new option is incompatible with the older options that replace vector 22
with the Timer3/private-memory refinement. Its canonical invocation retains the
original fields and appends the conditional result.

This remains a conditional graph bound with `releaseProof=false`, not joint UART,
Timer0-wrap, foreground or physical qualification. Future consumers must require
the independently established prerequisites and account for every other source
of demand and blocking. They must not substitute this body cost into unrestricted
fields or subtract it from an existing event surcharge.

## Why the refinement is justified

Within one `heaterClockSnapshot`, repeated `synchronizeHeaterSamples` calls
operate on the same private sample bytes. The old graph could combine a path
that sets Previous bits with a later path requiring them clear, despite no
intervening writer. The product graph tracks only Valid, Reserved,
SamplePrevious and ReservationPrevious (mask 0x69) across those calls. Every
initial byte is admitted and the facts are forgotten when the snapshot returns.

The complete linked graph is required to be acyclic and masked. Source and
linked guards check the unique snapshot scope, nested callees, direct sample
stores, register writers and caller-local indirect stores. Valid object/stack
access remains an explicit premise; this does not prove arbitrary pointer safety.
Unknown supported register computations forget facts; a subsequent unsupported
sample store fails the diagnostic. No asynchronous ADC publication or nested ISR
is allowed inside the tracked scope. ADC paths after the snapshot remain
unconstrained by this refinement.

The graph retains an initially set TOV3 plus one later wrap. Before constructing
this refined graph, the CLI checks a separate unwrapped, non-nesting constant
graph: no private-memory refinement, no unresolved masked cycles, and a positive
body bound strictly below 65536 CPU cycles. This is sufficient to exclude two
fresh wraps even at Timer3 /1. The source-owned normal-mode timer and its actual
/256 configuration remain checked by the existing inventory. A refined bound
cannot certify its own one-wrap premise.

The helper alone returns a premise-dependent calculation. Only the canonical
CLI attaches the independently verified `timer3WrapPrerequisite`; consumers
must require that record. `timer3_prerequisite()` rejects already refined,
nesting, unresolved, absent or out-of-range input bounds.

Costs are propagated twice over the same graph: existing per-instruction upper
costs and actual successor-dependent branch/skip costs. Conditional branches
cost 1 or 2 cycles; skip costs depend on the skipped instruction width. A merged
taken/fallthrough edge retains the larger cost. The existing general `cost()`
function is unchanged. The reported body includes RETI, excludes vector entry
and excludes the resumed instruction after RETI.

## Reference and verification

Qualified integration baseline is `75b8538e3a94385f75a7a55375e0eec4e54f1fd5`:
[Canonical #1825](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47098355998),
[Native #261](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47098356182),
[Supplemental #781](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47098356029),
all successful. The complete prior research, primary-source review, independent
graph proof and immutable images are retained in
[archive ff08330b](https://github.com/Nibbels/Repetier-Firmware/tree/ff08330b064b40742c76e99fb52977b72a6799d5/task0032/2026-12-03).

The new implementation was run locally against the exact #1825 canonical ZIP
(`5190490c51d225e755c59d1ff1fa6d5c6e1d9f99e7a6c6e7566d141e92ff7ec4`).
Every pre-existing IRQ field is exactly equal to the hosted #1825 result after
removing only the new subtree. All original/product graph maxima, state counts,
edge counts, exclusions, branch-cost inventory and linked-fragment results equal
the independently reviewed research on the byte-identical #1821 images.

| Board | Unwrapped body used to establish prerequisite | Existing combined graph | Sample-coherent with edge costs | Linked fragment cases |
| --- | ---: | ---: | ---: | ---: |
| RF1000 | 1518 | 1221 | 1098 | 2048 |
| RF2000 | 1799 | 1391 | 1221 | 4096 |
| RF2000v2 | 1799 | 1391 | 1221 | 4096 |
| RF2000-X44 | 1608 | 1300 | 1155 | 3072 |

The maintained concrete-set oracle checks all 81 partial assignments of four
bits under all 256 AND/OR immediates and bit constraints (42120 checks), 23 branch/
skip cases including merged targets, and 12 invalid prerequisite mutations.
The diagnostic also executes each actual linked single-byte transform for all
256 entry bytes under known and unknown initial facts. These fragment replays
check semantic preservation; their observed maxima do not replace the complete
graph bound.

Local diagnostics used the available NetworkX 3.7. Canonical CI remains pinned
to NetworkX 3.4.2 and is the authoritative qualification environment. The maintained revision `ab8eeb9e8eed3b7279deab52a5ff08c0d545579a` now passed
exact push Canonical #1827, Native/CMake/Pair #263 and Supplemental #783. The
[continuation record](Task0032-uart-fifo2.md) pins the inspected artifact digests.

## Required continuation

Keep the corrected receiver interpretation from the
[final #1825 handover](https://github.com/Nibbels/Repetier-Firmware/blob/ff08330b064b40742c76e99fb52977b72a6799d5/task0032/2026-12-03/checkpoint-1825.md):
the old RF2000 loss depends on the declared DOR-start timing; 0/+32/+36 are
hypotheses, not proved silicon bounds. All 16 candidate sensitivity cases pass,
and the paired 457-cycle response improvement remains. Do not call it a
hardware-verified overrun fix.

Next establish a FIFO arrival/slot-release criterion including initial occupancy
and timing uncertainty, and extend the same-image joint model with actual PWM,
OVF, ADC, rearm and foreground chronology. Preserve all Task0032 C-H and Task0039
obligations, unrestricted P0 fields, recovery reserves and the flashing prohibition.
