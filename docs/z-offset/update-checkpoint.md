# Z-scan development checkpoint

## Current ownership and milestone — 2026-12-06

Scan-specific implementation and mathematical investigation are complete for
the selected software design. [PR #133](https://github.com/Nibbels/Repetier-Firmware/pull/133)
was integrated at `79fb4928aa7df01ca796c825f3c03a6b0d4d2692`; the former
production branch `update/zscan-clearance-first-fit` at
`72ecd72aa6961f769008e7bd2d8e948f6bfe55c2` is an ancestor of integration.
No separate production merge or additional scan-specific worker is needed.
Retain the all-point single hinge fit (A); see [mathematics](contact-curve-mathematics.md)
and [A–F evaluation](contact-fit-evaluation-2026-12-05.md).

Task0032/0039 owns the remaining combined timing qualification on
`ai-firmware-review`. The last fully rebound Z-scan reference is
`157251bf1d01988f58a43f5f9a2b301d6e75ff38` (Canonical #1984, Native #420,
Supplemental #940 green). [Handover](https://github.com/Nibbels/Repetier-Firmware/blob/5ecba3d94dad1f81ab62ff3922917ea572eee11f/zscan/2026-12-05/thermal-host-081c0422/README.md),
[stationary/thermal rebind](https://github.com/Nibbels/Repetier-Firmware/blob/5ecba3d94dad1f81ab62ff3922917ea572eee11f/zscan/2026-12-05/thermal-host-081c0422/REBIND-1984.md),
[independent connected evidence](https://github.com/Nibbels/Repetier-Firmware/blob/5ecba3d94dad1f81ab62ff3922917ea572eee11f/zscan/2026-12-05/thermal-host-081c0422/SERVICE-ENTRY-1984.md) and
[shared-service contract](https://github.com/Nibbels/Repetier-Firmware/blob/5ecba3d94dad1f81ab62ff3922917ea572eee11f/zscan/2026-12-05/thermal-host-081c0422/SERVICE-OWNER-INTERFACE.md) preserve
the exact scopes, raw evidence and reproducible methods. The evidence archive
is not a production branch.

- Contact fit, capture-domain arithmetic and stationary Timer/ADC analyses
  are complete within their stated premises.
- The connected reference has 16 independently verified reports, 32 actual
  accepted service visits and 80 positive grants paired. The 28 all-off
  recovery cases and 90 positive grants are independently verified.
- The RF2000 panel ZOS ASCII127 case measured 821682 clocks (51.355125 ms)
  from tick post to accepted service entry against the sufficient requirement
  of 823491 clocks (51.4681875 ms). The 1809-clock observed separation is not
  global spare time. Inclusive M360 dispatch accounts for 683906 clocks;
  this is a finite reference observation, not an actual deadline miss or WCET.
- Remaining: once the production integrations settle, rebind the scan-specific
  fit, stationary ADC/Timer, regular thermal and all-off recovery evidence
  to the final four linked images. Close actual outer service-entry, reservation,
  consumption and completion intervals together with ordinary parser,
  preview, motion/dispatch, TX/IRQ and foreground tails. The ongoing M360/jerk
  changes invalidate any assumption that the earlier report cost still holds;
  inspect the final implementation before choosing additional service boundaries.
  Preserve host ordered scan deferral, panel refusal semantics, exact healthy
  outputs and emergency/terminal priority. Do not relax deadlines or add
  extra thermal authorization owners. See [Task0032](../../coordination/tasks/Task0032.md).
- No hardware testing, physical accuracy claim, flashing or release authorization.
  General joint service and whole-program qualification remain open.

Historical development details, including the previous active checkpoint,
are preserved [at the former main revision](https://github.com/Nibbels/Repetier-Firmware/blob/0afc391aa42777429463150e60e5a7ded05bd1a3/docs/z-offset/update-checkpoint.md).
The unchanged historical context below records selected behavior and earlier
exact-image evidence; it does not qualify the current linked program.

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

See the current ownership and milestone above; older exact-image measurements are historical.

[Frozen predecessor and historical comparisons](https://github.com/Nibbels/Repetier-Firmware/blob/9c1a9fda3ab77e1ae2b6ed4e9daaab292cfbd3d6/docs/z-offset/update-checkpoint.md)
· [Archive of the fixed-Z16 predecessor](https://github.com/Nibbels/Repetier-Firmware/tree/399f895a47415b2b0ba4255f51bf0e99e2eb3901/zscan/2026-12-04/microsteps-zscan-38ae06c4)
· [Earlier fully qualified rollback](evidence/scan-integration-bc7f925f.json)
