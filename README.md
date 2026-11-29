[<img src="us.png" height="30">](README.md)
[<img src="de.png" height="30">](README.de_DE.md)

# RFx000 Community Mod — experimental firmware review

> [!CAUTION]
> **DEVELOPMENT BRANCH — DO NOT FLASH OR USE ON A PRINTER.**
>
> `ai-firmware-review` is an ongoing, AI-assisted engineering and refactoring project, **not a firmware release or a public test version**. Even successful builds and green automated tests do not constitute permission to install or operate this firmware. Real printer operation and physical safety validation have not been completed. An incorrect firmware can cause uncontrolled movement, overheating, fire or equipment damage.
>
> The internal EEPROM format has changed. Existing settings are not automatically migrated to the new format; this is not a drop-in update. Do not use the generated CI artifacts as firmware downloads.

This project continues the unofficial RF1000/RF2000 Community Mod based on Repetier-Firmware and the work of mhier, Nibbels, Wessix, StarTony and other contributors. It is not endorsed or supported by the original manufacturer.

The target hardware is the ATmega2560 in the RF1000, RF2000 and RF2000v2, including the RF2000-X44 retrofit configuration. Print jobs are streamed over USB. The aim is to preserve useful printer-specific functions while making the firmware simpler, more deterministic, more resource-efficient and easier to verify.

## Development status

**Updated: 2026-11-29.** This is a living overview, not a release changelog. Changes already integrated into this branch are distinguished from work in separate pull requests.

### Already integrated

| Area | Changes and intended benefit |
|---|---|
| Firmware architecture | Split historically large modules into focused responsibilities for motion, temperature control, settings, G-code input, display, bed matrix, sensors and board-specific hardware. Reduce duplicated state and make ownership easier to audit. |
| Heater and watchdog safety | Time-limited heater authorization, thermal-progress supervision, terminal fault handling, bounded output shutdown and watchdog/recovery handling. Better separation of fault causes and normal operation. |
| Settings and persistence | New zoned internal EEPROM format with integrity checks and validation; restrict host settings writes to supported typed fields. Remove the obsolete raw settings layout. Add persistent fault/event logging. |
| AVR resource use | Compact motion data, move suitable immutable data to Flash, reduce redundant SRAM state and temporary objects, eliminate unnecessary dynamic allocation, and optimize selected arithmetic and register operations. |
| Motion and communication groundwork | More explicit motion/queue ownership, Z-position accounting, guarded movements, driver access and bounded serial processing. Further real-time optimization is still in progress. |
| User interface and calibration | Four-row LCD rendering for RF1000 (16×4) and RF2000-family (20×4), simplified menus, preheat profiles, temperature sensor/settings handling and PID/autotune cleanup. |
| Feature cleanup | Remove SD printing, milling, obsolete optional features, lifetime usage counters and the legacy M3029 remote-panel interface. Keep USB printing, local panel operation and supported board outputs. |
| Build and verification | Reproducible four-variant AVR builds, recovery-link layout, functional host replays, linked instruction analysis, resource/stack inventories and fault-injection tests. Retire obsolete Visual Micro and Doxygen integration. |

The printer-specific capabilities remain important: SenseOffset, DMS-based Z/flow compensation, bed matrix and Z-offset scanning, ECMP, Advance, WobbleFix, adaptive start-line functionality and the existing local-panel workflows are intended to be preserved. The configured physical microsteps, printer geometry and matrix resolution are not reduced to obtain performance gains.

### Selected measured results

