# RFx000 single-point Z scan command sizing and AVR link evidence

This archive records private software experiments. The production branch and the four-model hosted qualification remain separate. The raw sizing ELFs are retained exclusively for disassembly and must never be flashed.

## Exact sources and reproduction

The historical M3901 deletion uses the production subtree 566e8f9714ceae988e14a0b263d9fb6211dae2eb (hosted worker head 21d331423a92ba1138f5a78c5c8dad93dafda684). The control, dispatch-only deletion and realistic shortened-label deletion are identified by the patches, the exact command lists, native AVR tool and linker scripts, three diagnostic ELFs/maps, two analysis scripts, JSON and per-instruction listings under m3901-attribution. The earlier independently repeated control and original-map archive is [7948be0f](https://github.com/Nibbels/Repetier-Firmware/tree/7948be0fedf2a7b1fa9057c242ac13bbb9dd4354/zscan/2026-12-04/beta-ui-21d33142/m3901-assessment).

In the earlier RF2000v2 M3901 deletion, all 112 extra instruction bytes occur inside the inlined machine-command dispatcher. The number of instructions grows by 7, the number of four-byte JMPs grows by 49, and every other four-byte instruction count remains steady. Scores are 256574 B (control), 256686 B (same labels) and 256662 B (four shortened labels). All 567 ELF function names persist; no other function changes size. The changed function ends before 0x14500. Linker trampolines remain 904 B. Raw padding remains zero. The production linker places its 30-byte watchdog recovery entry at 0x20000; the raw sizing linker intentionally excludes that padding.

The seven present alternatives use host PR merge fa16858936bee6f87c9af638804fdd41a7cf8d8a, production subtree 11718c9d89a3db96457a11d95b988a43bc0fc0ce and target 765e372b7e4d699956ec37718c4291a026a23518. point-scan/variant-A.patch offers M3900 without position arguments and existing EEPROM defaults. B adds volatile optional X/Y. C adds panel editors to B. D adds those editors to A. E and F use D and C respectively with the two host M205/M206 anchor field routes and now-exclusive code/labels removed. G is based on B and accepts either bare M3900 or a complete XY pair; single-axis calls are rejected. Variant E/F/G patches are complete diffs from the same base as A–D. Each retains a host-blocking start, panel start/cancel and stored-mesh-only full correction in the private candidate. Individual .patch files are generated against the same source and are NOT cumulative.

For each alternative, use a fresh checkout of the exact full merge, run git apply on its patch and commit the result locally; confirm its Repetier tree against the selected measurement's result.json. Run the checked-in tools/task0039-native-build.py with its native --board, --avr-bin and --bootloader options on that clean checkout and a new output directory outside it. The pinned toolchain is Arduino AVR-GCC 7.3.0-atmel3.6.1-arduino7 and the Mega2560 bootloader SHA256 is 081bd53f385df747b03bdafe7e154c1f72589f490be8138f3c4cc5517c93253b. Use SOURCE_DATE_EPOCH=1796340100 and TZ=UTC. Source-label and absolute-path changes may change debug, map and ELF digests, while a rebuilt production tree and target resources can still match. The diagnostic harnesses and original measurement drivers record how the archived builds ran. Four-board result.json files include raw .text + .data, static .data + .bss + .noinit, qualification outcome and raw-map SHA256. For fitting boards the verified result and ELF/map SHA256 records identify the local final image.

The supplemental handler-split alteration on this same updated target preserves M3900 and M3901 with every configuration feature and forces their existing handler out of line. Its separate patch, raw map and check compare 256586 B original to 256686 B (+100 B), static SRAM 6142 B in both. This is a control for dispatch/code-layout sensitivity, not an equivalent implementation of any of the seven design alternatives.

See the detailed host replay results under point-scan/replay. Host instrumented tests, local AVR sizing and safety-checked final links on fitting boards do not replace field tests or four-model production CI. The hosted reference for this production subtree is [3e4e25a7](https://github.com/Nibbels/Repetier-Firmware/tree/3e4e25a73e911af4d96ead46c72856d8084ca1e5/zscan/2026-12-04/beta-ui-8b66634f). The inner member-manifest.json covers the bytes of every payload member except the manifest itself.

Each of the ten archived patches has been independently applied to its exact base in an isolated Git index; verified-source.json records the resulting production tree hashes. For E, F and G the corresponding evidence checkout variant names are menu-only, menu-and-xy and xy-pair.

## Raw bytes by board

| Case | RF1000 | RF2000 | RF2000v2 | RF2000-X44 |
|---|---:|---:|---:|---:|
| baseline | 250156 | 256584 | 256586 | 252378 |
| A | 249110 | 255830 | 255832 | 251580 |
| B | 249534 | 256116 | 256118 | 251966 |
| C | 249892 | 256440 | 256442 | 252388 |
| D | 249440 | 256126 | 256128 | 251900 |
| E | 249382 | 256068 | 256070 | 251842 |
| F | 249810 | 256354 | 256356 | 252306 |
| G | 249374 | 256090 | 256092 | 251940 |

All tested configurations fit on RF1000 and RF2000-X44 and exceed the recovery sizing limit on RF2000 and RF2000v2. The archive records the bootloader margin and successful verification on each fitting target and the minimum additional saving for each oversized one.

Both B and G passed their nine actual-scanner host replay groups; the G replay explicitly checks single-axis rejection with no side effects. Sixteen A–D host storage/profile runs and the eight E/F profile checks of retired host anchor addresses and retained adjacent scan lift are included. For the A–D source-based EEPROM fixtures, use point-scan/host-m206.py. The scripts, fixtures and outputs for G and the E/F menu inventory are under point-scan/pair-replay and supplemental respectively.
