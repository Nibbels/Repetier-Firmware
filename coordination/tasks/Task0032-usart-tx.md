# Task0032 — actual USART TX on the shared linked chronology

## Baseline and exact scope

S3.124 source `932c8e20076d0e23095c01db708e154d7a0383e1` is qualified by
[canonical #1835](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47189605376),
[native/CMake/pair #271](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47189605383)
and [supplemental #791](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47189604949).
Its [complete retained package](https://github.com/Nibbels/Repetier-Firmware/blob/1701ca2e7034e21a749a28bf5e7242c908a631e6/task0032/2026-12-03/linked-dms-s3-124/README.md)
includes the 20 full reproductions, 1398 member hashes, all 40 image/recovery
comparisons, failed first CI attempt and the actual next-step design. The ZIP
is retained as four checked binary parts; reconstruction reproduces its exact
32,290,061 bytes and SHA-256
`e1aedf9ae0a84d8ab64061a37024eca6626a96882f546b81a688f8c9c7b7fe38`.

S3.125 extends only host qualification. Firmware and the selected instruction
interpreter are unchanged. Existing RX-only objects retain their original
idle-transmitter premise and output. New cases compose the TX hardware state
with the same actual main PC, stack, timer/ADC/DMS events and interrupt engine.
Source `7c4f5c6064f1130f30f4ba297d42db8ba93c0558` passed exact push
[canonical #1836](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47207576588),
[native/CMake/pair #272, attempt 2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47207576583)
and [supplemental #792](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47207576624).
The [retained S3.125 package](https://github.com/Nibbels/Repetier-Firmware/blob/10ba11b04485bff6089f9d6142f5b575414e5687/task0032/2026-12-03/linked-tx-s3-125/README.md)
contains both native attempts, full original-report comparison, eight complete
TX and four arithmetic-proof reproductions, and all 40 unchanged image mappings.

## Transmitter contract

`tools/task0032/usart_tx.py` owns one transmit holding buffer and one shift
register. Only an observed actual UDR store supplies a byte. Acceptance,
shift start and complete frame have distinct timestamps and ordered IDs.
No callback changes a firmware ring, calls a service or publishes an ACK.

The fixed diagnostic mode is nominal 16 MHz, 250000 baud, 8N1: 64 clocks per
bit and 640 per frame. An idle buffered byte enters the shifter on the
**strictly next declared bit edge**. A queued successor starts when the
preceding stop bit completes. Idle transfer phase and timing are explicit
model inputs; no undocumented CPU-to-USART pipeline bound is inferred.
Coincident TX events at either MMIO access endpoint reject, including events
already advanced by the outer instruction-boundary callback.

UDRE reflects the holding buffer, independently of the shifter. Interrupt
selection does not clear it. A UDR write with a full holding buffer rejects
the unsupported loss-producing path. TXC becomes set on terminal completion
and stays set across later UDR writes; the component tests its W1C behavior.
This steady-state linked profile does not execute UCSR0A writes, cold USART
initialization, TXC interrupts or runtime mode/baud/TXEN changes; those writes
remain rejected rather than being assigned invented semantics.

The shared MMIO bridge reads RX data from its existing FIFO and writes TX
data into separate storage. UCSR0A combines FIFO-associated RX flags with TX
flags. Only the actual foreground publisher may enable UDRIE, and only the
actual empty UDRE handler may disable it. Other UCSR0B changes reject.
Hardware continues under IRQ masks and inside other handlers. Vector order
is Timer1, Timer0 COMPA, COMPB, OVF, RX, then UDRE. Existing SEI/RETI deferral,
Timer1 self-mask and nonnested lower handlers remain in force.

Primary source: [Microchip DS40002211A](https://ww1.microchip.com/downloads/aemDocuments/documents/OTH/ProductDocuments/DataSheets/ATmega640-1280-1281-2560-2561-Datasheet-DS40002211A.pdf),
sections 22.6.1, 22.6.3, 22.6.5 and 22.10.1–3. These establish register and
buffer semantics, not the declared idle transfer-clock hypothesis or host
receipt timing.

## Actual linked consumer and independent checks

`NestedE` executes vector 26 on the original interpreter. Each invocation
must preserve RX storage, E ownership, Timer1, STEP outputs and the actual
interrupted caller. Only the TX tail, defined quarantine-bit release,
USART mask/data registers and CPU restoration registers may be written.
The tail store is recorded after the actual UDR acceptance. Nested TX
instructions and cycles are removed from Timer1's exclusive classification,
without losing their inclusive interference or stack cost.

The separate `current-transport-linked.py` path enumeration supplies the
same-image permitted cycle classes and UDR-store position. At the predecessor
all four images have 61 clocks for an empty handler, 74/78/84 for nonempty
paths and a completed UDR store at 42 clocks from vector admission. The new
clean-ring cases exercise 61 and 74; they do not claim the quarantine paths
were exercised by this new workload.

`tests/task0032-usart-tx.py` checks prescribed two-slot histories, no-IRQ
hardware progress, sticky TXC/W1C, full-buffer rejection, MMIO boundaries,
all 64 declared bit phases, time-partition invariance and simultaneous RX/TX
storage independence. `tests/task0032-foreground.py` adds all 80 priority,
readiness and mask combinations plus a real interpreted CALL after RETI
before pending UDRE admission. These synthetic selector controls remain
separate from actual linked vector execution.

## Finite main/RX/thermal/DMS cases

Two new `jointTxCases` per board retain the existing three prepared dense
144-slot X/E segments, Advance gain 1310, nominal maximum 5000 and no active
ECMP/Z compensation:

| Case | Declared prehistory | Actual required result |
| --- | --- | --- |
| warm-ring-wrap | 63 bytes already published, tail 57, head 56, cumulative publication 120; empty hardware with sticky TXC set | all 63 exact ordered bytes complete on the wire, tail wraps to 56, one final empty handler disables UDRIE |
| empty-enabled-control | empty ring at cursor 57, cumulative publication 57; empty hardware with sticky TXC set and UDRE enabled | exactly one empty handler, no UDR store or frame, UDRIE disabled |

The initial sticky TXC follows the 57 already retired bytes and empty
hardware; no fictional runtime flag clear is assumed. The ring seed is
explicit publication prehistory. **These cases prove actual consumer
execution, not foreground publication or ACK production.**

RX offers two fixed comment bursts: 16 bytes from cycle 100 and 80 from
cycle 1936000, with 640-clock starts and declared completion at start+616.
The first overlaps TX and Timer1 startup work; the second overlaps the later
real DMS transaction and motion. The initial 63-byte TX drain ends before
the first physical primary/E STEP pulse, and before DMS bus work. Explicit
wire-window STEP witnesses record this separation; a shared trace alone
does not prove simultaneous physical pulse and TX service.
Every case retains all 96 RX bytes, the strict finite FIFO2 certificate,
432 completed primary slots, exact signed E balance with 640 rises,
one completed zero-demand thermal pass and the actual later DMS consumer.
The exact-push CI and retained comparison preserve all previous complete
board objects, including 20 DMS, 32 foreground and 16 peripheral cases.

The final state requires head=tail, UDRIE disabled, both hardware slots
empty, and one complete frame for each actual UDR acceptance. Ring
retirement, `flush()` and resend-marker handoff remain distinct from wire
completion. None proves host receipt.

## Remaining work

The [S3.126 follow-up](Task0032-command-ack.md) adds actual checked ASCII and
Binary V2 G21 parsing, dispatch and ACK publication on this same chronology,
with its own qualification. Continue actual motion planner admission/refill, backpressure,
resend/quarantine and independent no-retirement/ACK deadlines. Neither
comment bursts nor this <200-ms trace proves the 20000 RX B/s representative
printing target, 2000-ms deadlines, general peripheral timing or global
response/arrival bounds. E/ECMP arrival/service/mechanical lag, active
compensation and powered heater safety remain open. No rate/group choice
or downstream activation follows. **`releaseProof=false`; FLASH FORBIDDEN.**
