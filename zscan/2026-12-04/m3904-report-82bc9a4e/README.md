# M3904 RAM-grid heater service qualification

PR #128 source `82bc9a4e900aa804575f0efc46e34491284ecf1f` was tested on
target `236a7e21a66b5ec96d0d29c254c1f22268b6a93b` as merge
`fe2515613c5afb22e7752d1dff7460df5fd69812`.

[Canonical #1871](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47350089990),
[Native/CMake/pair #307](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47350090012)
and [Supplemental #827](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47350089992)
passed. Canonical published 116 text host reports. Native built all four
actual CMake images and passed the exact canonical/native comparison.

| Board | Raw Flash (B) | Flash delta (B) | Global SRAM (B) | Gap to bootloader after 256 B internal padding (B) |
| --- | ---: | ---: | ---: | ---: |
| RF1000 | 246648 | +24 | 6050 | 7048 |
| RF2000 | 253292 | +14 | 6018 | 404 |
| RF2000v2 | 253296 | +14 | 6136 | 400 |
| RF2000-X44 | 249156 | +4 | 6033 | 4540 |

The RF2000v2 P0 report fixture selects a valid 25×29 stored mesh and
reports the active RAM grid. Baseline and revised reports contain the same
5,186 output bytes. At 250 kbaud and 8N1, allowing for the transmit ring,
UART buffer and phase gives a nominal baseline wire floor of 204.8 ms
before the report can return. The revised path calls the existing thermal
service 29 times, with at most 175 output bytes between opportunities in
this fixture. The host regression verifies per-row service, no EEPROM
access for the active grid and early return when service latches a fault.
Thermal response under arbitrary concurrent work still requires its own
bound.

We independently replayed 73 fit cases per board on the four canonical
AVR ELFs for this merge. All 292 cases matched both their independent
reference and the earlier result. Every board retained a longest observed
fit slice of 100,224 cycles and a largest observed numerical stack of
124 B. The [stationary fit bound](https://github.com/Nibbels/Repetier-Firmware/tree/2cf67b9bca417f9c39b9f0fab0e992d4d03aeb53/zscan/2026-12-04/stationary-fit-service-9c1a9fda)
is tied to the earlier exact image set.

Each board ZIP holds the original ELF, HEX, map, symbols, disassembly
and captured fit source header. The replays ZIP holds the build summaries,
native CMake and pair reports, local fit ABI and case outputs, and the M3904
reproducer. Digests and exact merge identities are in [manifest.json](manifest.json).
