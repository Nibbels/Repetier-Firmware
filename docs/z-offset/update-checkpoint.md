# Z-scan development checkpoint

## Ownership and workflow

Continue the bed mesh scan, one-point Z scan and shared pressure/contact code
on `update/zscan-clearance-first-fit`, branched from the actual [PR #128
integration commit](https://github.com/Nibbels/Repetier-Firmware/commit/25b5247a677c3649e54c19c59614cefd7b705c80).
Task0032/0039 owns `ai-firmware-review`. Keep qualification evidence on
`archive/ci-evidence`. Hardware testing and flashing require separate
owner approval.

## Active follow-up

[PR #133](https://github.com/Nibbels/Repetier-Firmware/pull/133) refreshes
scan geometry from live calibration and preserves pressure averaging before
the first scan. It removes unused grid and scan state and the redundant
raw-grid extrema calculation. The first fit reuses the affine regression's
centered force samples to calculate the constant-model loss.

The pre-sync tested merge `9c06479511cd13449fba4b359ba7808600c7a7cd`
passed [Canonical #1878](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47385796668),
[Native/CMake/pair #314](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47385796620)
and [Supplemental #834](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47385796623).
The four exact native builds save 358–366 B of raw Flash and 17 B of global
SRAM each relative to `943a7625`. All 292 linked fit cases preserve the
results and phase sequence. The first numeric setup bound is 364,518 own
cycles, down from 490,494. The maximum over all advances is 373,424 own
cycles. The direct foreground fit stack is bounded at 273 B before
interrupt nesting.
[Pre-sync resources, fit, transition and thermal evidence](https://github.com/Nibbels/Repetier-Firmware/tree/6964d83c3b29d8cde3d162e96fb970ac22b53113/zscan/2026-12-04/optimizer-pr133/native-preflight).

On the healthy scan path, the final counted Z pulse leaves TOP ≥ 3200
before settled validation. The validation and the possible idle carry
take Timer1 to its normal idle schedule before the first eligible clearance
sample under the linked response and ownership premises.
The RF2000v2 full-clearance thermal replay consumes three eligible
conversions and renews Timer3 and Timer5 across the first fit. Each
successful grant-to-grant interval is about 102 ms in this case.

The branch incorporates `3ad81bd882bd82740c5161e6fe2ee7cb18bc4041`
from `ai-firmware-review`. Task0032/0039 owns the integration target.

On Canonical #1883 at `73423f51`, a naturally due RF2000v2 LCD redraw
blocked the next thermal grant until about 44 ms after fit return in both
scan owners. While a scan is active, the normal renderer now services an
actual pending thermal tick between completed rows. It returns to the
emergency renderer on a terminal result. The local RF2000v2 Native Recovery
candidate renews after about 14 ms and displays all four rows. The thermal
pass still owns ADC reservation, regulation, and watchdog progress.

The #1883 linked stack bound through both scan owners is 1,274 B including
nested IRQs, leaving at least 799 B during the numerical fit on RF2000v2.
The broader contextual stack, IRQ and foreground bounds require the new
linked image for the renderer change. [Post-fit, ADC and stack evidence](https://github.com/Nibbels/Repetier-Firmware/tree/557ddc189f167dbdfaf66e8802850a93f44efb7b/zscan/2026-12-04/optimizer-pr133/sync-73423f51/post-fit-service).

The shared Z-offset entry requires EEPROM confirmation before starting
from the panel or M3900. The panel action requests normal cancellation
regardless of how the scan started. The admission replay checks 100 service
visits per rejected route with a valid mesh.
The [previous witness](https://github.com/Nibbels/Repetier-Firmware/blob/2722a51a8/task0032/2026-12-04/state-ownership-audit-b168c1a5/witness/scan_admission.py)
recorded 99 refused homing attempts and a disabled E motor after a panel start.
The host-started scan advances in the ordinary command loop and holds queued
commands in order until it ends. M3900 always requests a start when dispatched.
The serial replay checks adjacent and interleaved commands with the real
parser and command loop.

At tested merge `7c6532541560c493e7c4300816da1765b0c649e6`, the
[Native/CMake/pair #344](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47444360660)
and [Supplemental #864](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47444360673)
checks passed. [Canonical #1908](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47444360667)
hit the same ADS1100 received-byte assumption as integration #1907. The
integration update above adds the linked witness for the unused status byte.

## Current behavior

- The panel has one full **Scan Bed Mesh** action. It runs one acquisition
  at the operator's temperatures and checks force again before saving to the
  selected slot. On a dual-tool machine, select the T0 reference nozzle first.
- The full scan and one-point scan suspend compensation on entry and
  drain prior output. The slow second switch contact sets the scan's motor
  and nominal Z zero. The first Z move is its counted clearance lift. A
  wrong reference, residual correction or lost contact aborts the approach.
- Both scans share drift admission, a fresh local pressure zero, a single
  compression/unloading trace, a cooperative contact fit and physical
  clearance before publication. ADS1100 stays at 8 SPS/PGA1. Scan XY
  requests stay capped at 40 mm/s and 500 mm/s² per axis.
- A successful scan persists its change before announcing success.
  `M3902 Z0` transfers manual Z to the mesh and can copy it to a destination.
  `M3009 S-1` selects Off and retains all nine slots. The historical M3013
  report that could overwrite the scan grid has been replaced by M3904,
  which rechecks scan admission and can report another slot in place.
- Z uses 16 physical microsteps on every board. XY and E offer 16, 32 and 64.
  Turning the encoder past the current limit preserves motor state, homing
  and active mesh. Slots with an older external mesh layout require a new
  full scan to store format 9.

[Scan and storage semantics](scans-and-persistence.md#what-changes-a-mesh-or-a-slot)
· [Fit implementation](beta-scan-implementation.md)
· [Cooperative fit service](beta-fit-service.md)
· [Pressure service](beta-pressure-service.md)
· [First-layer accuracy budget](first-layer-accuracy-budget.md)

## Mesh persistence baseline

Source `9c1a9fda3ab77e1ae2b6ed4e9daaab292cfbd3d6`, target
`236a7e21a66b5ec96d0d29c254c1f22268b6a93b`, tested merge
`1787b2b00b892a31e033f456e20471ee5d7d7975` and firmware tree
`5ac07d3088ec3d67b787ca93cb700720a5b5ad98`.

[Canonical #1870](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47342944465),
[Native/CMake/pair #306](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47342944597)
and [Supplemental #826](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47342944279)
passed. Canonical retained 116 host reports. The native run passed actual CMake
builds for all four boards and the exact canonical/native comparison.

| Board | Raw Flash (B) | Global SRAM (B) | Internal reserve (B) | Gap to bootloader (B) |
| --- | ---: | ---: | ---: | ---: |
| RF1000 | 246624 | 6050 | 256 | 7072 |
| RF2000 | 253278 | 6018 | 256 | 418 |
| RF2000v2 | 253282 | 6136 | 256 | 414 |
| RF2000-X44 | 249152 | 6033 | 256 | 4544 |

All 73 fit cases per board matched the independent reference outcomes on
the four canonical ELFs (292 total). The largest observed slice took
100,224 cycles (6.264 ms at 16 MHz). The largest numerical stack reached
124 B including the entry return. The [exact-image evidence](https://github.com/Nibbels/Repetier-Firmware/tree/b601796cbefc1e30e3eff7c33d60e1141ef07ec5/zscan/2026-12-04/mesh-persistence-9c1a9fda)
contains the ELF/HEX pairs, replay ABI and outputs, and the linked frame
inventory for all boards.

The exact linked numerical bound is 490,494 own cycles (30.656 ms at
16 MHz) per advance under the valid capture and finite soft-float
contracts. The normal main-to-fit path bounds stack at 264 B before
interrupts, including its 127 B arithmetic call graph.

On the same images, a stationary fit slice with an already ordered
COMPB schedule, idle Timer1 and physical E inhibited has an elapsed bound
of 67.430 ms on the slowest board under the recorded IRQ assumptions.
The COMPB rearm write takes at most 1,734 cycles from flag visibility,
and the full handler completes by 3,969 cycles against the 4,032-cycle
deadline. UART RX may saturate; the TX ring can only drain its initial
contents during this numerical call. [Service analysis](https://github.com/Nibbels/Repetier-Firmware/tree/2cf67b9bca417f9c39b9f0fab0e992d4d03aeb53/zscan/2026-12-04/stationary-fit-service-9c1a9fda)

## Active-grid reporting

Commit `82bc9a4e900aa804575f0efc46e34491284ecf1f` adds an existing thermal
service call at each M3904 RAM-grid row boundary. The 25×29 RF2000v2 P0 report
replay emits the same 5,186 bytes throughout. Previously the dump offered
zero service calls, with a 204.8 ms minimum nominal transmission interval
after buffering. With the change it calls the existing thermal service 29
times. A latched fault stops the report. The timing statement
applies to the reproduced wire burden.

[Canonical #1871](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47350089990),
[Native/CMake/pair #307](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47350090012)
and [Supplemental #827](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47350089992)
passed for merge `fe2515613c5afb22e7752d1dff7460df5fd69812` on target
`236a7e21`. Another 292 replays on the four exact #1871 ELFs matched the
reference and the earlier numerical outcomes. The largest observed slice
and numerical stack remained 100,224 cycles and 124 B. The [archive](https://github.com/Nibbels/Repetier-Firmware/tree/719ab0ac497b8bf5efc9661781c8996c01a32609/zscan/2026-12-04/m3904-report-82bc9a4e)
retains the new ELF/HEX pairs, replay ABI and outputs, and native comparison.

| Board | Raw Flash change (B) | Gap to bootloader (B) |
| --- | ---: | ---: |
| RF1000 | +24 | 7048 |
| RF2000 | +14 | 404 |
| RF2000v2 | +14 | 400 |
| RF2000-X44 | +4 | 4540 |

Each board has 256 B of internal recovery reserve and the global SRAM
total in the baseline table. The stationary response bounds above cite
the exact older images.

## Homing and compensation activation

`Printer::homeAxis` drains admitted output, rechecks whether another scan
owns motion, suspends compensation, and reports reference success. Panel
homing and G28 share `homeAxesAndEnableCompensation`. It calls the existing
activation guard only after reference success. Activation accepts a partial
home that restores the last missing reference, uses the selected RAM mesh
and leaves Mesh Off with a zero geometric contribution. The scan calls
the reference operation directly. First lift still requires the verified
switch contact, zero reference ledgers and cleared correction.

Local host replays cover a foreign scan appearing during the drain, a
failed reference, partial homing with and without the last reference,
normal G28 and panel dispatch, scan retries and a refused first lift.
The local pinned Native Recovery build of `db201b3e` adds 76 raw Flash
bytes per board. Global SRAM is 6050/6018/6136/6033 B in RF1000, RF2000,
RF2000v2 and X44 order. The bootloader gaps are 6972/328/324/4462 B,
with internal recovery padding of 256/256/256/258 B. The
[PR checks](https://github.com/Nibbels/Repetier-Firmware/pull/128/checks)
qualify and measure the hosted images.

## Remaining qualification

Rebind the display, fit, transition and stack witnesses to the exact
combined PR. The M117 and M360 cases establish measured caller delays for
selected serial and ADC phases. A general bound still needs a loss-free
host admission envelope and a fresh ADC reservation across consecutive
thermal passes under the allowed foreground workload. Whole-program
release and physical scan acceptance remain open.

[Frozen predecessor and historical comparisons](https://github.com/Nibbels/Repetier-Firmware/blob/9c1a9fda3ab77e1ae2b6ed4e9daaab292cfbd3d6/docs/z-offset/update-checkpoint.md)
· [Archive of the fixed-Z16 predecessor](https://github.com/Nibbels/Repetier-Firmware/tree/399f895a47415b2b0ba4255f51bf0e99e2eb3901/zscan/2026-12-04/microsteps-zscan-38ae06c4)
· [Earlier fully qualified rollback](evidence/scan-integration-bc7f925f.json)
