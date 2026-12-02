# BedMesh follow-up — exact evidence and RF ownership (2026-12-02)

Development research, not a release. FLASH FORBIDDEN. Production integration only by the sole Task0032/0039 worker.

## LTO16

Draft #123 head [e3b541c](https://github.com/Nibbels/Repetier-Firmware/commit/e3b541ce7be896e6ba7ca469c4c8e86e79db94b9), actual tested merge [e880e59](https://github.com/Nibbels/Repetier-Firmware/commit/e880e5972b3d1643fc650caa7e95ae1691b59b9f). Its first parent is [a9b7630](https://github.com/Nibbels/Repetier-Firmware/commit/a9b7630abdbfefc82cccb7625e90baf9fcd36359), not the earlier PR metadata base. GitHub API compare confirms only tools/task0034/verified-build.py differs. [Canonical #1711](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46777177762), [Native #147](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46777178085), [Supplemental #667](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46777178108) all green. Exact base #1710/#146/#666 green.

[Evidence comparison #2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46820675822), source [596556c](https://github.com/Nibbels/Repetier-Firmware/commit/596556c7028d24592d39c9f58f0d7d160ee4d073), all steps success. It downloads four published archives (baseline canonical 15554394301 / SHA256 816f0348ffb7f320dbee650927df1004373f4617397c108a0cf731bdbe5dc861; baseline native 15555118705 / c043d6fe993ec6e4860ef405fc653051b43c8e3bea37ec20f9ca0865099af8c1; LTO canonical 15557250249 / 0fa96218508e9ce80afd9d5a4646f72f6af4a56048ee2e3d9684066f84ef8053; LTO native 15556481944 / 598d87b64291960a1efc5864fc7618fbc3bb327c673effca8c189f5cf6201e90), validates all ZIP CRCs, archive and ELF/MAP/image hashes, exact source and verification markers, native pair binding to exact canonical digest and zero extracted Arduino core members. No fresh compile, no hardware.

| Board | Flash saved | Unpadded bytes saved | SRAM | FG stack diagnostic | IRQ stack envelope | Conditional free | FG blackout | Heater equality response | Timer1 conditional full path | Timer0A own | E pending response |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 466 | 26 | 5776 | 1427 | 131 | 858 | 924 | 23245 | 11582 | 265 | 5243 |
| RF2000 | 2220 | 26 | 5740 | 1501 | 131 | 820 | 1197 | 24085 | 11956 | 283 | 5804 |
| RF2000v2 | 2216 | 26 | 5858 | 1501 | 131 | 702 | 1197 | 24085 | 11956 | 283 | 5804 |
| RF2000-X44 | 3996 | 28 | 5755 | 1495 | 131 | 811 | 998 | 23472 | 11534 | 262 | 5380 |

Flash/SRAM/stack units bytes, time units CPU cycles. All columns from SRAM onward identical base vs candidate. Reviewed conditional free remains null; do not turn diagnostic free into release proof. All seven IRQ scalar ledgers identical board-by-board (own CPU, acyclic masked body, unresolved-own count). Timer1 has conditional full-path proof, not an unrestricted own bound. All eight nested cases per board, all continuous serial cases and all joint nested windows exactly equal as structured report objects. Same pulse balance, outstanding ages, nested wait and observed costs. LTO selection is an evidence-supported development candidate; reselect actual layout and rerun full gates on current integration SHA. No fixed partition lists or reduced recovery margins.

First evidence workflow #1 failed only because an old synthetic PR merge SHA was not in a normal checkout; #2 verifies the merge's parent and changed file set using GitHub API, with actual original artifacts. Do not mix previous a3d97 measurement baseline with a9b763 diagnostic-source comparison.

## CMP

Draft #122 first ref ecae137 built successfully but Canonical #1709 failed at the explicit ZMotion DWARF 42-byte assertion (actual 43). [d624813](https://github.com/Nibbels/Repetier-Firmware/commit/d624813217faf1085e98e9f5213ab9aed7954960) appends the private state byte after the prior fields, verifies the explicit 43-byte layout in the active linked adapter and captures all state bytes. Pinned old interpreter untouched, existing legacy offset contract retained. Check #1712/#148/#668 before disposition; no production merge.

## RF.h / RF.cpp

Source audit plus [git grep inventory](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46820675822/job/143253299191). No remaining naked mutable extern variable declarations in RF.h. AccessoryOutputs::states[] already in anonymous namespace within its owning AccessoryOutputs namespace in RF.cpp (1 RF1000 / 5 RF2000-family chars), and function-local nEntered is intentionally tied to loopFeatures reentry. Keep their lifetime and visibility; a file split into AccessoryOutputs.cpp/.h is optional structural cleanup, not new ownership or a promised resource improvement. No artificial class wrapping. Mesh matrix, extents, slot, dirty state and scan sessions have existing owners. Preserve all recovery/scan/pressure/standby behavior and the guarded reentrant pump.

Header constants that have a better semantic home:
- maxManualZOffsetMicrometers -> ZOffset.h; currently used by GCodeMotion, UiActions and UiSettings; tests/ui-workflows.py extracts its declaration from RF.h. Move the declaration without changing the domain, review central EEPROM validation separately.
- DRV8711_NUM_CHANNELS -> driver interface shared with EepromZoneRuntime. Preserve compile-time check and paired axis semantics; drv8711-trace/eeprom fixture definitions.
- Scan margins/minimum stride/lift -> scan geometry/settings interface; consumers include ScanSettings, ZOffsetScan and mesh capacity. The geometry is shared, not exclusively HeatBedScan; avoid introducing cyclic includes and board-specific copies. Scan settings tests extract RF.h declarations.
- Default Z-offset scan index -> ZOffsetScan/CalibrationScan interface shared with EEPROM defaults. PLA bed/nozzle temperature constants shared by HeatBedScan and UiSettings; LCD confirmation fixture extracts values. Preserve actual admission temperatures and staged configuration.
- COMPENSATION_MESH_MAX_X/Y -> BedMesh geometry (with shared ScanSettings dimensions); used in grid/state/storage/HeatBedScan/ZOffsetScan. COMPENSATION_MESH_SIZE -> private BedMeshStorage calculation, only production consumer there. Preserve EEPROM sector fit, dimension guards, host tests and exact capacity.
- ui_text_* are immutable PROGMEM declarations, not mutable global state. Move to UI text interface only after checking generated definitions/includes and extracting fixtures.

No further RF source edits while the CMP candidate is being qualified. These are optional separately measured header/module tidy-ups; they do not justify weakening safety, testing or motion semantics. No need to migrate local or already-private state just for class syntax. Task0032 remains sole production owner; current target advanced independently.
