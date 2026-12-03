# Task0032 — DMS/TWI on the shared linked chronology

## Qualified predecessor and current work

The main/RX/thermal predecessor is `30a9a38a402eeb67c8ef6a609b6e3a14420a01b2`:
exact push [canonical #1832](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47148687002),
[native/CMake/pair #268](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47148687000),
and [supplemental #788](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47148687046)
all succeeded. Its [immutable retention and reproduction](https://github.com/Nibbels/Repetier-Firmware/blob/39fe575a1f97802bc30f04962a1858850d2e82ac/task0032/2026-12-03/linked-foreground-1832/README.md)
preserves the complete 32 cases, independent reviews and original image
identities. The predecessor documents' pending-CI wording is historical.

This first increment adds the restricted hardware component and independent
directed checks. **It does not yet extend a linked case past 120 ms.** The
new source requires its own exact push CI. Existing firmware, dispatcher,
foreground and peripheral case inputs remain unchanged. After qualification,
attach this owner to their same clock and execute real status/result/trigger
transactions, publication and pressure consumption.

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

## Directed checks and next linked assertions

`tests/task0032-twi-peripheral.py` is discovered by the existing canonical
host suite. Prescribed histories check busy/idle/result reads and trigger,
W1C/held bytes, distinct status publication, STOP without TWINT, independent
sensor progress, cancellation without stale events, NACK/stalls, strict
access boundaries and time-partition invariance. A separate old-data plus
idle-config frame differs from the later full result in both data bytes.
These checks do not replace the existing actual-source `twi-transfer` and
`strain-gauge` replays or execute the linked firmware.

The next linked cases must retain actual main PC/stack, include movement
and RX during DMS bus work, and observe publication only through firmware
stores. Source facts to assert: first status due at software 120 ms; busy
repoll at the actual completion argument plus 5 ms; strict conversion
deadline 200 ms; real three-ms bus timeout; hardware progress/completed STOP
takes priority over timeout. Publication stores the enclosing service's
time argument, which may precede the current software clock after IRQs.
The next real trigger may begin within that same call. Continue through a
real pressure-feature consumer and a main-loop boundary, preserving all
motion/RX/ADC/thermal/GPIO/stack checks and the old case objects.

Active compensation, arbitrary conversion/electrical timing, cold boot,
general UI/TX/command admission, pressure protection over full windows,
E/ECMP arrival/service/lag, global P0 and every Task0032 C–H gate remain open.
**`releaseProof=false`; FLASH FORBIDDEN.**
