# Task0032/0039 evidence — #1653 / #89 / #609

Exact HEAD `9a06ef62f729ca9e581119e59aae0b3d9470be9e`, tested merge `39de2419004a998c3389234cb4c44f83c3ff380f`.

| Run | Result | Artifact | ZIP SHA256 | Entries |
|---|---|---:|---|---:|
| [Canonical #1653](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46544015535) | failure | 15436909929 | 228e3b9f92658f5327fe56bdcdecd1c34cc1a728733080f07c7c16fd5479efbc | 863 |
| [Native #89](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46544015473) | failure | 15437507060 | ca48832bfb7332c5e7123e2acaa995ccd11abf2e13a54ce64ea711ccfb7c7118 | 411 |
| [Supplemental #609](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46544015448) costs | success | 15437891527 | 4e2d0882eb8546d2710aadb5ce707ce819ce54df57b556e8dd1c5b79ce950ae0 | 4 |
| #609 phase | success | 15437089127 | d3be167072c2d85de5819824bcffa14e28d9449ae20b930465072c94e9d9737b | 4 |

All four ZIP SHA256 independently recomputed, CRC clean. All 20 available ELF/map/HEX/EEP/BIN hashes match summary manifests. Summary SHA256 canonical 2418628b9cd84afd89b3f5ecc640964e924483b8b53979f6e5fb03c1a2bc84ca, native 62cb97086e6cdcaa695b4496b0277a2ae2c9e255c6ce0668f9d07c6b3dc6009f. No full images for RF2000 or v2. Native comparison and actual linked replay gates did not run. Last fully green reference remains #1652/#88/#608.

| Board | Raw probe used | Padded used | SRAM | Delta vs #1652 raw (single-tool successful layout) |
|---|---:|---:|---:|---:|
| RF1000 | 247232 | 248980 | 5779 | +324 |
| RF2000 | 253714 (default), 253704 (8 partitions), 253724 (16) | failed | 5743 | not directly paired |
| RF2000v2 | 253718 (default), 253708 (8), 253728 (16) | failed | 5861 | not directly paired |
| X44 | 249370 (8 partitions) | 249646 | 5758 | +314 |

Actual failure: host pause-sense-offset.cpp:3157 moveReserve assertion abs(reserve.xyzMm-xyz)<0.001; unconditional upper approximation changes the exact metric used by unrelated internal geometry. Earlier scenarios through move-queue passed, subsequent root composition/equivalence not reached. Both canonical and native dual-tool recovery builds fail "No whole-partition layout with 256-byte margins". This is an actual resource/fixture integration failure, not a passed numeric proof.

025668b restores exact default geometry, explicitly admits fast upper only for ordinary host queue occupancy >= MOVE_CACHE_LOW, same occupancy used by planner. Exact internal, direct, guarded and low-depth behavior remains. Replay restored exact expectations for default paths; adds gated rate/time comparison. Do not waive remaining actual-source, numeric, flash, linked or safety gates. aaaca8d / 48697c2 and this correction shorten human-readable text under owner authorization; exact restoration record [Task0032-Task0040-flash-text.md](Task0032-Task0040-flash-text.md). Source literal saving is not linked flash saving. No reserve reduction. 
