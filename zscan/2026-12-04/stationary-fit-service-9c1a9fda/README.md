# Stationary fit interval on the four Canonical #1870 images

The candidate analysis starts at the linked numerical `advanceFit` entry.
The direct main caller uses `checkForPeriodicalActions → handleScanWorkTasks
→ dispatchScanWork → measurePoint`. Host M3900 can instead run the periodic
pump inside its command frame. Neither caller path is included in elapsed
time here.

Both scan initializers drain prior physical outputs and inhibit the E motors.
Inhibition clears the lead and pending E and disarms Timer0 COMPA. The fit
starts after the final guarded Z move has retired and a new settled clearance
sample has been checked. Scan homing checks for a cleared correction, and its
admission keeps compensation disabled. The analysis assumes the stationary
invariant at entry: no queued or direct motion, no residual Z correction,
no E lead or armed COMPA, no stale Timer1 remainder, and a valid clock.
It also starts with an intact COMPB schedule and no prior unfinished COMPB
invocation at the preceding equality. The scope is a healthy slice without
thermal/progress expiry, outlet faults or a terminal transition.

The exact linked conditional Timer1 graph caps its own work at 729 clocks
before entry overhead. In this idle path with no prior Timer1 remainder the
nominal TOP is 3000, making equalities at least 3001 clocks apart. That
depends on entering with the previous idle rearm already established and
preserving the bounded response. No Timer1 SEI was reached. The two
SREG restores per image restore the I-clear state captured on vector entry
or by the helper. All seven fit CLI sites on each image are the compiler
stack-pointer update. Charge five cycles for the fit blackout and nearby
admission boundary.

The response calculation charges 15 cycles per vector in addition to the
body, including vector entry and an in-flight or mandatory resumed
instruction. Before COMPB enters, one previously selected lower-priority
vector can block it. This costs up to 121/125/125/116 clocks. Further UART
interrupts have lower priority than a pending COMPB and cannot take that
slot. For Timer1 use the phased PWM peak as the largest possible lower
blocker. Its response is less than 3001 clocks, so no additional Timer1
backlog develops. For COMPB count at most the initial pending Timer1 plus
the releases in the window, using floor(window/3001)+2 invocations. The
full PWM response stays below 4032 clocks from flag visibility, which
preserves the next nominal 4096-clock equality under these assumptions.

| Board | Timer1 response upper (cycles) | COMPB to OCR0B write upper (cycles) | COMPB through RETI upper (cycles) | Fit elapsed upper with saturated RX and initial TX drain (ms) |
| --- | ---: | ---: | ---: | ---: |
| RF1000 | 2105 | 1726 | 3714 | 66.531125 |
| RF2000 | 2356 | 1734 | 3969 | 67.4291875 |
| RF2000v2 | 2356 | 1734 | 3969 | 67.4291875 |
| RF2000-X44 | 2205 | 1716 | 3809 | 67.2573125 |

The fit's elapsed-time fixed point adds the 490,494-cycle numerical bound
to finite-window demand from Timer1, COMPB, Timer0 OVF and USART RX/TX. It
counts two PWM releases beyond floor(window/4096), and three overflow
invocations beyond floor(window/16384) to cover initial and endpoint
effects. The phased PWM envelope uses the archived linked base and event
surcharges. The heater-frame, compensation and ADC-publication events
are separated by at least 128, 62 and 32 serviced PWM invocations in this
steady case. The key gate has two-on/two-off phase, charged at most
ceil(PWM invocations/2)+2 times. The UART wire envelope allows full-rate
RX and its initial bursts. Saturated RX can overrun the software ring.
The RX vector's full body bound includes loss paths, and subsequent
foreground processing can stop for transport failure independently.

The fit and active timer/USART vectors have no TX publisher. The TX
ring starts with at most 63 bytes. Allow up to 64 TX delivery invocations
for initial carry and one empty-ring disarm, with dispatch allowances.
For comparison, permitting generic simultaneous wire saturation and
recurring TX wake/disarm throughout the call yields 144.582375,
148.7081875, 148.7081875 and 148.15 ms. That broader envelope does not
use the fit-specific publisher exclusion.

A thermal flag is posted every 391 serviced COMPB invocations. Continuous
4096-clock equality spacing would give a nominal 100.096 ms for that
count. Taking 100.096 ms and the worst 67.4291875 ms fit result from the
200 ms lease, then reserving the four timer ticks for renewal, leaves
518,573 clocks arithmetically. Charging another full timer tick for
quantization, 64 clocks for flag visibility and 3969 clocks for old/new
PWM publication jitter leaves 514,284 clocks (32.14275 ms) for work that
still needs an upper bound. This arithmetic is an available budget under
the assumptions, with no established thermal slack.

The earliest missing premise across the enclosing scan is the COMPB and
Timer1 carry-in from the preceding moving/settling phases. The stationary
fit result cannot certify that the preceding guarded Z motion met every
COMPB rearm, that the first fit enters with no stale Timer1 continuation,
or that the current renewal epoch has sufficient time left. The full
renewal-to-renewal proof must also bound the outer dispatch, IRQ carry-in,
periodic work, next thermal pass and fault/terminal paths on the same
images. The exact Actions data, conditional idle report and fixed-point
values in the companion JSON retain what was calculated.

## Retained replay inputs

The [archived board ZIPs](https://github.com/Nibbels/Repetier-Firmware/tree/b601796cbefc1e30e3eff7c33d60e1141ef07ec5/zscan/2026-12-04/mesh-persistence-9c1a9fda) carry the four linked images, symbols and disassembly. [service-proof.zip](service-proof.zip) carries the exact Canonical summary, IRQ CPU report and UART wire report, as well as the analysis scripts and results. Its SHA-256 is `16a33995c5a2bd94b0b74e90381ff1c3c10e329b393b8148ba483e660ce9fee3`.

A reduced replay ZIP consists of the root summary and two `task0032/` reports from the service bundle, plus the ELF, HEX, symbols and disassembly at their original board-prefixed paths from the four board ZIPs. The archived scripts accept that reduced input after verifying the original member hashes and still report the original Canonical artifact identity. The stationary composition was reproduced byte-for-byte from that reduced input.

On the default scan settings, the settled clearance capture has at least 365 software milliseconds between the start of settling and the third eligible DMS conversion start, from the 100 ms settling time, 15 ms synchronizing allowance and two 125 ms conversion intervals. It provides a candidate idle prelude. Admission, rearming and completed heater-renewal age still need a cross-phase bound across the normal foreground pump during that prelude.
