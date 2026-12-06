# Task0032 — finite real main-loop continuation

## Decision and qualified reference

Add `jointForegroundCases` to the existing linked Advance report, using the
same four canonical images and the same instruction interpreter, interrupt
dispatcher and persistent peripheral owner. This is diagnostic code only.
The earlier NOP-foreground cases retain their exact contract and outputs.
No additional firmware executor or externally scheduled list of foreground
function calls is introduced.

Qualified reference: `3ad16afcfa982a5e7374b6d578edbfdf97bfbf0d`, exact push
[firmware #1831](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47128780477),
[native/CMake/pair #267](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47128779635)
and [supplemental #787](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47128780088).
Its [retained package](https://github.com/Nibbels/Repetier-Firmware/tree/dddccbb7f84765ae046a759d3cfa3a07e4a4d8eb/task0032/2026-12-03/joint-peripherals-1831)
pins the original reports, images, source and replay instructions. This new
revision requires its own exact push qualification before further functional
changes. Local results below do not replace that gate.

## Actual continuation and completion

`foreground_fixture.py` derives the actual loop entry and CRT return from
each linked image. `commandLoop` is inlined into `main`. The same CPU keeps
its real main PC, one CRT caller frame, registers, SRAM and three-byte return
addresses while interrupts preempt and return. Every interrupt must restore
the actual interrupted PC, SP, complete caller-return list, registers,
SREG flags and far registers. A matching numeric PC at a deeper frame cannot
end an ISR. Source transformations of the pinned interpreter add resumable
execution and an explicit WDR observer; instruction semantics remain shared.

The dispatcher suspends before the pending instruction. After RETI, the actual
next instruction executes, including a CALL or CLI and its actual deferral
consequences. It does not insert a NOP in these new cases. Hardware entry,
all lower handlers, nested returns and resumed main intervals remain on the
same absolute clock. An independent I-clear observer includes the five
hardware-entry cycles; the interpreter's older per-run `maxirq` counter is
not used as a continuous blackout bound.

Actual calls and returns record completed serial parsing, periodic work,
strain-gauge service, UI/diagnostic work and thermal processing. A posted
temperature bit is insufficient. Every case must complete exactly one actual
`Extruder::manageTemperatures()` invocation, one nested
`tryThermalWatchdogFeed(heatDemand=0, regularPass=1)`, one real OCR5A commit
and one observed WDR in that order. The WDR opcode executes normally; its
observer requires the active thermal/feed call and an unexpired Timer5
permission. Hardware watchdog oscillator/reset behavior remains outside this
fixture. The stop boundary is the actual main-loop head after all required
work, with no pending admitted IRQ, a drained RX ring and intact caller frame.

## Conditional warm state

The fixture executes the linked global constructor, including its flash
constructor entry, and actual controller initialization before preparing the
motion queue. All additionally interpreted object fields have an exact
DWARF size/offset contract on every image. Remaining startup premises are
explicit inputs, not an executed EEPROM load or boot proof:

- Compiled settings are assumed admitted, runtime services ready, motion
  unlocked and the print job in its ordinary Printing state. The idle grace
  period begins at zero. The queue is prepared directly. PID tune stamps
  remain zero; no calibrated host-ingress/print-admission claim follows.
- Targets are zero. Warm ADC inputs remain the declared constant ten-bit
  value 512, producing controller raw value 2048 and board-specific temperatures
  between 100 and 120 degrees C. This is not a thermal plant model. The real
  thermal pass must publish available temperatures, update every controller,
  establish valid PID history and leave the integral, fault flags, targets,
  heater grant progress and complete four-byte reset cookie zero.
- The strain gauge is active in Waiting/CheckConversion with no sample
  history, after an explicitly assumed completed single-shot trigger transfer
  at time zero. Its first status transaction is due at 120 ms. TWI owner,
  completed transfer, register and open-drain pin state agree with that
  prehistory. The actual service and feature paths run on every applicable
  loop; the gauge is not switched Off and no valid pressure sample is invented.
  Every real TWI register access still rejects. Stop before both wall time
  and firmware time reach 120 ms. DMS conversion, pressure response and later
  bus work remain open.
- UI keys are released, normal characters selected, and the last refresh
  starts at zero. The real small UI path runs; no due display refresh occurs
  inside this fixture. General menu/display workloads are not covered.

The completed thermal pass requests cooler PWM 255. Only the fitted X44 PC5
cooler pin is additionally permitted to rise in this foreground fixture;
its actual final GPIO remains low because the next applicable PWM frame has
not occurred. All heater outputs and the PA5 part fan stay low. A requested
duty is not proof of a serviced physical edge. Foreground may not change
STEP/DIR, Timer1, Timer0 configuration, ADC configuration, pin directions,
WDI or unrelated GPIO.

## Finite workload and event-order hypotheses

Each board uses the two unchanged timer/ADC initial states from the
[joint peripheral contract](Task0032-joint-peripherals.md): phases 0/0 with
TCNT3=0, and 63/37 with TCNT3=`0xfc00`. Each state runs both declared ADC
start orders and both declared TCNT read orders: **eight cases per board,
32 total**. Other unsupported coincidences continue to reject.

Every case contains two prepared 96-slot motion segments with actual Advance
gain 1310, nominal primary limit 5000 and the board's existing E interval
36/40. ECMP ratio and CMP target are zero in these new foreground cases;
the previous nonzero-ECMP/CMP cases remain separate reference coverage.
The offered RX payload is twelve repetitions of a semicolon, six `x`
characters and newline: 96 bytes of complete comments. Starts begin at CPU
cycle 49152, repeat every 640 cycles and complete at start+616 under the
existing receiver model. All 96 actual UDR reads must match all 96 actual
software RX-data reads and tail writes in value, index and order. The ring
ends at head=tail=96 with no loss flag. TX head/tail and the command queue
remain zero, and UCSR0B stays `0x98`; these final values are exported.
This covers comment consumption, not command acceptance, ACKs or sustained
serial printing.

The peripheral owner preserves sticky timer flags, mask-independent clocks,
actual vector acknowledgement, OCR-driven PWM rearming and software overflow
arithmetic from the earlier model. Runtime TIFR5 clearing is forbidden;
rewriting OCR5A cannot erase an expired permission. OCR5A high writes use the
real shared Timer5 TEMP latch, and the low write commits that latch. TCNT
reads may overwrite TEMP; OCR reads leave it unchanged. The actual zero-demand
watchdog renewal must leave more than four and at most 12500 timer ticks.
No foreground TIFR1/Timer1 write or power-output exception is added.

### Preserved strict TCNT failure

The strict X44 run reaches `LDS r20,0x0094` at PC `0x26ef0`, cycle 1613824,
after 393 PWM services. Its closed read interval [1613824,1613825] contains
one Timer3 edge, with candidates 6303 and 6304. The default strict contract
rejects this case. Preserve this negative evidence and its frozen source;
do not shift the initial phase to avoid it or silently weaken the default.

The explicit foreground fixture therefore runs two global hypotheses:
`early-before-clock` chooses the counter immediately before the early
endpoint; `late-after-clock` chooses it after the late endpoint. Both latch
the coherent high byte into TEMP. This exception is allowed only for a real
two-cycle LDS and at most one clock edge in its stated interval. The late
candidate is previewed without advancing timers, flags or ADC state into the
future. Each report retains both candidates, chosen value and logical order.

Microchip's [ATmega2560 family datasheet, DS40002211A](https://ww1.microchip.com/downloads/en/devicedoc/atmega640-1280-1281-2560-2561-datasheet-ds40002211a.pdf),
§§7.8–7.8.1 and 17.3, specifies interrupt return and coherent 16-bit register
access. The [AVR Instruction Set Manual, DS40002198A](https://ww1.microchip.com/downloads/en/devicedoc/AVR-Instruction-Set-Manual-DS40002198A.pdf),
§§5.70 and 5.123, specifies LDS and WDR. These sources do not settle the
precise timer-edge/TEMP-latch bus order used here. Both endpoints remain
hypotheses, not identified silicon timing.

The comparison removes only declared order names, ADC coincidence metadata
and internal ADC start/completion cycles, and the TCNT selected/boundary/order
fields. Every other returned field, including actual foreground call times,
RX reads, masks, motion/GPIO and final CPU/SRAM digest, must agree across the
four order combinations for each board/phase. These are globally uniform
orders, **not all mixed per-event choices** or an exhaustive phase proof.

## Local checks and observations

All 32 cases in the frozen candidate-D suite pass, including the complete
comparison of all four order combinations in each of eight groups. Each
executes 192 motion slots, consumes all 96 RX bytes, services 400 PWM and
100 overflow handlers, consumes 400 ADC samples, publishes twelve sample
blocks and completes one regular thermal/watchdog pass. Software time ends
at 102 ms plus 50 fractional units. Final health/transport assertions add
explicit state checks; the complete exact push CI must verify the final
source revision.

| Board | Main rounds | Elapsed CPU cycles | Stack peak | Longest observed I-clear | Maximum PWM flag-to-rearm | Maximum TOV0-to-ack | Minimum FIFO2 successor slack |
|---|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 275 | 1639834–1639981 | 264 B | 630 | 864 | 826 | 885 |
| RF2000 | 273 | 1641370–1641380 | 271 B | 630 | 704 | 857 | 724 |
| RF2000v2 | 273 | 1639171–1639762 | 274 B | 630 | 678 | 923 | 889 |
| RF2000-X44 | 275 | 1640849–1640857 | 269 B | 630 | 889 | 1093 | 897 |

Timing columns are CPU cycles. Stack and response extrema describe only
these finite cases; none is a global reserve or worst-case bound. Observed
thermal call durations include interrupts. They reach 14453/27978/30925/19466
cycles respectively, not isolated own costs or general thermal WCET.

`tests/task0032-foreground.py` checks nine directed continuation groups:
caller frames, repeated numeric return PC at a deeper frame, stop-before-op,
real CALL/CLI after RETI, SEI/SREG deferrals, absolute hardware-entry masking,
explicit WDR ownership and exact loop counting. Independent linked review
also exercised all 128 entry-SREG patterns for the actual overflow handler
on all four images (512 contexts), and 36 actual Timer1/main-CALL contexts.
These complement actual foreground cases rather than implement a second CPU.

`tests/task0032-avr-peripherals.py` retains 16414 timer histories and 128 ADC
phases, adds 4096 directed TCNT endpoint/coherent-latch cases, and checks that
late previews do not publish future flags. Directed negatives cover incorrect
instruction/interval, unrelated foreground writes, PA5/heaters/WDI, sticky
Timer5 expiry, TEMP sharing and watchdog/deadline ownership. The final DWARF
contract passes on all four original images. A separate exact comparison of
all 16 older `jointPeripheralCases` against original #1831 reports passes
without field normalization on the frozen candidate-D source.

## Continuation and remaining obligations

Qualify and retain this exact push before another functional change. Then
extend the existing hardware owner across actual DMS/TWI status/data
transactions and later foreground periods. Add USART TX/UDRE and real
command/ACK work before claiming host admission or throughput; retain the
comment-only and old NOP cases as narrower references. Prepared motion and
conditional settings are not a reachable calibrated-print startup proof.

Cold startup, all mixed event orders, powered-heater leases and expiry,
independent watchdog/reset timing, general UI work, real pressure samples,
arrival envelopes, E/ECMP lag, sustained serial printing, complete mask/stack
inventory, global P0 and every Task0032 C–H gate remain open. No rate/group
choice or mechanical tolerance follows from the observed extrema.
**`releaseProof=false`; FLASH FORBIDDEN.**
