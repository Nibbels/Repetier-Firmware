# Combined homing and ZScan qualification

[PR #128](https://github.com/Nibbels/Repetier-Firmware/pull/128) head
`6e103761eadac4c23ef36ef201f5c2ff1e2ab6c6` was tested against
`c440fc8e87b98920f7819e2c8e8afafe8fcd4bc9` as merge
`b5dc2be0cbb5fb16dc2d4a72ba6c3918f279b035`. The Homing firmware
change is `db201b3e0d2d2f2a93f928316df94f2a254e1460`.
The synchronization carries the target's reviewed Task0032 pin and its
checkpoint, with identical firmware, test and tool inputs to that Homing
commit.

[Canonical #1874](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47361925604),
[Native/CMake/pair #310](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47361925915)
and [Supplemental #830](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47361925624)
completed successfully. The target's exact push checks
[#1873](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47360840337),
[#309](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47360840452)
and [#829](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47360840302)
also passed.

The reference operation drains admitted motion, checks again for scan
ownership, suspends compensation before moving, and returns success or
failure. G28 and the menu share the reference-and-activate action. The
activation guard requires X, Y and Z references, a permitted machine state
and a completed scan transaction. It uses the selected RAM mesh. Scan
reference moves use the reference operation directly, with switch and
ledger validation before the first lift. Host replays cover a foreign scan
starting during the drain, a last missing reference restored by partial
homing, a failed reference, a late terminal stop and scan lift admission.

| Board | Raw Flash B | Delta from #1871 B | Global SRAM B | Internal reserve B | Gap to bootloader B |
| --- | ---: | ---: | ---: | ---: | ---: |
| RF1000 | 246724 | +76 | 6050 | 256 | 6972 |
| RF2000 | 253368 | +76 | 6018 | 256 | 328 |
| RF2000v2 | 253372 | +76 | 6136 | 256 | 324 |
| RF2000-X44 | 249232 | +76 | 6033 | 258 | 4462 |

All 292 fit cases, 73 per board, passed the independent reference on the
four hosted Canonical ELFs and reproduced the numerical outcomes from
#1871. The maximum observed slice used 100,224 cycles and the numerical
stack reached 124 B on each board.

Each board ZIP holds the original Canonical ELF, HEX, map, disassembly,
symbols and captured pressure source header. The qualification ZIP holds
the fit fixtures and outcomes, native reports, CMake and exact pair
comparison, selected canonical host reports, and supplemental artifacts.
The manifest pins every board image, original artifact and archived bundle.

Task0032/0039 owns the development merge and the checks on the actual
integration SHA. The remaining ZScan service work will use a follow-up
branch based on that verified common firmware. The first open
[clearance-to-fit proof](https://github.com/Nibbels/Repetier-Firmware/tree/b7e820142a3e56ffa43b7de7fa5be35975acbac6/zscan/2026-12-04/clearance-first-fit-preflight)
concerns the Timer1 handover and the age of the last successful heater
grant. Hardware acceptance remains a separate gate.
