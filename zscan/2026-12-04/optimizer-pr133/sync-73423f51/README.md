# Z-scan after the integration merge

[PR #133](https://github.com/Nibbels/Repetier-Firmware/pull/133) head `0f91db758a29a8e11c31c33867f0f64b0c587120` includes `ai-firmware-review` at `b168c1a5604b3b05fe3c98d2b9ed087341d03975`. The recorded two-parent merge is `d1960d1076a7ec1e9d5bdf8b300992a75fc37ba2`. GitHub tested `73423f514c995be735e607614b561d6144ab946b`. Task0032/0039 owns the integration target.

[Canonical #1883](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47391602581) · [Native/CMake/pair #319](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47391602573) · [Supplemental #839](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47391602883)

## Resource and behavior comparison

These are pinned Native Recovery builds at the exact integration base and tested merge. All eight builds passed. The two 256 B recovery requirements pass on every board. Reproduce the four builds per revision with `tools/task0039-native-build.py` and the compiler and bootloader hashes in the [resource report](resources-native.json). Run [measure-resources.py](measure-resources.py) with the two per-board output prefixes to regenerate the table.

| Board | Raw Flash change (B) | Static SRAM change (B) | External gap after padding (B) |
| --- | ---: | ---: | ---: |
| RF1000 | -366 | -17 | 7330 |
| RF2000 | -358 | -17 | 678 |
| RF2000v2 | -358 | -17 | 674 |
| RF2000-X44 | -366 | -17 | 4822 |

Eight additional host replays passed on the exact tested merge: `scan-settings-parameters`, `scan-beta-probe`, `heat-bed-scan`, `z-offset-scan`, `task0032-refill-arrival`, `serial-protocol`, `bed-mesh` and `task0034-g28`. The local builds and timing fixtures for the merge use the tested firmware tree. ELF identities are recorded per build and fixture.

## Native cross-check

All four clean Native Recovery builds have the same reachable fit instructions and operands, normalized control destinations and fit ABI as the exact [pre-sync Canonical images](../README.md). The numeric result equivalence covers the 292 archived linked fixtures. Fresh native bounds give 364,518 own cycles for the first setup and 373,424 for any advance. The AVR foreground path uses up to 273 B of stack before IRQ nesting. [Kernel comparison](native/fit-kernel-identity.json) · [Replay evidence](native/fit-replay-summary.json) · [Stack evidence](native/fit-direct-stack.json)

The native guarded-motion transition executes the same linked Timer1 phase paths as the pre-sync evidence. The RF2000v2 releases, eligible conversions, fit and thermal commits occur at the same cycle offsets on the synchronized native image as on pre-sync Canonical #1878. The package pins the lean fixture inputs and preserves the replay commands. [Timer1 evidence](native/timer1-proof.zip) · [Thermal cross-image reproduction](native/thermal-cross-image.tar.xz)

## Hosted qualification

All three workflow runs are green for the exact tested merge. The [Canonical linked qualification](canonical/README.md) records the linked Timer1 and fit bounds, thermal renewal replays and pair comparison with durable reproducible inputs.
