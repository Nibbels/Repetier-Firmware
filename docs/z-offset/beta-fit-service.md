# Beta fit: cooperative foreground service

The cooperative architecture below remains selected. The later
[exact integer arithmetic change](beta-integer-math.md) reduces its repeated
work without changing results or phase boundaries. Its freshly reviewed
RF2000v2 diagnostic observes 100224 cycles per largest tested slice and
124 numerical stack bytes. Earlier image-specific costs/bounds below remain
historical; they are not transferred to the new ELF or a whole foreground.

## Why the synchronous fit was replaced

The complete unchanged source at `e5a27ade14a45f4289fc020970804571b5ea122e`
was linked locally for RF2000v2 with the pinned AVR GCC7.3.0 compiler and the
existing native 16-partition LTO layout probe. Its Flash size guard failed;
the ELF was retained for diagnosis. This is neither a qualified recovery image
nor a hosted CI result.

The linked `ProbeTrace::fit` at byte address `0x34ccc` was then executed by the
existing pinned AVR instruction interpreter. The entry and its sole caller at
`0x36258` establish the actual clone ABI: constant scan trace, epoch in r24:r25,
output pointer in r22:r23. DWARF confirms the 111-byte trace, the 22-byte output
and their actual containing-object offsets. The ELF SHA256 is
`bf26b11d72600637ffcc0d1f1de541b7328eb63c8c21e20220980b58ac3a2e39`.

All 73 cases passed their expected status, independent arithmetic oracle,
output canaries, unchanged-global checks and nonzero callee-saved-register
canaries. They include every length from 5 through 24, three machine-coordinate
origins, full signed-16 coordinate span, flat/affine/tensile curves, strict
support, ambiguous minima, short capture, stale epoch and recorded input faults.
The [complete raw diagnostic](evidence/beta-fit-e5-local.json.gz) retains per-case
instructions, call counts, outputs, own cycles, stack and the reviewed ABI.

| Observed quantity | Synchronous full RF2000v2 diagnostic |
| --- | ---: |
| Maximum own fit cycles | 2,532,050 |
| Own time at nominal 16 MHz | 158.253125 ms |
| Maximum fit-chain stack, including 3-byte entry return | 154 bytes |
| Maximum observed interrupt mask, compiler stack-pointer update | 2 cycles |

These are finite execution observations, not a whole-program WCET or stack
proof. Interrupts were enabled, but the interpreter does not inject peripheral
interrupts. Their additional demand and the surrounding caller are excluded.

A roughly 158 ms fit cannot be admitted as an isolated foreground interval
against the existing 200 ms heater/progress permissions: entry need not follow
a fresh completed thermal pass, and interrupts plus subsequent service consume
further time. The nominal thermal tick is about 100 ms. Being below 200 ms in
isolation is therefore insufficient. No lease, watchdog feed or safety guard
was extended to accommodate the arithmetic.

## Selected correction

`ProbeTrace::beginFit` seals the completed capture. `advanceFit` performs one
setup, one interior candidate, one boundary candidate or final admission per
call. The ordinary firmware dispatcher runs between calls. At capacity 24,
there are 43 advance calls: setup, 20 interiors, 21 boundaries and publication.
The original arithmetic and candidate order are retained; all interiors still
precede all boundaries because tolerance-based ambiguity comparison is
order-sensitive.

The explicit work state is 43 AVR bytes. Capture mutation after sealing is
rejected, and a reset or new epoch discards unfinished work. Pending and failed
steps leave the supplied result unchanged. No reentrant periodic callback or
ISR arithmetic was introduced. The probe caller owns cancellation, sensor/raw
protection, clearance and final publication.

## Full cooperative-image diagnostic

The complete local RF2000v2 cooperative candidate at
`d3af35b5a0c2ac555b307623922154e764ad18b2` was linked with the same pinned native
probe. All 172 captured production file hashes were checked against this Git
commit. Its Flash guard still fails; this remains a diagnostic.
Its ELF SHA256 is
`099d5947553e5d7fdae5801e7069e07cbfb7fded9334158421804a29effcdb1e`.
The [full cooperative record](evidence/beta-fit-cooperative-local.json.gz) binds
all production source hashes and records the reviewed begin/advance clone ABIs
and exact DWARF state layout. The [ABI manifest](evidence/beta-fit-cooperative-abi.json)
can be supplied to `tools/scan-beta-linked-fit.py` for that exact image. Later
source edits or relinks require a fresh inventory, ABI review and replay.

