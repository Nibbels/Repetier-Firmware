# Digit CMP / Digit-Z — measured Flash emergency reserve

## Current scope: authorized retirement, current Main still includes the feature

The [later owner scope recorded at Task0043 branch eab86b81](https://github.com/Nibbels/Repetier-Firmware/blob/eab86b81859891efca3e82b9cbe19fef08f622f6/coordination/tasks/Task0043.md) supersedes the earlier keep-installed decision below: after standard cleanup and live-P verification, remove Digit CMP in one complete commit and immediately follow with restoration documentation. Main `4f169e38` still contains the feature and is the before-removal reference. The future candidate needs its own complete qualification and actual resource measurements; the isolated experiment below is not accepted new headroom. Optional automatic P recognition belongs to deferred [Task0045](../../coordination/tasks/Task0045.md).

## Historical decision before the later closeout instruction: keep it installed

**Owner decision, 12 December 2026: document the findings and leave Digit CMP installed.** The owner considers complete removal a possible emergency pool for a future concrete Flash shortage. This supersedes the provisional removal direction given earlier in the same discussion.

The measurements below come from an **isolated local full-removal experiment**. No production, test, tool, default, menu or EEPROM change from that experiment is published. The existing Digit CMP implementation and saved-user behavior remain. These bytes are potential savings, not already free space in Task0043 or Main. A later shortage does not automatically authorize removal; the owner/integrator must select it and qualify the resulting image.

The removal experiment's baseline is Task0043 runtime head `1e2388c5d84c6b9524d6d6d27b2fe2c64904a855`, production tree `56ed565c6975903f911e6dd72ad226958990baca`. The earlier composition with Main5ce2 retained Digit CMP and independently recovered1258–1322 Flash bytes through the incorporated cleanups. Its measured RF2000/v2 growth reserves were1774/1814 bytes, with both recovery margins retained; the later factory-Off images reproduce those totals. The historical before/removal tables below are not overwritten or added to those measurements. The newer Main7b pair-planner composition requires its own measurements. [Earlier composed resources](../first-layer-control/research/qualification-repair-20261212.md#measured-resources-after-main-cleanup-digit-cmp-retained) · [Current Task0043 checkpoint](../../coordination/tasks/Task0043.md) · [Earlier retirement audit](../first-layer-control/research/flash-retirement-audit-20261212.md).

### Factory-Off in the current candidate

The separately authorized default change now uses persistent2 in `EepromZoneDefaults.h` and initial false in `DigitCompensation.h::digitZEnabled_`. These are the only two production changes. The implementation, menu, address0x09C9, schema6, block14, validation of1/2 and actual live decoder remain. A fully valid saved On/Off record survives ordinary loading without EEPROM writes. Existing whole-block recovery for an invalid SenseOffset record and an explicit factory reset remain separate: old Main's P0 record is invalid in Task0043's positive-P domain and is already subject to full-block repair. Such recovery and an explicit full reset receive the current factory-Off value. There is no new migration or partial-field rescue.

The independent factory literal in `tests/eeprom-zone-defaults.cpp` changes only its last switch byte. Its four frozen historical FNV expectations remain unchanged: the historical image explicitly reconstructs Digit-CMP byte1. New actual Session/storage tests use the source-extracted SenseOffset decoder, valid saved1/2 and nonstandard P9000/cap120. Two reloads per value preserve the complete durable image and write counter despite an opposite initial live state. CRC-valid oldP0 whole-block recovery and explicit reset are separate cases. Forced-On and forced-Off decoder mutations both fail the saved-value assertion.

Complete EEPROM tests pass on four stock and four cutoff variants; standard-selection, fresh-runtime (including the real UI toggle and13 negative controls) and pause replays also pass. The parked-Z and combined Digit-Flow/Z scenarios now explicitly select On, retaining every original numeric assertion. The default change adds no runtime branch or feature. Actual Canonical#2822 and Native/CMake#1258 images confirm0B additional Flash and0B additional global SRAM on all four boards, with both recovery margins retained. Their exact identities and the remaining linked-fixture repair are in the [factory-Off image and Main-composition record](../first-layer-control/research/runtime-main-pair-20261212.md). This does not reclaim the measured full-removal reserve below. Complete current qualification and any later composition's own resource measurements belong to the [Task0043 checkpoint](../../coordination/tasks/Task0043.md).

## What Digit CMP does

The menu's **Digit CMP** controls **Digit-Z**, a reversible force-dependent Z correction. It is separate from Digit Flow, SenseOffset, geometric BedMesh/fade/ECMP and emergency pressure protection.

After calculating the mesh/fade contribution and effective reference/manual/SenseOffset offset, `recalculateZCompensation()` optionally adds the magnitude of the filtered force multiplied by Z steps/mm, truncated and divided by2^17, capped at600 steps. Ignoring quantization, this is about7.63µm per1000 digits. Both force polarities add clearance; falling force withdraws that extra clearance again. The term also applies on higher layers, after geometric fade and during parked manual extrusion. [Exact calculation](https://github.com/Nibbels/Repetier-Firmware/blob/1e2388c5d84c6b9524d6d6d27b2fe2c64904a855/Repetier/BedCompensation.h) · [Actual target publication](https://github.com/Nibbels/Repetier-Firmware/blob/1e2388c5d84c6b9524d6d6d27b2fe2c64904a855/Repetier/BedMesh.cpp).

| Absolute filtered force | Extra steps at1280 steps/mm | Extra clearance |
| --- | ---: | ---: |
| 1000 digits | 9 | 7.03µm |
| 5500 digits | 53 | 41.41µm |
| 7500 digits | 73 | 57.03µm |
| 10000 digits | 97 | 75.78µm |

Its intent is to compensate elastic hotend/mount deflection. The historical estimate of about50µm at5500 digits is specific to the measured assembly; neither it nor the current divisor proves accuracy for every force, polarity or replacement hotend. [Physical background and measurement plan](thermal-and-force.md#elastic-hotend-deflection-and-digit-z).

### Why removal was considered

The shared filter retains three quarters of its previous value and adds one quarter of the available reading, including the division remainder. A step change reaches about90% after eight smoothing updates: roughly0.4s at the nominal50ms filter-service interval, measured from the first changed available reading. ADC conversion/cache timing, foreground scheduling and physical Z following add their own delay. This is a response estimate, not a measured physical settling bound. [Filter](https://github.com/Nibbels/Repetier-Firmware/blob/1e2388c5d84c6b9524d6d6d27b2fe2c64904a855/Repetier/DigitCompensation.h) · [Foreground feature service](https://github.com/Nibbels/Repetier-Firmware/blob/1e2388c5d84c6b9524d6d6d27b2fe2c64904a855/Repetier/PressureFeatures.cpp).

Complete removal would eliminate this source of force-following Z demand and its lag. SenseOffset could still establish first/minimum-layer clearance and higher layers would retain that learned S. BedMesh/fade would continue geometric tracking. The existing minimum-height policy, including later-lower-height reset and return-to-minimum learning, would remain unchanged; no new slicer-layer detector or freeze flag is needed.

The tradeoff is that physical elastic deflection remains and would no longer receive this estimated correction. No printer experiment was performed. Neither improved surface quality nor improved dimensional accuracy follows from the software measurement alone. Force-triggered safety movements, such as pressure-pause parking or emergency Z retreat, must remain separate and available.

## Measured Flash and SRAM opportunity

The experiment removed the whole Digit-Z feature surface, not merely its enable condition. It used the same compiler executable hashes, normal build recipe, bootloader and compilation date as the baseline. Both lower recovery padding and upper bootloader margin were preserved.

| Board | Existing runtime Flash | Isolated removal Flash | **Potential saving** | Global SRAM: existing → experiment |
| --- | ---: | ---: | ---: | ---: |
| RF1000 | 246014 B | 245652 B | **362 B** | 4410 → 4410 B |
| RF2000 | 253182 B | 252824 B | **358 B** | 4553 → 4551 B |
| RF2000v2 | 253142 B | 252784 B | **358 B** | 4573 → 4571 B |
| RF2000-X44 | 248232 B | 247894 B | **338 B** | 4419 → 4419 B |

This is approximately **0.33–0.35KiB Flash**. It is a small reserve for a few hundred missing bytes, not a multi-kilobyte budget. Merely switching Digit CMP off leaves the implementation, menu, codec and text linked and does not reclaim this measured amount.

| Board | Existing nominal growth room | Growth room with full removal |
| --- | ---: | ---: |
| RF1000 | 7682 B | 8044 B |
| RF2000 | 514 B | 872 B |
| RF2000v2 | 554 B | 912 B |
| RF2000-X44 | 5464 B | 5802 B |

These growth values retain the upper256B reserve before the bootloader at0x3e000. Each before/after image also has exactly256B padding before the fixed recovery entry, already included in its Flash total. The savings are actual image reduction, not recovered padding. Parallel CU070/motion changes were not included; their combined image must be measured again.

The `DigitCompensation` object shrank24→23B in the experiment. Global SRAM changed by0/2/2/0B because total data placement/alignment matters. This is not a useful new queue or stack budget. The substantial new SenseOffset runtime cost is largely separate: even after removal, its net growth over qualified DMS-only images would remain3240/3154/3154/3178 Flash bytes. The old1148B SenseOffset service had already been removed before this experiment.

### Where the Flash saving came from

`recalculateZCompensation()` shrank1636→1524B on every board, a112B whole-function reduction. The original conditional block spans116B; the difference reflects changed surrounding optimization. Other linked contributors included the action handler78–104B, LCD parser28–32B, host description32B, live decoder24B, validation20–22B, menu text15–17B and menu entry7B. Those are illustrative contributors; the final image totals above are the authoritative savings.

## Finite instruction-cost measurement

The existing AVR interpreter executed the actual predecessor instructions from the flag test through the added Z term, including the real integer/float helper routines. Seven input states were checked on each of four ELFs; all28 results matched an independent integer calculation. The image's actual calibration was1280 Z steps/mm on each board.

| Existing state / filtered digits | Cycles in this conditional block | Time at16MHz | Added Z steps |
| --- | ---: | ---: | ---: |
| Off /1000 | 5 | 0.3125µs | 0 |
| On /0 | 314 | 19.625µs | 0 |
| On /500 | 434 | 27.125µs | 4 |
| On /1000 | 422 | 26.375µs | 9 |
| On /7500 | 386 | 24.125µs | 73 |
| On /−7500 | 404 | 25.25µs | 73 |
| On /32767 | 390 | 24.375µs | 319 |

These are finite examples of the removable foreground work, not WCET, whole-routine cycle deltas, concurrent IRQ simulation or a printer-speed benchmark. If the setting was already off, only its5-cycle flag path would disappear. Shared floating-point libraries remain linked for other consumers. The main operational question is the force-following motion itself, not a large CPU saving.

## Future complete-removal inventory

If the owner later selects this reserve, remove the feature coherently on the then-current integration base:

- Delete `BedCompensation::digitZSteps()` and the optional addition in `BedMesh.cpp`.
- Delete only the Digit-Z enable flag/accessors from `DigitCompensation`; retain its shared filter, Digit Flow profile/factors and interval-scale publication. The remaining `filteredDigits()` interface has an independent filter-test consumer and no separate linked cost when unused.
- Remove the Digit CMP entry/action/handler, `%FC` formatter and exclusive LCD/communication text from Ui.h, UiMenu.h, UiActions.cpp, UiFormatting.cpp, UiLang.h and Communication.h/.cpp.
- Retire the semantic persistence entry in Eeprom.h/EepromZoneRuntime.cpp and its host item in EepromZoneHostFields.h. Reserve the existing one-byte0x09C9 location in EepromZoneFieldDefinitions.h; encode0 in factory/live data and ignore every old byte value in validation/decode. Preserve all surrounding addresses, widths and the existing record format. This disposition was tested locally but is **not installed**.
- Preserve SenseOffset, reference/manual offsets, deliberate5µm transfer, BedMesh/fade/ECMP, DMS acquisition, M3911/M3912 force braking, scan/homing and independent pressure/thermal/motion safety. Do not remove the whole `DigitCompensation` class or shared filter merely because the UI name contains Digit CMP.
- Migrate the actual-source tests to force-invariant Z while retaining their filter/Flow/protection/lifetime assertions. Remove only the retired switch fixture; keep full EEPROM/P/cap domains, reserved-byte inertness and host-write rejection.
- Recheck actual AVR DWARF layouts before updating linked fixtures. The isolated candidate used23B and offsets0/6/10/12/13/17/21 for profile/sum/filtered/count/Efactor/feedfactor/scale. The old test-only byte13 flag write would corrupt the retained float after removal. Nine current linked tools needed corresponding strict offset updates; no permissive layout or proof-gate bypass is acceptable.

A fresh implementation must repeat complete Canonical, Native/CMake/Pair and Supplemental acceptance on its exact tested image and the eventual combined Main image. Current production still uses the original24B object and its original offsets.

## Evidence achieved and its limits

The isolated candidate's four native AVR/recovery builds and actual ELF/DWARF checks passed. Targeted force-invariance, park/resume, retained Flow/filter, Fresh-runtime ADC/thermal/deposition/settlement, EEPROM domain/storage, selection lifetime and16/20-column presentation tests passed with deliberately migrated expectations.

The one-time complete local host diagnosis executed244 Python runners plus2 C++ programs. The original run had245 successful test units; CU-031 stopped because LeakSanitizer cannot operate under the current ptrace environment. Its isolated rerun with leak detection disabled passed3711989 checks, but that does not qualify LeakSanitizer. Nine optional AVR/ABI probes reported their unavailable local toolchain; their host portions passed. The separate four native AVR builds above did run. The892 captured production/test/tool inputs remained byte-identical across the host run, with inventory SHA-256 `5715d16518125cf0a9cfe9556011a174b9e07e818e5e5e63dbcd5b58ae708412`.

These are local experiment diagnostics. No new hosted removal qualification was started. Additional linked-component test preparation was stopped without execution after the owner's retention decision; there is no claimed PASS for it. The original Task0043 Canonical#2815 source-pin and live-storage/UART-overlap failures were still open at the experiment boundary; their subsequent bounded repairs are recorded [separately](../first-layer-control/research/qualification-repair-20261212.md). This study never waived them or changed the original failed run into acceptance.

### Reproducibility identities

The baseline image checkout was local commit `36e26a9033aac5ed37cad4b90eaf0f0d9cd26fb0`, production tree `56ed565c6975903f911e6dd72ad226958990baca`. The clean removal build checkout was local commit `543877db0d9527c0591737dae8179d6feae03521`, experimental production tree `ad741121bb4504dad9a3d1d3312e702907a33659`. These local IDs identify the experiment; they are not published or integrated candidates. Exactly17 intended production inputs changed. No experimental source, fixture migration or generated binary is included in this documentation-only publication.

The unchanged build entry was `tools/task0039-native-build.py`, AVR7.3.0-atmel3.6.1-arduino7, with `SOURCE_DATE_EPOCH=1797026547` so both image sets contain `COMPILED:Dec 11 2026`. Bootloader SHA-256: `081bd53f385df747b03bdafe7e154c1f72589f490be8138f3c4cc5517c93253b`. Experimental ELF identities:

| Board | SHA-256 |
| --- | --- |
| RF1000 | `12853fb73ff0b5734cdeb584f54952ef36bda3ffeb664c50c29353c9df3901a2` |
| RF2000 | `91f6f55e07330c842bb423df8dddba104d3cf910afd980897fc83b6f72c88872` |
| RF2000v2 | `bfc5b89c6b95644efbf4d9083af13b7c14a8682e172b0ceb048c257caab207db` |
| RF2000-X44 | `2029749d9474d8f076edc00fbdbf5c98bc7c4473cd6b28fb1e1b816d8fc41af0` |

Generated logs/images remain outside Git. Their local presence is not a durable artifact-retention promise. The small authored study, immutable source references and explicit future-removal inventory preserve the findings; remeasure against the actual future source before spending this reserve.
