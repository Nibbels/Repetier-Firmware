[<img src="us.png" height="30">](README.md)
[<img src="de.png" height="30">](README.de_DE.md)

# RFx000 Community Mod — experimental firmware review

> [!CAUTION]
> **DEVELOPMENT BRANCH — DO NOT FLASH OR USE ON A PRINTER.**
>
> `ai-firmware-review` is an ongoing, AI-assisted engineering and refactoring project, **not a firmware release or a public test version**. Even successful builds and green automated tests do not constitute permission to install or operate this firmware. Real printer operation and physical safety validation have not been completed. An incorrect firmware can cause uncontrolled movement, overheating, fire or equipment damage.
>
> **No legacy settings or bed-mesh migration is promised or required.** The EEPROM layout is being redesigned. A future authorized installation must begin with fresh commissioning, settings and calibration, including new bed-mesh scans. Do not restore legacy EEPROM images or treat this branch as a drop-in update. Do not use generated CI artifacts as firmware downloads.

This project continues the unofficial RF1000/RF2000 Community Mod based on Repetier-Firmware and the work of mhier, Nibbels, Wessix, StarTony and other contributors. It is not endorsed or supported by the original manufacturer.

The target hardware is the ATmega2560 in the RF1000, RF2000 and RF2000v2, including the RF2000-X44 retrofit configuration. Print jobs are streamed over USB. The aim is to preserve useful printer-specific functions while making the firmware simpler, more deterministic, more resource-efficient and easier to verify.

## Development status

