# Actual USART receive execution beside Timer1 and E

The former `observedRxNoSelectionGaps` diagnostic observes opportunities
inside one Timer1 invocation. It does not execute RX, track FIFO occupancy,
include adjacent top-level IRQs or pay the eventual UDR read prefix. It
cannot establish loss-free reception. The separate `nestedRxCases` now
execute the actual linked USART0 RX vector on the same instruction CPU,
SRAM and absolute clock as Timer1 and Timer0 COMPA. Existing movement,
pulse, position, signed E, timer, register and stack assertions remain.

## Explicit hardware and workload premises

[ATmega2560 datasheet DS40002211A](https://ww1.microchip.com/downloads/en/devicedoc/atmega640-1280-1281-2560-2561-datasheet-ds40002211a.pdf),
22.7.3/4, specifies a two-entry receive FIFO plus a completed shift
register. A further detected start loses the held shift character if
the FIFO is still full. DOR travels with the next successfully transferred
character; older FIFO entries keep their status. RXC remains set until
the FIFO is drained, including across vector selection. The fixture uses
the enabled cold 250000/8N1 receiver, an initially empty software ring
and no foreground consumption. Every received byte has an independent
ID, so repeated data values cannot hide loss, duplication or reordering.
Incoming frames are clean; this iteration generates DOR but does not
inject parity/framing errors or break conditions, nor model RX disable.

`UsartRx` accepts distinct detected-start and completed-frame timestamps.
The finite joint cases offer 96 characters, detected starts 640 CPU
cycles apart and completion at start+616. The latter is a declared
receiver-event schedule, not validated analog sampling or oscillator
tolerance. The pinned CPU's LDS read hook occurs after its first cycle;
the adapter supplies the stable FIFO head there and releases capacity
at LDS completion, one cycle later. Both orders of simultaneous peripheral
events and read completion are tested. This does not claim undocumented
internal bus/shift-transfer timing is silicon-exact.

Selection uses the modeled vector order Timer1, E, RX. Only Timer1
permits nesting, with its own compare masked. SEI and nested RETI keep
their required resumed instruction; outside an ISR the fixture explicitly
executes an ideal one-cycle NOP. Nested RX cost is removed from Timer1's
exclusive instruction/cost trace, just like nested E. Its exact UCSR-before-
UDR access and own/read-prefix costs are checked against the independently
walked same-ELF transport paths. RX must preserve motion state and timers.
RX writes are restricted to ring payload/head, sticky loss flags and
legitimate CPU-register restores; ring tail and other globals/GPIO are
not RX-owned.

## Positive and negative controls

The host FIFO test covers buffered third characters, loss at a further
start, per-character error state, sticky RXC, repeated loss, and 20 read/event
boundary cases. Real linked RX controls distinguish these outcomes:

| Supplied initial state | Hardware result | Actual firmware result |
| --- | --- | --- |
| First read completes just before the fourth start | Four characters retained | Four ring bytes, no loss flag |
| First selection is after that start | Third character lost; fourth carries DOR | First two ring bytes retained, hardware loss flag 8 |
| Software ring already holds 127 bytes | Timely UDR read, no hardware loss | Software-full flag 1, no new ring byte |

The deliberately late initial selections in these controls are supplied
blocking states; they are not response claims for a production workload.

## Baseline counterexample

On unchanged Canonical #1817 (`f132031fb7721a3e4e367095e3a0248ebffcb981`),
six finite joint cases per board combine 576 primary slots, nonzero
Advance, diagnostic ECMP 419430/2^23, CMP -32, three Timer0 phases and
both read/peripheral boundary orders. All movement assertions pass:
576 slots, 812 physical E rises, 32 CMP rises and zero final E debt.
RF1000, RF2000v2 and X44 retain all 96 bytes in these cases. RF2000
loses byte ID 74 at phases 0 and 32 under both boundary orders: 95 UDR
reads, 74 software-ring bytes and loss flag 8. The subsequent software
quarantine is the actual linked firmware's response, not an adapter rule.

For RF2000 phase 0, Timer1 executes the closed CMP continuation at
95805..96879. The higher-priority pending E interrupt runs at
96880..97120; RX starts at 97121. Bytes 72/73 complete at 95847/96487,
byte 74 completes at 97127, and byte 75 starts at 97151. The first
UDR read completes at 97154: the held third byte was lost three cycles
earlier. Phase 32 misses that start by 34 cycles. Neither result depends
on the chosen equal-cycle ordering. This is a counterexample within the
declared event model, not a physical hardware experiment.

The new CMP admission candidate passes the same six joint cases and
all three negative/positive controls on all four newly linked images:
24 loss-free movement cases and 12 expected controls in #1822.
Every movement case retains all 96 byte IDs/payloads, 576 primary slots,
812 physical E rises, 32 CMP rises and zero final E debt. Hosted results
equal the independent #1821/9f70 replay as complete JSON objects.
[Exact evidence and nonuniform E-age/throughput tradeoffs](Task0032-evidence-1821-1822.md).
The existing canonical workflow runs them in `linked-advance-debt.json`.
No assertion is waived to accept the old-image counterexample.

PWM, Timer0 OVF, TX, real foreground parser/planner/thermal progress,
receiver sampling/tolerance, arbitrary arrivals and global interrupt/stack
closure remain open. Successful finite bursts do not select a production
rate, grouping, mechanical E tolerance or UART admission envelope.
`releaseProof=false`; FLASH FORBIDDEN.
