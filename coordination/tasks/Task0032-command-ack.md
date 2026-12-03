# Task0032 — actual checked G21 and ACK publication on the shared chronology

## Scope and predecessor

S3.126 extends the [USART TX consumer](Task0032-usart-tx.md) of source
`7c4f5c6064f1130f30f4ba297d42db8ba93c0558`. It changes only host qualification
and documentation. Production firmware, the selected instruction interpreter
and the eight existing seeded-TX cases remain unchanged. Predecessor and
this increment each require their own exact-push canonical/native/CMake/pair
and supplemental qualification; local diagnosis is separate evidence.

The new cases execute the actual receive pump, supported frame validation,
command queue, ACK producer, G21 dispatcher and UDRE consumer. The prepared
motion queue is still declared initial state. G21 is the existing no-op for
the only supported unit, millimeters; it records inactivity progress but
does not admit a new planned move or change a positioning/extrusion mode.

**Qualified S3.126 checkpoint:** exact source
`54202ab990b8ed54ae1b440774de795df60168f3` passed canonical#1837,
native/CMake/pair#273 and supplemental#793, all attempt1. The
[complete retained package](https://github.com/Nibbels/Repetier-Firmware/blob/51b1f6083e3861b4e36f6597b1268b11a3eb5295/task0032/2026-12-03/linked-commands-s3-126/README.md)
contains954 hashed members,736 exact Git-tree-bound source files and eight
complete retained-source reproductions. All40 image/recovery references
were separately read and found byte-identical; every older full Advance board
object remains unchanged. The independent raw-data audit passes8/8 cases
and rejects ten deliberate mutations. These finite G21 cases remain separate
from the later [real G1 planner/refill increment](Task0032-planner-refill.md).

## Two explicit finite input schedules per board

Every case uses the same three prepared 144-slot dense X/E segments, Advance
gain 1310, nominal maximum 5000, no ECMP or active Z compensation, actual
main/IRQ execution, warm timers/ADC and the nominal later DMS transaction.

| Input format | Exactly numbered commands | Command bytes | Expected ACK bytes |
| --- | --- | ---: | ---: |
| ASCII with XOR checksum and newline | N1 through N12, each G21 | 123 | 75 |
| Binary V2 with Fletcher checksum | N1 through N12, each G21 | 120 | 75 |

Binary V2 carries header 0x1085 (binary, V2, N and G), params2=0, little-endian
16-bit N and G, then the two Fletcher bytes. No unsupported field bits,
binary text, large line number or protocol-switch recovery is inferred from
this narrowly supported command shape.

The first RX burst is 80 comment bytes, starting at cycle 65536 (4.096 ms).
The command burst starts at cycle 1936000 (121 ms), in the already declared
DMS polling window. Both use 640-clock frame starts and the existing clean
RX event hypothesis with completion at start+616. Thus the complete traces
consume 203 ASCII-case bytes or 200 Binary-case bytes. Full-rate finite
bursts do not establish sustained representative 20000 RX bytes/s.

The initial TX ring and hardware are empty, UDRIE is disabled, and the
software cursor/publication counter starts at the declared modular origin
zero. The initial TXC latch is explicitly false. TXC records a completion
event; an empty pipeline does not require that sticky latch to be true.
This is a declared conditional warm state, with no executed boot or
inferred diagnostic-output history. TXCIE remains off, and TXC does not
steer the UDRE selection or the RX error mask. No callback publishes a byte
or clears a hardware flag. Every new transmitted byte must come from the
actual foreground ACK producer.

The late command schedule supersedes the isolated early 4–20-ms development
traces for this increment's canonical cases. The early traces are retained
as development evidence; they are not extra qualification cases or a second
production path. Moving the burst into an already modeled service window
adds the relevant DMS interaction without doubling the case count.

## Passive witnesses and exact layout gates

`tools/task0032/command_foreground.py` observes actual entries, returns and
completed stores. It never calls firmware, writes firmware state, advances
time, inserts ACKs or substitutes parser/dispatcher code. The canonical
Advance driver checks the complete relevant DWARF sizes/member offsets
before using GCode, CommandQueue, ReceiveFrame, ReceiveSession, PendingAck,
ResendPolicy or MachineInactivity storage.

At each real `processFrame` entry, the observer retains the raw frame before
the parser may change it. ASCII newline has become the actual terminating
NUL; Binary V2 retains the full frame including checksum. Actual RX UDR
reads, RX-ring reads and tail stores remain tied byte-for-byte to the offered
wire schedule. The processFrame return must have caused exactly one decoded
queue admission and the corresponding pending ACK. ASCII additionally
records the real parseAscii call and successful return. Binary parsing is
inlined in this image; no separate call boundary is invented.

For every line the executed stores and actual call boundaries establish:

1. The command count publishes the fully decoded G21 slot and committed N.
2. PendingAck stages that same N after admission.
3. The actual tryWriteSpan stores the exact complete ACK payload and then
   publishes TX head once, after the cumulative counter update.
4. Only successful span publication clears PendingAck.
5. Actual executeGCode starts after publication and pending-ACK clearance.
6. G21 records its four inactivity timestamp bytes and returns to its actual
   caller, with the positioning/extrusion modes and feedrate unchanged.
7. The command queue retires that same decoded line after dispatch returns.

The observer checks the real stack pointer and logical return frames for
each instrumented return. An early settings/emergency guard return cannot
stand in for G21 execution because the four inactivity stores are required.
The existing MMIO/STEP/Timer1 ownership checks, IRQ ordering, SREG deferral,
strict USART ties, thermal checks and DMS witnesses remain active.

## Software publication, UDR and physical frame completion

The expected stream is the twelve actual `ok <N>` replies with CRLF, 75 bytes
in total. It must pass through the hardware model in exactly that order.
Starting at cursor zero, the ACK for N11 wraps TX head from 61 to 4, and the
final empty cursor is 11. The recorded publication counter is 75.

Each UDR acceptance and later tail store still comes from actual vector 26
and matches the independent same-image transport cycle/prefix classes.
Initial UDRIE is off, so the observed enable/empty-disable transitions must
alternate and their count must match the actual empty handler invocations.
No ACK span may be silently regenerated after dispatch or dropped at exit.
The final state requires every command retired, no pending ACK, empty RX/TX
rings, both TX hardware slots empty, no transport fault and the checked
stream still established in the corresponding format.

ACK publication precedes command dispatch. Its wire completion can occur
before or after the command returns, depending on actual interference.
The report records both independently. Neither ACK publication, software
retirement nor wire completion proves host receipt or motion completion.

## Joint observations and limits

The direct intersection test uses each actual 640-clock TX frame separately,
not just the larger interval spanning all ACKs. At least one physical X
STEP, physical E STEP and RX read completion must lie strictly inside active
TX frames. Every case also preserves 432 primary slots, 640 E rises, exact
signed balance, the FIFO2 certificate, the regular zero-demand thermal pass
and actual DMS result/pressure-consumer execution.

TX frames and UDRE invocations are separately intersected with each actual
TWI transaction from startWrite through stopComplete. These lifetimes include
firmware-held waits. The report also lists intersections with individual
received DMS-byte intervals; an empty list is explicitly possible. A running
TWI transaction is not automatically simultaneous UART/TWI bit transfer.
In the eight current late traces those byte-intersection lists are empty;
the observed overlap is ACK/UDRE work while a TWI transaction is in progress.

All spans in these cases fit immediately; queue occupancy and empty-handler
counts are observations, not TX saturation/backpressure bounds. The regular
thermal calculation occurs elsewhere in the same finite trace, not at every
ACK phase. The test does not select worst combined phases or prove powered
heater safety, general ADC/sensor timing, arbitrary interrupt order, USB
bridge timing or cold-start reachability.

## Next obligations

The next [real G1 increment](Task0032-planner-refill.md) adds one actual
X-only planner publication per case and observes all eight physical steps.
Continue sustained planner admission/refill and representative host workloads,
including the supported Binary V2 motion fields. Then close independent
arrival/service/backlog and no-retirement/ACK deadline arguments, including
2000-ms policies, saturation, resend/quarantine, malformed input and terminal
response under load. Preserve the existing source/linked rejection tests;
this finite healthy G21 subset does not replace them.

The [automatic-fade numeric proof](Task0032-ecmp-rounding.md) is a separate
closed arithmetic premise. E arrival/service/mechanical lag, active
compensation, final rate/group policy and the other Task0032 C–H gates remain
open. **`releaseProof=false`; FLASH FORBIDDEN.**
