# Native AVR platform and build qualification

Task0034's recovery-linked heater/watchdog baseline is integrated ([#102](https://github.com/Nibbels/Repetier-Firmware/pull/102)). The native implementation is part of the combined **Task0032/0039 development integration [#117](https://github.com/Nibbels/Repetier-Firmware/pull/117)**, now merged into `ai-firmware-review`. Task0032/0039 remains the sole production-integration owner; deployment is not authorized. The standalone [#121](https://github.com/Nibbels/Repetier-Firmware/pull/121) experiment is frozen at `8bf7fc80625931597bb6799c714cd63f91f30ca1` (qualified isolated source `e25a217643b93f3d417569eefef96b45b89608aa`); do not merge it separately. The [current rules](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/TASKS.md) and [engineering policy](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/AGENTS.md#3-engineering-and-resource-policy) override the historical sequence in Task0039. The
ATmega2560 application uses GCC 7.3.0 (Atmel 3.6.1, Arduino package revision 7),
16 MHz and the existing verified recovery link, with the reserved application
entry at 0x20000 and the bootloader boundary at 0x3e000.

The native compiler invocation requires the standalone AVR toolchain and the
repository, not Arduino headers, libraries, source or Arduino CLI. Python 3 and
Node are used for the existing linked recovery verification. Supply the original
qualified STK500v2 Mega2560 bootloader HEX as **replay data only**. Its SHA-256
must be 081bd53f385df747b03bdafe7e154c1f72589f490be8138f3c4cc5517c93253b.
The bootloader file is not compiled or linked into the application.

Use an external output directory and a clean source checkout:

```sh
python3 tools/task0039-native-build.py /tmp/rfx-native \
  --avr-bin /path/to/avr-gcc/bin \
  --bootloader /path/to/stk500boot_v2_mega2560.hex
```

All four variants are built by default. Use `--board RF2000v2` for one.
The results include application ELF/HEX/EEP, disassembly, map, dependency
files, compiler commands and the native-input-audit JSON. Only verified final
images go into the board evidence directory; sizing-probe/failure records are
not candidates. The toolchain provenance is recorded in summary.json.

The same implementation is compiled in the Arduino IDE/CLI path, where
Repetier.ino is just the sketch marker and FirmwareMain.cpp owns main().
For the repository's standard checked Arduino route:

```sh
python3 tools/task0003-baseline.py /tmp/rfx-arduino --avr-only
```

