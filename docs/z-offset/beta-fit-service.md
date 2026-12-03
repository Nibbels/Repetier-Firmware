# Beta fit: cooperative foreground service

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

The selected implementation still needs exact final four-image timing, stack
and service-chain qualification. A separate minimal AVR link of the same new
header already reduced the largest observed uninterrupted slice to 122,373
cycles (7.6483125 ms), while retaining roughly 158.5 ms total own work at 24
points. Its 124-byte observed fit stack is not substituted for the final full
firmware stack. Final evidence is added only after the actual candidate link
and caller checks complete.
