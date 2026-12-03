# Task0032 — finite joint PWM, overflow and ADC chronology

## Decision and integration

The maintained `advance-debt-linked.py` report now adds `jointPeripheralCases`
on the **same four canonical images** as its other motion/transport diagnostics.
It reuses `NestedE` instruction-boundary dispatch, real vector execution,
motion ownership checks and exclusive Timer1 accounting. It does not create
another firmware executor or change production firmware.

`avr_peripherals.py` owns restricted normal-timer and warm-ADC hardware state;
`peripheral_fixture.py` supplies the explicit initial state, MMIO contract and
state assertions. The old restricted traces remain controlled references with
their original assumptions. The new hardware owner does not delegate its
registers to the interpreter's isolated Timer0 approximation.

Qualified predecessor: `f4e2f5566666cbe6bb83874c8d60dc592aaea031`, exact push
[firmware #1829](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47120218599),
[native/CMake/pair #265](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47120218472)
and [supplemental #785](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47120218475)
all successful. Its [retained FIFO2 checkpoint](https://github.com/Nibbels/Repetier-Firmware/tree/9037a0d84d09d1f50d4818d46643f002e729dbdf/task0032/2026-12-03/fifo2-checkpoint-1829)
contains the exact audit and replay inputs. This peripheral revision is
qualified as `3ad16afcfa982a5e7374b6d578edbfdf97bfbf0d`: exact push
[firmware #1831](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47128780477),
[native/CMake/pair #267](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47128779635)
and [supplemental #787](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47128780088)
all passed. The [retained exact comparison](https://github.com/Nibbels/Repetier-Firmware/tree/dddccbb7f84765ae046a759d3cfa3a07e4a4d8eb/task0032/2026-12-03/joint-peripherals-1831)
preserves the source, raw reports and reproducers; all 40 image/recovery files
are unchanged from #1829 within their build families. Existing diagnostic
objects remain equal after removing only the newly added fields.

The subsequent [real foreground extension](Task0032-foreground.md) adds
separate cases. The NOP-foreground contract and observations below remain
unchanged reference evidence.

## Explicit finite fixture

Each board runs two fixed states, each with two ADC-start event orders:

| State | Shared timer prescaler phase | ADC phase | Initial TCNT3 |
|---|---:|---:|---:|
| ordinary | 0 | 0 | 0 |
| wrap exercise | 63 | 37 | 64512 (`0xfc00`) |

Timer0 runs normally at /64; Timer3/5 at /256 from the **same** synchronous
prescaler phase. The ADC phase is independent. Timer0 starts with A=0/B=64,
clear flags and mask=5. Timer3 has zero compares/mask; Timer5 has a fresh A=12500
permission and zero mask. All COM outputs and unrelated interrupts are off.
The state is warm and explicitly seeded, not proven reachable through a whole
boot path. The discarded first ADC conversion is outside the fixture; the
first useful conversion is pending, with AVCC/right-adjusted single-ended
input, ADEN, /128, and no ADIE/ADATE.

The motion chain contains **two 96-slot segments**, actual nonzero Advance,
ECMP ratio 419430/2^23 and a -32 CMP target. Each finite RX burst offers 96
characters at 640 CPU-cycle start spacing and declared completion at start+616.
It retains the existing receiver-model uncertainty. Both E interval defaults
are preserved: 36 Timer0 ticks, or 40 on RF2000v2.

Heater/fan duties are zero, keys released and GPIO directions explicit. WDI is
an output whose PIN reads reflect its driven latch; it begins high after a
declared initial ping. No foreground parser or thermal pass is executed. A
one-cycle foreground NOP follows top-level RETI. Timer1 remains enabled and
executes its real empty-queue activity after motion finishes.

Stop only at a closed interrupt boundary after the chain/E/RX work and at least
400 completed PWM services, with no pending admitted source; the total scope
is capped below 1,920,000 CPU cycles (120 ms). Future periodic events and an
unfinished ADC conversion are not artificially drained. The real 200-ms
progress permission is never renewed by a posted tick.

## Hardware events and actual software effects

- Counter, OCR, flag, first-pending time, coalesced occurrence, acknowledgement
  and completed handler are separate. Masking a source cannot erase its flag
  or stop its clock. W1C clears only the requested bits.
- Selection priority is 17, 21, 22, 23, 25 among these admitted sources. Leave
  a timer flag pending throughout the five hardware-entry cycles, then
  acknowledge it as the actual vector JMP is reached. Preserve SEI/RETI/SREG
  deferrals, stack/register/far-register restoration and Timer1 self-masking.
- PWM's actual OCR0B read/add/store schedules its next match. No independent
  4096-cycle calendar or invented catch-up invocation is supplied. The warm
  fixture requires rearm strictly before next equality: flag-to-write <4032
  cycles. Nontrivial OCR retargets reject the equality plateau and its edges
  unless clock/write ordering commutes.
- Real vector 23 updates `elapsedMs` and its fractional remainder. Each
  completed invocation is checked against the exact fractional arithmetic;
  hardware time never directly increments firmware time. Loss-free TOV0
  requires wrap-to-ack <16384 and no coalesced overflow. A second unacknowledged
  wrap is exposed by the hardware model, not repaired with a synthetic ISR.
- Timer3/5 counters, wraps and inactive compare flags persist. Per-timer TEMP
  latches make TCNT low/high coherent; OCR reads leave TEMP unchanged. The wrap
  fixture executes the actual sample synchronization/W1C while retaining
  unrelated compare flags and sample SRAM.
- ADC conversions follow their continuing /128 clock, finish after 13 warm
  conversion periods, set ADIF and clear ADSC. Actual ADCL/ADCH reads lock and
  unlock the result pair; a result lost while locked cannot relabel the old
  value's channel. Real firmware reads, accumulates 32 samples, publishes and
  selects the next channel from the **linked flash channel list**. Each input
  is a declared stable ten-bit 512; this is not a thermal plant model.
- PWM's actual serviced-call counters post scan, compensation, feature and
  temperature flags. They are not ideal wall-clock releases and remain posted
  without foreground consumption. Completed foreground work remains zero.
- Lower handlers cannot alter E debt, STEP/DIR ownership, Timer1 or unrelated
  GPIO. PWM may write only declared heater/fan/WDI GPIO bits; all power outputs
  stay low. Their actual intervals are removed exactly once from Timer1's own
  CPU classification, after the ownership checks pass.

Primary hardware contract: Microchip
[DS40002211A](https://ww1.microchip.com/downloads/en/devicedoc/atmega640-1280-1281-2560-2561-datasheet-ds40002211a.pdf),
§§7.8–7.8.1 (entry/return), 16.5/16.8/16.9 (Timer0 compare/flags),
17.3/17.6/17.9 (16-bit latches/normal timers), 18 (shared prescaler), and
26.4/26.8 (ADC clock/control/result lock). The
[preserved adapter research](https://github.com/Nibbels/Repetier-Firmware/tree/4e055fe342e0145c4202b43bbfd7f6524a2c3be6/task0032/2026-12-03/fifo2-peripheral-research)
records the source-specific derivation and earlier fixed-input probes.

## Coincidences and scope guards

Same-bit hardware event/W1C or event/vector-ack coincidences are rejected.
TCNT3/5 low reads and ADC status/result-pair accesses reject a hardware change
in the closed interval covering both possible LDS read endpoints. The check
does not advance hardware into the future. Runtime timer configuration,
counter/clock writes, ADC disable/mode changes, busy MUX changes and unknown
MMIO accesses are outside this first contract.

The initial strict ADC-start guard exposed real start-write/ADC-edge
coincidences in these traces. Preserve that finding. The maintained fixtures
explicitly run **write-before-edge** and **edge-before-write**, with starts at
that edge or the next edge respectively. The default standalone model still
rejects an unspecified coincidence. Completion coincident with ADSC restart
or ADIF clear remains rejected in both modes.

The pair comparator removes only ADC order metadata and internal start/
completion timestamps, then compares every remaining reported field,
including final CPU/SRAM digest and GPIO state. These are two globally uniform
orders, **not all mixed decisions per event**, an exhaustive phase proof or
an independently validated silicon bus model.

## Observations confirmed by exact push CI

All 16 declared joint cases completed: each has 192 motion slots, 32 CMP rises,
96 UDR reads, 400 PWM services, 100 OVF services, 400 ADC samples and twelve
32-sample publications. Real firmware time ends at 102 ms plus 50 fractional
units (400 µs). All FIFO2 certificates and drainage checks pass in these
observed traces. No required PWM/overflow event coalesced. The wrap state
contains one real Timer3 overflow; default state contains none.

| Board | Maximum observed PWM flag-to-rearm | Maximum observed TOV0-to-ack | Minimum observed FIFO2 successor slack | Observed stack peak |
|---|---:|---:|---:|---:|
| RF1000 | 662 | 1495 | 652 | 121 B |
| RF2000 | 724 | 1251 | 683 | 121 B |
| RF2000v2 | 702 | 1067 | 798 | 121 B |
| RF2000-X44 | 1319 | 1144 | 665 | 121 B |

Timing columns are CPU cycles, maxima/minima over the declared cases only.
Do not use these as worst-case response, jitter allowance or stack reserve.
The paired ADC orders yield identical reported firmware execution and end
state. The ten distinct ADC-start coincidences across eight board/phase
combinations only move internal conversion events in these paired runs.

`tests/task0032-avr-peripherals.py` checks 16,414 independent timer-register
histories and 128 ADC phases, with directed coalescence, late OCR, W1C/ack,
result-lock/channel, start-order and MMIO-latch/interval guards. Independent
review also exercised actual linked OVF arithmetic across all 125 fractional
states and millisecond rollover. A separate local comparison found all
**100 existing RX/control/nested/stable-CMP cases unchanged** against #1829;
the retained exact push comparison confirms the previous linked report fields.

## Next work and unchanged obligations

The [next checkpoint](Task0032-foreground.md) continues the **existing**
interpreter with the actual main PC/stack, RX-ring draining and completed
thermal/watchdog work. Its separate warm-state premises and finite scope do
not expand the claims of these older NOP cases. Continue actual strain-gauge
TWI transactions and add TX/UDRE before command/ACK workloads. Keep fresh
sample tickets, Timer3 grants and non-resurrection of expired Timer5 permission
for later powered-heater cases.

General workload arrivals, completion response, E/ECMP lag, sustained serial
printing, foreground throughput, cold startup, powered heater expiry, global
P0, stack and all Task0032 C–H gates remain open. No rate/group choice follows
from this finite success. **`releaseProof=false`; FLASH FORBIDDEN.**
