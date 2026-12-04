# Z-scan development checkpoint

## Ownership and workflow

Continue the bed mesh scan, one-point Z scan and shared pressure/contact code
on `update/zscan-clearance-first-fit`, branched from the actual [PR #128
integration commit](https://github.com/Nibbels/Repetier-Firmware/commit/25b5247a677c3649e54c19c59614cefd7b705c80).
Task0032/0039 owns `ai-firmware-review`. Keep qualification evidence on
`archive/ci-evidence`. Hardware testing and flashing require separate
owner approval.

## Integrated clearance-to-fit checkpoint

Canonical [#1875](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47370362981),
Native/CMake/pair [#311](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47370363017)
and Supplemental [#831](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47370363050)
are green on `25b5247a677c3649e54c19c59614cefd7b705c80`. The #1875 linked
replay repeated all 292 fit cases with the same results as #1874.
[Integrated evidence and reproduction](https://github.com/Nibbels/Repetier-Firmware/tree/0549b8503c038947ded5abe0a69b9b455216cca5/zscan/2026-12-04/clearance-first-fit-25b5247a).

- A clean Timer1 idle rearm with TOP at least 3000, zero remainder and no
  pending compare preserves the stationary model under the scoped healthy
  scan assumptions. The temporary TOP write is bounded by 2815 cycles
  from an idle equality on the slowest board, below the 3001-cycle interval.
- The first open condition is time to that clean rearm from the final
  guarded vector. A linked control at the inherited TOP 1000 keeps a
  sticky 1001-cycle continuation at +900-cycle injected entry delay.
  The successful point-scan host fixture reaches the first fit at +515 ms.
  It supplies pressure staging and no linked phase-admission bound.
- The stationary fit recomputes to 1,078,867 elapsed cycles (67.4291875 ms)
  in the worst exact image. Starting at the previous grant's timer
  sample, the fit-entry age and post-fit time to the next successful
  commit share 2,119,853 cycles (132.4908125 ms) of headroom for each
  timer. From the prior OCR write, use 132.4755 ms for Timer3 and
  132.4858125 ms for Timer5. Prove successful grants separately.
  The source replay shows cases in which a thermal pass consumes no
  fresh reservation and leaves both deadlines unchanged.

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

## Next qualification

- Bound short-TOP retirement against the actual returning foreground
  and nested IRQ phases across the clearance pump on the integrated
  images. Carry the proof through the first compare with a clean long TOP.
- Prove normal thermal dispatch, fresh per-channel ADC reservations and
  elapsed time to both successful timer renewals around the first fit.
  Close blockable foreground paths and whole-program stack including
  nesting. Physical fitting and hardware acceptance need separate
  qualification.

[Frozen predecessor and historical comparisons](https://github.com/Nibbels/Repetier-Firmware/blob/9c1a9fda3ab77e1ae2b6ed4e9daaab292cfbd3d6/docs/z-offset/update-checkpoint.md)
· [Archive of the fixed-Z16 predecessor](https://github.com/Nibbels/Repetier-Firmware/tree/399f895a47415b2b0ba4255f51bf0e99e2eb3901/zscan/2026-12-04/microsteps-zscan-38ae06c4)
· [Earlier fully qualified rollback](evidence/scan-integration-bc7f925f.json)
