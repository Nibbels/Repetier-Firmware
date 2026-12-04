# Z-scan exact-image evidence for PR #128

The four Canonical #1870 AVR images were built on merge
`1787b2b00b892a31e033f456e20471ee5d7d7975` from worker
`9c1a9fda3ab77e1ae2b6ed4e9daaab292cfbd3d6` and target
`236a7e21a66b5ec96d0d29c254c1f22268b6a93b`. The production tree
is `5ac07d3088ec3d67b787ca93cb700720a5b5ad98`.

[Canonical #1870](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47342944465),
[Native/CMake/pair #306](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47342944597)
and [Supplemental #826](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47342944279)
completed successfully. Canonical published 116 text host reports. Native ran
the CMake build on all four boards and the exact canonical/native pair stage.

Each board ZIP retains the original canonical ELF, flash HEX, linker map,
symbols, disassembly and captured pressure header, plus its native CMake
report. The common ZIP contains the canonical and native summaries, the run
metadata, both supplemental artifacts, the complete fit and frame outputs,
and conditional fit timing evidence. The board and common bundles together
contain the inputs required to repeat the fit replay. Checksums are in
[manifest.json](manifest.json).

All 292 AVR fit replays (73 per board) matched the separate reference status
and results. The longest observed slice was 100,224 cycles (6.264 ms at
16 MHz). The largest observed numerical stack was 124 B including the entry
return. The exact linked frame inventories have zero reconstruction errors.
The normal main-to-fit path has a conditional stack bound of 264 B before
interrupts, including its 127 B arithmetic call graph. The linked report
retains the callsite and frame witness for each board.

The conditional bound is 33 own CPU cycles for begin and 490,494 for a single
advance (30.655875 ms at 16 MHz). It assumes valid sealed capture and the
existing finite soft-float contracts. See `fit/conditional-fit-bound.md` in
the common ZIP. Upper elapsed response requires the surrounding service path
and admissible interrupt arrivals.

To reproduce the replay, extract all four board archives and the common ZIP
to a shared root, with the original canonical summary at its root. Use
`tools/scan-beta-linked-fit.py` from the worker source with that root as the
evidence directory and `fit/abi.json` as the ABI manifest. The test checks the
exact ELF, HEX and instruction bytes and applies the independent numerical
reference to each fixture. For the conditional own-cycle bound use
`fit/scan-fit-own-cycle-bound.py` with that worker source and a board ZIP.

The M3904 diagnostic in the common ZIP compares the earlier RAM-grid report
with the later row service change. It is an actual-source host replay at
RF2000v2 single-extruder geometry. Both reports emit identical 5,186 bytes
in P0. The baseline offers no heater-service opportunity during the dump,
giving a 204.8 ms minimum nominal transmission interval after allowing for
the transmit buffers and phase. The later implementation offers 29 service
opportunities, at most 175 output bytes apart in this fixture. Those 175
bytes are 7 ms of nominal wire work. The replay makes no linked elapsed
thermal response claim. See `m3904/result.json` for the source identities.

No hardware was exercised.