The historical flag `RF2000_X44` selects the shared one-hotend RF2000 build. Select X44 Auto or X19 On [on the panel](board-connectors.md#switched-outputs). The build flag reserves no cooler pin.

For CMake use the following command.

```sh
cmake -S Repetier -B /tmp/rfx-cmake -DRF2000v2=ON \
  -DAVR_BIN_DIR=/path/to/avr-gcc/bin \
  -DRFX_BOOTLOADER_HEX=/path/to/stk500boot_v2_mega2560.hex
cmake --build /tmp/rfx-cmake
```

CMake invokes the same native verifier and produces Repetier.hex. Select exactly one of RF1000, RF2000, RF2000v2 or RF2000_X44. Use a fresh build directory rather than a cache from the old SDK-discovery build. The general-purpose `Repetier/configure` and `Repetier/configure.bat` wrappers remain available; they invoke CMake, not a separate firmware build or qualification route.

The former Arduino-CMake SDK-discovery modules and their obsolete IDE instructions, original author/contributor credits and MPL-2.0 notices are preserved in the [pinned historical source tree](https://github.com/Nibbels/Repetier-Firmware/tree/fff85c49e71a8505be1ccd98c28c1bb5dd6a5a6c/Repetier/cmake). They are not inputs to the current build.

No upload target is invoked. The Arduino-compatible application HEX is suitable for the existing upload workflow only after the project's separate qualification and authorization.

The active [native CI](../.github/workflows/task0039-native.yml) provisions the exact compiler package and copies the
bootloader fixture, then removes the Arduino hardware platform before running
the native build. No Arduino command runs during native compilation. The
Arduino-compatible and native binaries may have different LTO partition
layouts; each linked image must pass its own verification.

## Ownership and provenance

The new clock implementation derives 1024 us per overflow from a 16 MHz,
divide-by-64, 8-bit hardware counter. It retains the historical millisecond
fraction and modulo-32-bit time behavior. The historical comparison reference
is ArduinoCore-avr 1.8.6, wiring.c (David A. Mellis, 2005–2006, LGPL-2.1-or-later)
and WMath.cpp (Hernando Barragan, 2004–2006; LGPL-2.1-or-later).
The new source is an implementation of the RF-specific hardware/time contract;
the actual busy loop uses AVR-libc. No Arduino core runtime source file is imported for this clock implementation. Arduino-core link independence does not remove existing source provenance: [UsbSerial.cpp](../Repetier/UsbSerial.cpp) explicitly retains the Wiring HardwareSerial derivation and LGPL-2.1-or-later notice.

Scan point wear spreading is deliberately not general-purpose randomness.
A single 32-bit uptime sample is folded by XOR of its two 16-bit halves;
even bits supply X and odd bits Y. Multiply-high maps each byte to the
requested mesh-index range or the union of allowed integer-millimetre
positions close to measured mesh supports. No PRNG state, seed, libc
random() or modulo division is needed. A repeated timing pattern can
still repeat positions. Do not use this mapping for security or safety
choices.

Pure-offset scans use up to two adjacent interior supports per axis,
with at most 2 mm jitter around each and at most 36 mm between supports.
The persisted format has no measured-versus-copied edge provenance, so
both outer headers are excluded. The allowable hull is intersected with
the current scan margins; if it is empty, the scan fails closed. For an
ordinary 20 mm grid and interior anchor, the envelope is 24 by 24 mm,
with up to 100 distinct integer XY positions (not a continuously sampled
rectangle). Edge/sparse/single-interior grids have fewer positions.
Weighted and seven-point leveling retain their explicit mesh anchors.
No widening past actual measured support neighborhoods to satisfy a
nominal wear-area target. Physical acceptance remains separate.

The pending overflow bit can account for one unserviced hardware overflow,
not multiple coalesced events. A host arithmetic test is not a bound on
interrupt starvation. The actual merged motion, thermal and UART timing
proof must establish that bound; this candidate does not assume it.


## Qualification and distribution boundary

Historical C9–C11 qualify the isolated #121 Arduino/native links, all four CMake invocations and invalid board selection rejection; see the [frozen Task0039 record](https://github.com/Nibbels/Repetier-Firmware/blob/8bf7fc80625931597bb6799c714cd63f91f30ca1/coordination/tasks/Task0039.md). The combined #117 has its own exact-image evidence below. The Arduino IDE uses the same
sketch/main source arrangement; the graphical IDE and physical upload
have not been executed. The native application contains no Arduino-Core
runtime object; the automatically generated empty Arduino wrapper is the
only Arduino header consumer in the Arduino CLI build. Both paths retain
AVR device headers, CRT, libgcc, AVR-libc/libm and device routines. The
bootloader fixture is not a native application link input.

The firmware remains GPL-3.0-or-later under the existing repository file
notices. New scan spread, countdown, clock arithmetic and mathematical
research are original RF-specific implementations or derived from the
project's own prior work. The frozen research FastRoot98 candidate is marked
GPL-3.0-or-later and uses the existing Task0032 Q14 table. No external
library implementation has been copied into it. The retained AVR-libc
components generally carry per-file permissive BSD-style notices;
libgcc is distributed under GCC's applicable GPL and Runtime Library
Exception. Preserve the exact corresponding toolchain-source notices
rather than relicense these components. See
https://gcc.gnu.org/onlinedocs/libstdc++/manual/license.html and
https://www.nongnu.org/avr-libc/user-manual/ for upstream reference;
the pinned distribution and each relevant source file remain authoritative.
The bootloader is separately licensed; replay data is not a claim that
the application incorporates or replaces its source.

Native summary records the hashes of notice files actually present in
the pinned compiler installation, in addition to exact binary, library,
CRT and header dependency hashes. A missing notice-file manifest entry is
not proof that a dependency has no license obligations. Before release
distribution, retain/review the corresponding original source and notices
for the exact toolchain and bootloader fixture as appropriate. This
document is a technical provenance record, not a legal compliance audit.

The standalone root/ASCII experiments and their costs are historical, not additional savings to credit against #117. The combined branch already uses specialized decimal32 parsing and the selected geometry-only upper-bound FastRoot98 normal-float path (see Task0032 S3.97 and the linked decimal32/FastRoot98 replays in the canonical job below). The exact integer energy-root path is a complementary numeric-domain contract, not a second selectable implementation. Keep standard library primitives where needed; evaluate any replacement against actual linked gains and required numerical behavior. The scan-spread description above is retained pending cross-check and transfer to the parallel scan documentation owner; it is not an independent timebase or safety contract. See [scan documentation](z-offset/scans-and-persistence.md).

## Active build and reset contract

- [FirmwareMain.cpp](../Repetier/FirmwareMain.cpp) owns the application entry for every route; [Repetier.ino](../Repetier/Repetier.ino) is the Arduino sketch marker. The standard [canonical builder](../tools/task0003-baseline.py) uses Arduino CLI 1.2.2 / Arduino AVR Boards 1.8.6; [native builder](../tools/task0039-native-build.py) uses the pinned standalone compiler. [CMake](../Repetier/CMakeLists.txt) selects exactly one board (RF1000, RF2000, RF2000v2, RF2000_X44), calls the same native verifier and copies its qualified HEX; no alternative runtime. A plain unguarded Arduino link is not a qualified recovery image (the link guard fails closed). Do not confuse Arduino IDE/sketch compatibility with independent GUI IDE or physical upload qualification.
- The [recovery linker](../tools/task0034/recovery-link.py) fixes the 30-byte recovery entry at byte address 0x20000; the application must not overlap the STK500v2 bootloader at 0x3e000. Both minimum **256-byte** margins are required: low partition end to recovery entry, and application end to bootloader start. Use the actual linked layout; padding is not useful code or SRAM. Never trade away either margin or required recovery path to fit a candidate. The [bootloader replay](../tools/task0034/boot-recovery-replay.cjs) verifies the pinned bootloader/application interaction, not a replacement bootloader or physical reset test.
- [HAL.cpp](../Repetier/HAL.cpp) owns early reset-cause capture, timed WDT disable and recovery entry; cold main masks inherited timer IRQs, disconnects compare outputs, clears flags, starts Timer0 normal /64 with overflow only and leaves USART0 disconnected until cold UsbSerial initialization. This assumes the qualified reset peripheral domain and pinned bootloader/CRT, not arbitrary inherited MMIO state or hardware faults.
- [AvrClock.cpp](../Repetier/AvrClock.cpp) owns Timer0 OVF and uptime, preserving modulo-32-bit time. Timer0 COMPA serves physical E/Advance and COMPB heater PWM/ADC; the corresponding owners may update only their own compare/mask/flag bits. A pending TOV0 accounts for at most one overflow. A strict same-image wrap-to-ack bound **< 16384 CPU cycles** is required; arithmetic replay and an isolated ISR body count do not close this gate. See [heater safety](heater-safety.md), [motion timing](motion-timing.md) and [UART](firmware-worker-reference.md#panel-print-accounting-and-serial-input).
- Task0038 is serialized after qualified #117 integration; any new compiler/flags require requalification of link, startup, memory, timing and safety. Task0036 remains mandatory global mask/latency closure after the selected compiler and any owner-activated Task0040. No hardware experiments or release authorization from this document.

## Exact combined candidate evidence (2026-12-01)

Source head [0de751f](https://github.com/Nibbels/Repetier-Firmware/commit/0de751f0306641cda1c820610321baf083654e87); tested merge [bd5f749](https://github.com/Nibbels/Repetier-Firmware/commit/bd5f749dccc6f6dd963bd83bc7bf7c07e74fb2dc) has actual parents 42a6efa52074c4b36c2e886d8e1dc68a3de38f76 and 0de751f0306641cda1c820610321baf083654e87. The live rule head is [2e89bbc](https://github.com/Nibbels/Repetier-Firmware/commit/2e89bbc5c441c4a0d6607700163421483e37b5bf); the [intervening target delta](https://github.com/Nibbels/Repetier-Firmware/compare/42a6efa52074c4b36c2e886d8e1dc68a3de38f76...2e89bbc5c441c4a0d6607700163421483e37b5bf) is AGENTS/coordination only. The [head-to-tested-merge delta](https://github.com/Nibbels/Repetier-Firmware/compare/0de751f0306641cda1c820610321baf083654e87...bd5f749dccc6f6dd963bd83bc7bf7c07e74fb2dc) is coordination only. Evidence is not a build of 2e89bbc itself.

Initial documentation source refresh: [fb70946](https://github.com/Nibbels/Repetier-Firmware/commit/fb70946e88f69c29ac41ab31d935e3f6e3f46393) differs from 0de751f only in `tools/task0032/advance_chain_linked.py` ([diff](https://github.com/Nibbels/Repetier-Firmware/compare/0de751f0306641cda1c820610321baf083654e87...fb70946e88f69c29ac41ab31d935e3f6e3f46393)). It adds finite-window trace measurements and modeled DigitFlow scale changes, explicitly not a release proof. The new merge candidate [6f63d7b](https://github.com/Nibbels/Repetier-Firmware/commit/6f63d7b0846ecda94ae2a97cbcda232e14981b7b) has parents 2e89bbc and fb70946; canonical [run 46673011690](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46673011690) and native [run 46673011750](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46673011750) subsequently passed. The later head `77567db` changes no firmware or native build source; its canonical/native/supplemental jobs passed on exact merge `4a835561237ecfac21a04cbe7f65e5f00ebaba92`. See [CI follow-up](../coordination/audits/task0032-ci-inventory-20261201.md#follow-up--1683-119-639) for the executed scope and outstanding archive verification. Firmware/build sources and the subject of these docs are unchanged; retain the exact older tested-merge identity for all numerical evidence.

| Route | Run / job | Result and archive |
|---|---|---|
| Canonical Arduino | [#1679](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46661857491) / [142693278653](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46661857491/job/142693278653) | Four builds, host tests, linked diagnostics and production replays passed; [15494803762](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46661857491/artifacts/15494803762) |
| Native / CMake / linked pair | [#115](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46661857474) / [142693278039](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46661857474/job/142693278039) | Four native and four CMake builds, exact linked comparison passed; zero Arduino core extracted members on all four; [15496326580](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46661857474/artifacts/15496326580) |
| Supplemental | [#635](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46661857516) | Archived cost and compare-phase clock jobs passed; other jobs skipped, not new passes. |

Canonical and native logs report the same resource/layout totals (not necessarily identical ELF bytes):

| Board | Linked flash B | Probe flash B (unpadded) | Low-side padding B | Boot-side gap B (0x3e000 minus linked flash) | Static SRAM B |
|---|---:|---:|---:|---:|---:|
| RF1000 | 246758 | 243672 | 3086 | 7194 | 5779 |
| RF2000 | 251638 | 250140 | 1498 | 2314 | 5743 |
| RF2000v2 | 251634 | 250144 | 1490 | 2318 | 5861 |
| RF2000-X44 | 249384 | 246070 | 3314 | 4568 | 5758 |

Both reserves pass for these images. Static SRAM includes noinit; remaining SRAM before stack is not stack headroom. The archives contain the actual ELF/map/HEX, dependency/provenance and audit reports; reported archive digests are canonical SHA256 `6d10449d46402c90928e1a7fb8a5971ba4d4188c559cf02ea0368818fd0ae733` and native SHA256 `3e26fbc8ac8bc7f5db6f8f876709d73e0231cccfdafe0e12c77960aaac749d56`. This documentation review checked job logs and artifact metadata, not an independent download/rehash of archive members. A73 reports `releaseProof: false`; joint service, global response and final stack qualification remain open. No inference of physical safety from passing software checks.

[Previous native document (immutable)](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/docs/native-avr.md) preserves the isolated candidate wording, C9–C11 scope, experimental status and original build examples. The [Task0039 history](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/coordination/tasks/Task0039.md) records exact historical evidence and numeric/scan experiments; [Task0032](https://github.com/Nibbels/Repetier-Firmware/blob/0de751f0306641cda1c820610321baf083654e87/coordination/tasks/Task0032.md) owns remaining combined gates.
