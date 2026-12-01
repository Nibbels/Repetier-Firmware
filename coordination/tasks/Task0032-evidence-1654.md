# Task0032/0039 evidence — #1654 / #90 / #610

Exact task head `6ad44af57b765cf501d34b4631cd6c647fba4858`, tested merge `2db01b25f833ee3f4ba94022d0d578f2a299ad69`.

| Run | Result | Artifact | ZIP SHA256 | Entries |
|---|---|---:|---|---:|
| [Canonical #1654](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46586370897) | failure | 15457054501 | c09a0f5ed7f156b3b8431bbda158b258b6a6ae033f674a6d6b8795a76f86eaae | 858 |
| [Native #90](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46586370896) | failure | 15455894933 | 00f7a7665531f5d2ec4d4105ea83952a46299ba6014cb6d9dfa8e6cf655e6c5c | 406 |
| [Supplemental #610](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46586370978) costs | success | 15457730062 | 295e4eed4b15044f94bbeca4f1589434f55f69f0cacce8554d8838f74ca5b5f6 | 4 |
| #610 phase | success | 15456909263 | 1ddcb9752200e691fc357ed1e6bfe00c76b41f2228f05dbd550f16bc074b3a68 | 4 |

All four ZIP SHA256 recomputed independently, CRC clean. All 20 available ELF/map/HEX/EEP/BIN hashes match summary manifests. Summary SHA256 canonical fb9b3cd2ee59ba71fe435a193410fc8b1f57349d12edeb861fd592f40d44a6c3, native 52eb675131feae360150e5bd7ee89a5b9a80aefb22a3d3a2b1a75c15728e1464. All canonical host tests pass; both dual-tool builds fail no whole-partition layout with 256-byte margins. No native pair, independent linked IRQ, A73 or linked motion/transport gates ran for this head. Supplemental remains green, not a substitute. 

| Board | Raw probe used | Padded used | SRAM |
|---|---:|---:|---:|
| RF1000 | 247056 | 248982 | 5779 |
| RF2000 | 253480 default, 253470 LTO8, 253490 LTO16 | failed | 5743 |
| RF2000v2 | 253484 default, 253474 LTO8, 253494 LTO16 | failed | 5861 |
| X44 | 249162 | 249636 | 5758 |

The recovery solver requires both gap >=256 and used+gap+256 <= 0x3e000, therefore raw <=253440 is necessary (not sufficient for whole partitions). Best failed RF2000/v2 raw sizes are 30/34 bytes over that necessary threshold. The 300 nominal ASCII-byte first text pass and gated geometry together reduce default dual raw by 234 B compared with #1653. RF1000 delta -176 B vs #1653, X44 -208 B (different LTO partition configuration, not isolated attribution). All SRAM unchanged. No margin reduced.

Actual root host replay: 16,777,216 mantissa/parity bit equivalences plus exceptional values PASS, 20,000 paired cases, 2267 raw forced upper rate changes, 2500 direct, 40000 joins (30658 moving), 0 rejected; max relative distance 0.000366210938, max relative rate difference 0.0125 (80 ->79). Raw forced upper positive queue 51 only depths 0/1, max abs +8 steps/s, max relative +0.07513148%, max path +0.05235005 mm/s. Raw forced direct 8 positive, +1 step/s, max relative +0.0740741%, max path +0.00696445 mm/s. These are excluded by actual gate; exact internal/direct/low queue preserved. 5400 curve segments, 5346 moving joins, exact signed planned sums, max nominal time delta 0.0165356802%. No claim of physical speed/quality or complete release. The root linked body on RF1000 is 226 B plus 98 B table. Actual linked root qualification not reached.

Next prepared chain 7ba45f1 adds exact atomic signed E debt store chronology to existing linked joint replay (not yet qualified, no firmware change). f2cc2f5 replaces 16x8 wide multiply by exact 8x8 product using proven adjacent table deltas [258,504]; directly expresses little-endian binary32 bytes. Identity floor((256+d)*fraction/256)=fraction+floor(d*fraction/256). Preserve historical upper output exactly and existing exceptional sqrtf fallback. 056762f shortens a further bounded set of human-readable texts, see restoration record. No safety limit or compiler change. Need fresh exact images and all gates. 
