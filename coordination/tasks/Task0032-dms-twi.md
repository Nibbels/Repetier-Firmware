# Task0032 — DMS/TWI on the shared linked chronology

## Qualified predecessor and current work

The main/RX/thermal predecessor is `30a9a38a402eeb67c8ef6a609b6e3a14420a01b2`:
exact push [canonical #1832](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47148687002),
[native/CMake/pair #268](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47148687000),
and [supplemental #788](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47148687046)
all succeeded. Its [immutable retention and reproduction](https://github.com/Nibbels/Repetier-Firmware/blob/39fe575a1f97802bc30f04962a1858850d2e82ac/task0032/2026-12-03/linked-foreground-1832/README.md)
preserves the complete 32 cases, independent reviews and original image
identities. The predecessor documents' pending-CI wording is historical.

The hardware component `fe7f67404f78cfec890e10c6156ca2c4e0f094cd` passed exact
push [canonical #1833](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47173744553),
[native/CMake/pair #269](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47173744470),
and [supplemental #789](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47173744622).
Its [immutable retained comparison](https://github.com/Nibbels/Repetier-Firmware/blob/74aa6336a47a2335021082b59702ca059be17008/task0032/2026-12-03/dms-component-1833/README.md)
proves all 40 final image/recovery files and the complete older Advance/IRQ
board objects unchanged, without case-field normalization.

**S3.124 is qualified at `932c8e20076d0e23095c01db708e154d7a0383e1`:**
[canonical #1835](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47189605376),
[native/CMake/pair #271](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47189605383)
and [supplemental #791](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47189604949)
all passed. Existing foreground cases
retain their original 120-ms fence. Only the new `jointDmsCases` continue to
less than 200 ms. Firmware sources and the selected instruction interpreter
remain unchanged. The [complete immutable archive](https://github.com/Nibbels/Repetier-Firmware/blob/1701ca2e7034e21a749a28bf5e7242c908a631e6/task0032/2026-12-03/linked-dms-s3-124/README.md)
retains final CI, original reports, all 20 full reproductions and the failed
first attempt. Verification reads all 40 reference images and checks 1398
member hashes. Four ordered binary parts reconstruct the exact original
32,290,061-byte ZIP; per-part and whole-file hashes are recorded and checked.

## Hardware component contract

`tools/task0032/twi_peripheral.py` owns only TWI registers/events and a
declared single-shot ADS1100. It never writes a firmware object, advances
software milliseconds, calls a service or publishes history. Scope is one
master, address 0x49, fixed TWBR 72/prescaler 1, three-byte reads, one-byte
configuration/trigger writes and no TWI interrupt.

Each actual TWINT W1C command starts exactly one START, address, data or STOP
phase. While TWINT is set, the next byte cannot progress. TWDR retains its
received byte even if the sensor subsequently completes a conversion.
TWSTA is software-cleared; STOP clears TWSTO without setting TWINT. TWSR
changes one CPU clock after TWINT. Unspecified MMIO/event coincidences,
register modes, addresses, read lengths and ACK sequences reject. Runtime
TWBR/prescaler changes, repeated START, arbitration and line-level recovery
are outside this component.

TWEN disable cancels pending bus work and its later completion, leaving the
sensor's independent conversion intact. The supported timeout cleanup is
TWCR=0 then 4 with TWINT already clear, including pending STOP. Disable with
a pending TWINT/status publication is rejected: undocumented flag-reset
semantics are not invented. External first-transaction START-stall,
address-NACK and STOP-stall inputs support subsequent actual-source checks.

At nominal 16 MHz, the configured SCL divisor is 160 CPU clocks and nine
SCL periods are 1440 clocks. This component assumes that byte duration.
START/STOP durations (initially 160 clocks each), the CPU-store-to-bus
relationship and ADC conversion completion are **explicit diagnostic
inputs**, not measured silicon/electrical bounds. No normal sensor clock
stretch is assumed. The warm trigger and prior output have separate
provenance from every later actual trigger. Each received byte retains
conversion ID, busy ID and its interval. A conversion overlapping a byte
rejects; completion strictly between bytes is supported. Thus a status
frame can contain old data followed by idle configuration. Only the real
firmware's separate complete ReadResult may publish the later stable value.

Primary sources: [ATmega2560 family DS40002211A](https://ww1.microchip.com/downloads/aemDocuments/documents/OTH/ProductDocuments/DataSheets/ATmega640-1280-1281-2560-2561-Datasheet-DS40002211A.pdf),
sections 24.5.2, 24.5.5, 24.6 and 24.9.2–24.9.4;
[ADS1100 SBAS239B](https://www.ti.com/lit/ds/symlink/ads1100.pdf), pages 7–12.
These establish the register/protocol semantics, not the selected finite
event delays or an undocumented cross-byte sensor latch.

## Directed component checks

`tests/task0032-twi-peripheral.py` is discovered by the existing canonical
host suite. Prescribed histories check busy/idle/result reads and trigger,
W1C/held bytes, distinct status publication, STOP without TWINT, independent
sensor progress, cancellation without stale events, NACK/stalls, strict
access boundaries and time-partition invariance. A separate old-data plus
idle-config frame differs from the later full result in both data bytes.
These checks do not replace the existing actual-source `twi-transfer` and
`strain-gauge` replays or the separate linked cases.

## Actual linked cases and passive witnesses

`WarmPeripherals` advances TWI/ADS beside the existing timers and thermal ADC
at every actual instruction boundary, including ISR execution. Only actual
foreground TWI instructions may read/write its registers; unknown IRQ owners,
line sampling and unsupported MMIO still reject. No hardware callback writes
a C++ object, advances software time, calls a service or publishes history.

The five cases per board use three prepared 144-slot dense X/E segments,
Advance gain 1310, nominal maximum 5000 and no ECMP/active Z compensation.
They offer 96 comment bytes at 250 kbaud beginning at wall time 121 ms. A
preliminary 120-ms burst was consumed before the first bus transaction and
therefore failed the intended overlap assertion; that diagnostic is retained.
Actual START-to-STOP/cancellation windows now contain real RX consumption and
motion. Queue ownership and surrounding physical X/E edges also witness the
short pressure-consumer interval; a short function need not contain a STEP
edge itself. No arrival or sustained-rate claim follows from this workload.

| Case | Fixed external input | Required actual firmware outcome |
| --- | --- | --- |
| nominal | warm conversion completes at 130 ms | busy status, later idle status, separate full result, one publication and next completed trigger |
| old-data-idle-status | completion strictly between the first status frame's LOW and CONFIG bytes | discard old data despite idle status; publish only the separate new result |
| start-stuck | first START never completes | actual polled timeout, TWCR 0/4, Error/Fault and retry scheduled |
| address-nack | first read address receives status 0x48 | actual error STOP, STOP completion, Error/Fault without timeout reset |
| stop-stuck | first STOP never completes | three received bytes remain unpublished; actual timeout and TWCR 0/4 |

The race timestamp is the integer midpoint of the completed nominal trace's
LOW-complete/CONFIG-start gap. It is frozen before a fresh full replay; that
replay must independently satisfy the same strict gap. The status has old
bytes `[0x7f,0xff]` and idle configuration with conversion IDs `[0,0,1]`;
the result has `[0xfb,0x2e]` and IDs `[1,1,1]`. Both data bytes differ. This is
an adversarial diagnostic input, not a sensor-clock or latch guarantee.

`dms_foreground.py` uses the existing real call tracker and observes completed
stores. Entry arguments are captured only after IRQ admission; completed
returns are captured before the following IRQ admission. Full caller lists
and SP must restore. The actual Ready store requires I=0, complete first
history slot, sequence/index/size 1, real ReadResult phase, completed STOP
and released transfer ownership. Publication retains the enclosing service
argument even when interrupt execution has advanced the clock. The next
trigger's actual wire acceptance has distinct sensor provenance.

The real later pressure feature calls `latest` and `updateDigitCompensation`
and writes the stop-window sum/count. Successful cases consume -1234 once;
failed cases consume Fault and retain empty history/windows even after the
sensor completes at 130 ms. Disabled compensation leaves the digit filter,
interval scale and SenseOffset state neutral. This does not close an entire
pressure-protection window or qualify active DigitFlow/SenseOffset control.

The initial complete local set passes 20/20 cases, ending at approximately
160.45–161.21 ms, with 432 primary slots and 640 physical E rises preserving
the exact signed balance, all 96 RX bytes, one regular
zero-demand thermal pass/WDR, 626–629 actual PWM/ADC samples and 156–157
overflow services per case. Complete older 32 foreground objects also compare
exactly to #1832. Final exact-push CI and the independent full reproduction
now confirm these results; the archive above retains their separate origins.
The first linked push `224399a8efcd2eaf10c33fa5f481d35e057ec535` did not
qualify: canonical #1834 was cancelled after 35 minutes with a configured
30-minute job budget and no uploaded artifact. Its final log was unavailable
(BlobNotFound); elapsed time suggests budget exhaustion, but no assertion or
specific model failure can be inferred from the missing log. Native #270
completed its builds/CMake checks, then explicitly failed waiting for that
exact canonical artifact. Supplemental #790 passed. Their raw run/job state,
available log and partial native evidence are retained with S3.124.

The successful `932c8e20` repair changed only CI budgets and checkpoint documentation:
canonical 45 minutes, native job 60 minutes and exact-artifact wait 50 minutes.
The entire test set and its strict assertions remained unchanged and the
exact push passed all gates. The qualified predecessor took about 21
minutes and the 20 added local replays take about three minutes, but those
observations did not predict this hosted run reliably. No duplicate workflow
or weakened firmware gate is introduced.

Selected traces observe bus timeout at supplied service age 3 or 4 ms;
they do not establish a wall-time response bound. Natural witnesses that
already-signalled progress wins after at least 3 ms occur here on RF1000 and
RF2000, not all boards. Failure retries are scheduled at 224–229 ms and are
outside this less-than-200-ms fixture; recovery is not claimed. New cases use
one explicit ADC-start order and the early TCNT endpoint hypothesis. The old
full sensitivity pairs and strict X44 rejection remain unchanged. General
silicon/event ordering and phase coverage remain open.

Active compensation, arbitrary conversion/electrical timing, cold boot,
general UI/TX/command admission, pressure protection over full windows,
E/ECMP arrival/service/lag, global P0 and every Task0032 C–H gate remain open.
**`releaseProof=false`; FLASH FORBIDDEN.**

The next [TX/UDRE increment](Task0032-usart-tx.md) extends the same USART owner
before real command/ACK workloads and host admission. Its own exact-push
qualification is separate. Do not rebuild the completed main/RX/thermal/DMS
continuation or interpret its finite cases as a global response proof.