All 73 predecessor fixtures pass with the same final fit/status. Every advance
returns through the actual AVR ABI with fresh arbitrary register values before
the next invocation. Only the explicit 43-byte work state and fit status may
change; captured points, chronology, other globals and output canaries remain
protected. Pending/rejected calls do not write an output. At 24 points, all
43 required advances complete.

| Observed quantity | Synchronous | Cooperative |
| --- | ---: | ---: |
| Maximum uninterrupted own cycles | 2,532,050 | 122,374 |
| Own milliseconds at nominal 16 MHz | 158.253125 | 7.648375 |
| Maximum total own cycles per full search | 2,532,050 | 2,536,025 |
| Numerical call-chain stack, including entry return | 154 bytes | 126 bytes |
| Compiler stack-pointer mask | 2 cycles | 2 cycles |
| ScanPressure object from actual DWARF | 286 bytes | 330 bytes |

The 44-byte persistent increase consists of 43 bytes of solver work and one
caller fit-active flag. The smaller numerical stack is not a claim that the
complete firmware stack shrinks by the same amount; outer caller frames and
admitted interrupt nesting must be assessed on the final images.

## Conditional linked bounds and stack review

The [bound and stack evidence](evidence/beta-fit-cooperative-analysis.json.gz)
retains a conservative own-cycle calculation, an independent review of its six
source-loop counters, and the complete frame/foreground diagnostic. The pinned
`tools/scan-beta-fit-bound.py` reproduces the calculation from the exact retained
RF2000v2 ELF, HEX, symbols, disassembly and production-source manifest. It rejects
different input bytes, unknown instruction costs and unreviewed loop topology.

Under the recorded finite-operand soft-float contracts and valid sealed-capture
state, the calculated bound is **584,273 own cycles (36.5170625 ms at 16 MHz)**
for one `advanceFit` call; `beginFit` takes at most 33 own cycles. Each cyclic
component uses one reviewed feedback edge. Its maximum taken count partitions
execution into bounded acyclic paths. Direct callee costs and the condensation
graph then give a conservative path bound. Only the six actually used source
loop cuts are recorded; backward compiler transfers that are not loops do not
receive invented iteration counts. This remains conditional on the explicit
library contracts and excludes interrupts, peripheral delays, surrounding
callers and interleaved foreground work.

The independent frame review reports no frame reconstruction errors. The pure
`advanceFit` call graph requires at most 129 bytes including the entry return,
compared with 126 bytes reached by the finite replay fixtures. The normal
main/periodic/scan caller chain gives 261 bytes. The wider guarded foreground
diagnostic reaches 1,519 bytes without any reviewed lifetime/phase exclusions;
this is not an admitted whole-program stack budget or an interrupt margin.
The full final-image stack qualifier remains required.

These finite observations establish the intended separation of CPU work into
small returnable pieces. They do not alone prove elapsed service response under
interrupt load. Final canonical/native/CMake/pair qualification, all four
exact-image fit measurements and the surrounding service/stack evidence remain
required. No local failed-budget image is relabeled as a successful beta build.

## Latest scan-message source replay

Source `024b48551965609ac01bc946588afcd9bad16589` replaces the numeric thermal
soak countdown with a static LCD status and removes the redundant Z-offset
"started" message. Its complete local RF2000v2 link still fails the Flash
guard. All 177 files in the captured source manifest match that Git commit;
the ELF SHA256 is
`38352e9bdc7f05dac0f8d81a9217f67d5bbc4abd82ba4018741e82490c84a768`.

A fresh entry/callsite/DWARF review and [73-case linked replay](evidence/beta-fit-messages-local.json.gz)
pass with the [new exact-image ABI manifest](evidence/beta-fit-messages-abi.json).
All cases preserve d3's status, numerical output, instruction count, own cycles,
observed stack and interrupt-mask interval. The largest observed slice remains
122,374 cycles (7.648375 ms), total search 2,536,025 cycles, and numerical stack
126 bytes. The earlier conditional cycle bound and foreground stack analysis
remain evidence for the d3 image only; they are not transferred to this relink.
