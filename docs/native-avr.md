# Native AVR candidate (Task0039)

This is a candidate build path, not production or flash authorization. The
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

For CMake (same board flags as before, plus RF2000_X44):

```sh
cmake -S Repetier -B /tmp/rfx-cmake -DRF2000v2=ON \
  -DAVR_BIN_DIR=/path/to/avr-gcc/bin \
  -DRFX_BOOTLOADER_HEX=/path/to/stk500boot_v2_mega2560.hex
cmake --build /tmp/rfx-cmake
```

CMake invokes the same native verifier and produces Repetier.hex, rather than
using the old Arduino SDK discovery module. No upload target is invoked. The
Arduino-compatible application HEX is suitable for the existing upload
workflow only after the project's separate qualification and authorization.

The candidate CI provisions the exact compiler package and copies the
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
the actual busy loop uses AVR-libc. No Arduino source file is vendored.

Scan point wear spreading is deliberately not general-purpose randomness.
A single 32-bit uptime sample is folded by XOR of its two 16-bit halves;
even bits supply X and odd bits Y. Multiply-high maps each byte to the
requested matrix-index range or the union of allowed integer-millimetre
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
Weighted and seven-point leveling retain their explicit matrix anchors.
No widening past actual measured support neighborhoods to satisfy a
nominal wear-area target. Physical acceptance remains separate.

The pending overflow bit can account for one unserviced hardware overflow,
not multiple coalesced events. A host arithmetic test is not a bound on
interrupt starvation. The actual merged motion, thermal and UART timing
proof must establish that bound; this candidate does not assume it.


## Qualification and distribution boundary

C9–C11 qualify actual Arduino CLI recovery links and direct native AVR
links for every supported board, all four CMake build invocations and
invalid CMake board selection rejection. The Arduino IDE uses the same
sketch/main source arrangement; the graphical IDE and physical upload
have not been executed. The native application contains no Arduino-Core
runtime object; the automatically generated empty Arduino wrapper is the
only Arduino header consumer in the Arduino CLI build. Both paths retain
AVR device headers, CRT, libgcc, AVR-libc/libm and device routines. The
bootloader fixture is not a native application link input.

The firmware remains GPL-3.0-or-later under the existing repository file
notices. New scan spread, countdown, clock arithmetic and mathematical
research are original RF-specific implementations or derived from the
project's own prior work. The research-only FastRoot98 candidate is marked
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

The isolated root and ASCII experiments do not enter any firmware link.
The remaining exact integer roots, standard floating-point rounding,
decimal float conversion, WobbleFix trigonometry and device-specific
EEPROM/Flash primitives remain intentionally retained unless their
application contracts and an actual net gain are established.