**Updated: 2026-12-07.** This is a milestone overview, not a release changelog or a promise of hardware compatibility with every retrofit. [PR #117](https://github.com/Nibbels/Repetier-Firmware/pull/117) is merged as a development checkpoint. Further integration takes place on `ai-firmware-review`; the [current Task0032/0039 checkpoint](coordination/tasks/Task0032.md) records exact qualification evidence and outstanding work.

### Already integrated

| Area | Changes and intended benefit |
|---|---|
| Firmware architecture | Focused owners for motion, extrusion, print lifecycle, temperature, settings, G-code input, display, bed mesh, DMS acquisition and board-specific hardware. Typed GPIO definitions preserve supported board and retrofit roles. |
| Heater and watchdog safety | Time-limited heater authorization, thermal-progress supervision, terminal fault handling and watchdog/recovery handling. On a healthy serial connection a complete, valid M112 takes priority over ordinary buffered work; the manual reset path cuts heaters and motor outputs before the watchdog reboot. Final joint-service and physical safety validation remain open. |
| Settings and persistence | Zoned internal EEPROM records with integrity checks, validation, explicit settings recovery and typed host field access. Persistent fault/event logging. Legacy raw settings storage is retired. |
| Print core and AVR resources | Shared Timer1 execution for queued, direct, guarded and compensation movements; compact prepared step profiles, a single physical E-output owner and explicit pressure-advance accounting. The 24 planned-move slots remain available; their storage fell from 93 to 65 bytes per slot. Optimize arithmetic, SRAM and Flash without a second legacy executor. |
| USB communication | Fixed 250000 baud, 8N1, supported ASCII and Repetier Binary V1/V2 framing, loss-aware admission, ACK/resend handling and emergency priority. Binary V2 is the intended efficient print-host mode. |
| User interface and calibration | Four-row LCDs: RF1000 16×4, RF2000 family 20×4. Simplified menus, panel jog, PID/autotune and calibration handling. Full bed-mesh scan and one-point Z-offset scan share a guarded DMS contact probe with stability checks, a local zero reference and a fitted contact mark. The selected beta design is integrated; physical repeatability remains unverified. |
| First-layer controls | Retained SenseOffset, Digit-Z/Digit Flow, bed compensation with ECMP, Advance, WobbleFix, adaptive M3912 start line and the local manual Z-offset workflow. See the [first-layer overview](docs/first-layer-control/README.md) and [Z-offset subsystem](docs/z-offset/README.md). |
| Feature cleanup | Retired SD printing, milling, automatic filament programs M3913/M3914, lifetime usage counters, M3029 remote panel and other obsolete optional paths. USB printing, local panel operation and supported board outputs remain. |
| Build and verification | Native AVR runtime integrated without an Arduino-core runtime dependency; the Arduino-compatible build and CMake remain supported development paths. Four recovery-linked AVR variants, host and linked-image replays, resource/stack inventories, IRQ analysis and fault-injection tests. Obsolete Visual Micro and Doxygen integration retired. |

### Selected measured results

The integrated [heater-safety work (Task0034)](coordination/tasks/Task0034.md) passed its scoped software integration gate in [PR #102](https://github.com/Nibbels/Repetier-Firmware/pull/102). The [earlier four-image safety evidence](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46185453819) remains a historical reference, not a timing or stack bound for today's executable. Analytical heater-lease response bounds are not measured physical power cutoff times; failed power stages, incorrect wiring and arbitrary hardware corruption are outside those software proofs.

The integrated source [`de80815c`](https://github.com/Nibbels/Repetier-Firmware/commit/de80815c96e8b89b6cc91631461bfdecc63a5c13) passed the canonical four-image build and linked replays in [CI #2497](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47879215954). Its actual linked resource totals are:

| Board | Flash used | Static SRAM | SRAM remaining before stack |
|---|---:|---:|---:|
| RF1000 | 219,568 B | 4,275 B | 3,917 B |
| RF2000 | 226,576 B | 4,385 B | 3,807 B |
| RF2000v2 | 226,566 B | 4,405 B | 3,787 B |
| RF2000-X44 | 222,182 B | 4,280 B | 3,912 B |

These numbers are for that exact recovery-linked build, including its layout padding. The remaining SRAM is **before** foreground and interrupt stack use, not a certified free allocation budget. The preceding fully qualified development checkpoint is [`34987aea`](https://github.com/Nibbels/Repetier-Firmware/commit/34987aea5e4e0441968287a67cd5dbbeb1f3aab8), with [canonical](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47868797571), [native/CMake/pair](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47868797533) and [supplemental](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47868797869) checks passed. The complete exact-push qualification of the newer checkpoint is tracked in Task0032; the resource table does not imply full qualification.

### In progress

- Complete the print-core and UART qualification, including joint motion, extrusion, ADC/DMS, thermal service, interrupt and foreground timing. The target is sustained 20,000 received bytes/s in representative printing at 250000 baud; this is **a target, not a guaranteed throughput**. Automatic step grouping and the numerical operating envelope remain subject to the actual linked service proofs.
- Finish the [normalized bed-mesh/profile storage candidate (#176)](https://github.com/Nibbels/Repetier-Firmware/pull/176), including live Z-offset persistence and its UART, motion and heater-service checks. The new profile format is not yet integrated. The [commissioning decision](https://github.com/Nibbels/Repetier-Firmware/pull/176#issuecomment-7491332008) explicitly rejects legacy mesh migration.
- Close the existing [cleanup tasks](coordination/CLEANUP_TASKS.md), including the outstanding [mechanical emergency heater-cut correction (#231)](https://github.com/Nibbels/Repetier-Firmware/pull/231) and the distinction between machine inactivity and host communication. Individually qualified candidates are not necessarily qualified on the combined image.
- Continue the [separate first-layer research (Task0043)](coordination/tasks/Task0043.md) on DMS observation, adaptive SenseOffset and priming. Research proposals are not production features. The compiler comparison, final whole-image IRQ/stack/safety audit and separate physical printer acceptance remain outstanding.

## Build and verification

The canonical [GitHub Actions firmware checks](https://github.com/Nibbels/Repetier-Firmware/actions/workflows/firmware-check.yml) use Arduino CLI 1.2.2, AVR Boards 1.8.6 and AVR-GCC 7.3.0. All four variants use the verified recovery-link layout. The [native AVR and CMake instructions](docs/native-avr.md) describe the alternative build using the same recovery verifier; [native CI](.github/workflows/task0039-native.yml) also checks the exact canonical/native image pair. An ordinary Arduino IDE link without the recovery script is not a supported qualification build.

CI archives contain technical evidence (ELF, HEX, map, disassembly, resource and replay results), not released firmware packages. Standard firmware artifacts expire after seven days; selected evidence is preserved in [archive/ci-evidence](https://github.com/Nibbels/Repetier-Firmware/tree/archive/ci-evidence). Exact source and image identities, assumptions and remaining gates are documented in the task records. Successful CI is necessary but not sufficient for release.

## Documentation and history

- [Documentation index](docs/README.md)
- [G-code implementation guide](docs/gcodes.md) (engineering reference; a complete command reference is still outstanding)
- [Development roadmap](docs/development-roadmap.md) and [task coordination](coordination/TASKS.md)
- [Heater safety and watchdog](docs/heater-safety.md)
- [Motion timing](docs/motion-timing.md) and [first-layer control](docs/first-layer-control/README.md)
- [Board connectors and retrofit variants](docs/board-connectors.md)
- [Engineering and contribution guidance](AGENTS.md)

The [previous English README](https://github.com/Nibbels/Repetier-Firmware/blob/4395454e328f780531624d73373a21aa2ff81b1f/README.md) preserves the historical feature descriptions, contributor credits, forum links and G-code examples. They describe earlier firmware versions and **must not be treated as operating or upgrade instructions for this branch**.

The former Community Mod wiki is no longer available. Its historical URL remains in Git history. Before the first release, complete a self-contained, source-verified G-code reference in this repository for the final supported firmware, including the RF-specific commands, parameters and restrictions.

Historical community sources: [upstream repository](https://github.com/RF1000/Repetier-Firmware), [community_development history](https://github.com/Nibbels/Repetier-Firmware/tree/community_development).

This overview will be updated at significant integration milestones. Detailed test results and limitations remain in the task records.