The integrated [heater-safety work (Task0034)](coordination/tasks/Task0034.md) passed its scoped software integration gate in [PR #102](https://github.com/Nibbels/Repetier-Firmware/pull/102). The exact four-image evidence in [CI #1327](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46185453819) includes:

| Board | Static SRAM | Remaining SRAM after analyzed foreground/IRQ stack envelope | Lease compare expiry to all heater GPIO low |
|---|---:|---:|---:|
| RF1000 | 5973 B | 516 B | 1.407 ms |
| RF2000 | 5941 B | 588 B | 1.458 ms |
| RF2000v2 | 6059 B | 470 B | 1.458 ms |
| RF2000-X44 | 5952 B | 581 B | 1.421 ms |

These are software-analysis bounds for the reviewed images under the stated clock, execution, memory, peripheral and hardware assumptions. They are **not measured heater-power cutoff times**. The lease-expiry response is not the time from loss of thermal progress: the latter has a separate conservative bound of approximately 401.46 ms from the last progress renewal under the reviewed contract. A failed power stage, incorrect wiring or arbitrary hardware corruption is not covered. The remaining SRAM is an analyzed reserve, not unrestricted free allocation space. Later executable changes require fresh evidence.

### In progress — not yet integrated

| Task | Objective |
|---|---|
| [Task0032 / PR #117](https://github.com/Nibbels/Repetier-Firmware/pull/117) | Optimize the print core, UART and planner/executor interaction; unify physical step ownership, improve Advance service and derive automatic quality-first step grouping and speed admission from actual CPU costs. Separate physical pulse grouping from logical profile updates. Preserve physical microsteps and the 24-slot motion queue. The final automatic scheduler and full combined qualification are still open. |
| [Task0039 / PR #121](https://github.com/Nibbels/Repetier-Firmware/pull/121) | Own the remaining Arduino services: startup, GPIO, timebase and delays. The isolated candidate has demonstrated native AVR builds and Arduino-compatible builds without linked Arduino-core members. Investigate application-specific mathematical simplifications and library costs. Production integration follows Task0032; isolated results are not part of this branch yet. |
| [Task0038](coordination/tasks/Task0038.md) | Compare newer AVR compilers and optimization settings after the preceding work is integrated, selecting only a demonstrably better qualified configuration. |
| [Task0036](coordination/tasks/Task0036.md) | Final whole-firmware analysis of interrupt masking, service deadlines, stack, SRAM and safety on the selected integrated toolchain. |

Production integration order: Task0032 → Task0039 → Task0038 → Task0036 → independent final review. Physical printer acceptance and explicit release authorization remain separate requirements.

## Build and verification

The canonical [GitHub Actions firmware checks](https://github.com/Nibbels/Repetier-Firmware/actions/workflows/firmware-check.yml) currently use Arduino CLI 1.2.2, AVR Boards 1.8.6 and AVR-GCC 7.3.0. All four variants are built with the verified recovery-link layout. The Arduino sketch and CMake sources remain available, but an ordinary Arduino IDE link without the recovery script is not a supported qualification build.

CI archives contain technical evidence (ELF, HEX, map, disassembly, resource and replay results), not released firmware packages. Artifacts expire after seven days. The source revision and exact image hashes are recorded in the corresponding task documentation. Successful CI is necessary but not sufficient for release.

## Documentation and history

- [Documentation index](docs/README.md)
- [Development roadmap](docs/development-roadmap.md) and [task coordination](coordination/TASKS.md)
- [Heater safety and watchdog](docs/heater-safety.md)
- [Motion timing](docs/motion-timing.md) and [first-layer control](docs/first-layer-control/README.md)
- [Board connectors and retrofit variants](docs/board-connectors.md)
- [Engineering and contribution guidance](AGENTS.md)

The [previous English README](https://github.com/Nibbels/Repetier-Firmware/blob/4395454e328f780531624d73373a21aa2ff81b1f/README.md) preserves the historical feature descriptions, contributor credits, forum links and G-code examples. They describe earlier firmware versions and **must not be treated as operating or upgrade instructions for this branch**.

Historical community information: [Community Mod wiki](http://www.rf1000.de/wiki/index.php/Kategorie:CommunityMod_Firmware), [upstream repository](https://github.com/RF1000/Repetier-Firmware), [community_development history](https://github.com/Nibbels/Repetier-Firmware/tree/community_development).

This overview will be updated at significant integration milestones. Detailed test results and limitations remain in the task records.
