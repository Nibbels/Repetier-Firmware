# Digit CMP / Digit-Z — retired feature, behavior and restoration

## Current decision and exact retirement

**Owner decision, 12 December 2026: remove the complete Digit-CMP/Digit-Z feature in one commit, then document it in the immediately following commit.** This supersedes the earlier instruction to retain it as a Flash emergency reserve. The feature is no longer a selectable production function. Its shared DMS filter and Digit Flow remain in use.

| Reference | Exact identity |
| --- | --- |
| Complete removal, including required test/tool migration | [5d05f4bee60d2d076552289b054efc0cb99b9cfe](https://github.com/Nibbels/Repetier-Firmware/commit/5d05f4bee60d2d076552289b054efc0cb99b9cfe) |
| Immediate predecessor with the complete feature | [eab86b81859891efca3e82b9cbe19fef08f622f6](https://github.com/Nibbels/Repetier-Firmware/tree/eab86b81859891efca3e82b9cbe19fef08f622f6) |
| Current combined qualification and measured resources | [Task0043](../../coordination/tasks/Task0043.md) and its current candidate/CI record |

This feature record is the separate documentation commit immediately after the removal. The deletion's parent, rather than a copied legacy implementation, is the restoration reference. Qualification of the new complete candidate remains distinct from the already accepted predecessor images. The measurements in the historical experiment below must not be presented as the final removal's measured savings.

## Feature purpose and distinction from the retained controls

The menu label **Digit CMP** controlled **Digit-Z**, a reversible force-dependent addition to the Z-compensation target. It attempted to compensate elastic deflection of the hotend, its mount and the DMS support under extrusion load. The historical reasoning was that extrusion resistance bends the nozzle toward the bed; moving the bed away by an estimated amount could keep the physical printing gap more consistent as the load changed. The estimate was not a direct gap measurement.

| Function | Effect and current disposition |
| --- | --- |
| Retired Digit CMP / Digit-Z | Convert the magnitude of filtered DMS force into additional Z clearance; withdraw that addition again as force falls. Removed completely. |
| Standard SenseOffset | Learn bounded positive clearance at the minimum eligible model height actually executed, using fresh qualified DMS evidence. Higher layers retain the learned S; a falling force alone does not withdraw it. Retained, with manual P adjustment. |
| Digit Flow and M3912 force brake | Reduce admitted extrusion amount and XY-primary execution rate in their allowed contexts. Retained, including the shared filter and interval-scale publication. |
| BedMesh/fade/ECMP | Follow measured bed geometry and compensate the corresponding geometric extrusion effect. Retained. |
| Pressure, thermal and motion protection | Independent pause, inhibit, retreat, stop and fail-off conditions. Retained. Removing Digit-Z does not disable force-triggered safety motion. |

Digit-Z was neither the standard first-layer learner nor a pressure safety limit. Its switch controlled only the added force-to-Z term. It did not adapt the force reference, classify material or measure whether filament had actually been delivered. [Predecessor owner](https://github.com/Nibbels/Repetier-Firmware/blob/eab86b81859891efca3e82b9cbe19fef08f622f6/Repetier/DigitCompensation.h) · [Current SenseOffset](../first-layer-control/sense-offset.md) · [Digit Flow](../first-layer-control/coordinate-frames-and-extrusion.md#dms-speed-is-orthogonal-to-user-speed-override).

## Exact force-to-Z calculation

With filtered signed force `F` in digits and calibrated `Z_steps_per_mm`, the predecessor calculated an integer `scaledForce = trunc(F × Z_steps_per_mm)`, formed its unsigned absolute magnitude, shifted right by17 and limited the result to600 Z steps. Equivalently, within the accepted numeric domain:

$$
D_{steps}=\min\left(600,\left\lfloor\frac{|\operatorname{trunc}(F\,Z_{steps/mm})|}{131072}\right\rfloor\right).
$$

`recalculateZCompensation()` added this **nonnegative** term after the mesh/fade contribution and the effective reference/manual/SenseOffset offset. It then published the combined Z target and ECMP ratio under the existing interrupt guard. Both force polarities therefore increased clearance by the same magnitude; less absolute force requested less extra clearance. The physical Z executor could follow the requested target later. [Exact helper](https://github.com/Nibbels/Repetier-Firmware/blob/eab86b81859891efca3e82b9cbe19fef08f622f6/Repetier/BedCompensation.h) · [Target publication](https://github.com/Nibbels/Repetier-Firmware/blob/eab86b81859891efca3e82b9cbe19fef08f622f6/Repetier/BedMesh.cpp).

Ignoring quantization and the cap, the scale was approximately **7.63 µm per 1000 digits**. At the predecessor's 1280 Z steps/mm:

| Absolute filtered force | Requested extra Z steps | Extra clearance |
| --- | ---: | ---: |
| 1000 digits | 9 | 7.03 µm |
| 5500 digits | 53 | 41.41 µm |
| 7500 digits | 73 | 57.03 µm |
| 10000 digits | 97 | 75.78 µm |

The 600-step cap was a **step count**, not a universal millimetre limit; at 1280 steps/mm it corresponds to468.75 µm. It was not a guarantee of allowed nozzle force or stopping distance. Independent pressure protection remained responsible for its own limits.

The term applied whenever the combined bed-compensation target was eligible for publication and Digit-Z was enabled. It was not restricted to the first model layer, actual positive model deposition or a fixed extrusion rate. It could act on higher layers after geometric fade, during M3912, and during parked manual extrusion while compensation remained active. On rising load it added clearance; on falling load it withdrew its own addition while the existing SenseOffset/manual contribution remained. Consequently even an unchanged nominal Z could produce changing physical Z demand.

## Filtering, response and uncertainty

The shared foreground filter initially used the available input while priming its four-sample state. Once primed, it retained approximately three quarters of its preceding value and added one quarter of the next input, while carrying the integer division remainder forward. For a step input, the remaining error after eight smoothing updates is approximately `0.75^8`, so the response has reached roughly 90%.

At a nominal 50-ms update interval this is **about 0.4 s from the first changed available reading**. This is a response estimate, not a fixed controller period or a measured physical settling bound. `handleStrainGaugeFeatures()` also updates the shared filter when pressure-pause or stop sampling is due; foreground scheduling affects the actual intervals. The ADC runs its own conversions, and multiple filter updates can reuse one cached reading. ADC integration and phase, sample age, foreground target refresh and Z motion add further delay between a real load change and the physical correction. [Predecessor filter](https://github.com/Nibbels/Repetier-Firmware/blob/eab86b81859891efca3e82b9cbe19fef08f622f6/Repetier/DigitCompensation.h) · [Actual service conditions](https://github.com/Nibbels/Repetier-Firmware/blob/eab86b81859891efca3e82b9cbe19fef08f622f6/Repetier/PressureFeatures.cpp).

The retained rounding remainder fixed an earlier steady-state history dependence: the old filter could settle on different integer force values after approaching a constant load from above or below. That shared filter improvement remains useful to Digit Flow after Digit-Z removal. It does not remove measurement noise, calibration uncertainty or dynamic delay.

The historical assembly estimate of about 50 µm deflection at 5500 digits motivates the scale but does not validate the formula for every hotend, mounting stiffness, polarity, temperature or load. The original 2017 coefficient was0.01 mm per 1000 digits; the later divisor produced the smaller scale above. Absolute-force handling also treats loads of opposite polarity as the same correction direction. Whether that matches the actual mechanical displacement in both directions needs independent measurement. [Physical background and original sources](thermal-and-force.md#elastic-hotend-deflection-and-digit-z).

## Why varying extrusion may disturb Z motion

The owner's concern is plausible from the signal path, but no printer experiment here establishes that Digit-Z caused a particular surface defect or following error.

- **Speed and volume flow change the force.** Acceleration, deceleration and different extrusion rates can change DMS force while the intended geometric gap remains unchanged. The mapping then requests a Z change based only on force magnitude; it has no independent way to identify how much of that force represented actual elastic displacement at that instant.
- **Line width and extrusion amount also vary.** A wider path, a changed layer height, a flow adjustment or a transition between wall and infill can change the load at similar XY speed. The old term contains no line-width, material-flow or gap model to distinguish those cases.
- **Advance and the force response have different timing.** Advance changes E demand around acceleration and deceleration. The resulting material-pressure/force response, the shared DMS filter and physical Z following each have their own dynamics. A delayed force-based Z request may therefore arrive during a different part of the path from the load change that produced it. This is a timing concern, not proof that Advance and Digit-Z always conflict.
- **The requested correction rises and falls.** Repeated load changes can produce repeated extra Z movement, with lag between target and applied correction. Quantization and sensor noise can add small target variations. Filtering attenuates some variations but adds response delay. The 600-step amplitude cap does not by itself establish smoothness, a correction-rate bound or freedom from oscillation.
- **The effects are coupled physically.** Z clearance can itself affect extrusion resistance, so a force-to-Z addition can alter the quantity that drives it. Shared filtering and Digit Flow can also change the force path. The source does not prove a stable closed-loop response for every material, speed, width, temperature and mount.

A useful restoration comparison would record raw/filtered DMS, commanded and actually applied Z correction, actual extrusion context and resulting print quality over matched rising/falling load and speed/width transitions. Static deflection accuracy and dynamic residual gap error are separate questions. No such hardware run is authorized or claimed by this document.

The selected removal eliminates this particular ongoing force-following Z demand. **Physical elastic deflection still exists**, so its estimated correction is lost. SenseOffset can establish first/minimum-layer clearance and higher layers retain that learned S; geometric mesh tracking remains. Neither improved surface finish nor improved dimensional accuracy follows from the software deletion alone.

## Removed surfaces and retained shared implementation

| Surface | Complete retirement |
| --- | --- |
| Z calculation | `BedCompensation::digitZSteps()` and the optional added term in `BedMesh.cpp` |
| Runtime state | `digitZEnabled_`, `digitZEnabled()` and `setDigitZEnabled()` in `DigitCompensation` |
| Panel | `UI_ACTION_DIGIT_COMPENSATION`, its handler, DMS submenu entry, `%FC` formatter and the exclusive 16-/20-column labels |
| Persistence API | `EEPROM::storeDigitCompensation()` and the semantic `F_RF_DIGIT_CMP_STATE` patch field |
| Host inventory | Digit-CMP M205 item, corresponding allowed M206 field and `Com::tEPRZDIGIT_CMP_STATE` text |
| Settings processing | Live switch decoding and switch-value validation; the existing byte location becomes reserved |
| Tests and linked tools | Remove retired switch/force-to-Z expectations and migrate strict object offsets; preserve shared Flow/filter, motion, mesh, protection, settings and lifetime assertions |

The full `DigitCompensation` class is intentionally retained because it owns the shared filter, Digit Flow profile/factors and atomically published interval scale consumed by Timer1. Its name is not evidence that Digit-Z remains. `filteredDigits()` still has a direct filter-test consumer. M3912, DMS acquisition, scans/homing, reference/manual offsets, SenseOffset and its quick manual P correction, the 5-µm transfer, BedMesh/fade/ECMP, Advance and independent protection are retained.

The new AVR linked-fixture layout contract is 23 bytes rather than 24. Actual four-board ELF/DWARF checks must confirm it in the removal qualification; host compiler structure padding is not the AVR ABI.

| Member | Predecessor byte offset | Removal byte offset |
| --- | ---: | ---: |
| Flow profile | 0 | 0 |
| Filter sum | 6 | 6 |
| Filtered force | 10 | 10 |
| Filter count | 12 | 12 |
| Digit-Z enable byte | 13 | removed |
| E factor | 14 | 13 |
| Feed factor | 18 | 17 |
| Interval scale | 22 | 21 |

The old test-only write to byte 13 would corrupt the retained E-factor float after removal. Strict layout migration is therefore part of the same removal commit. Global SRAM need not fall by exactly one byte because final data placement/alignment matters.

## EEPROM disposition and restoration compatibility

The address **0x09C9** remains one reserved byte in schema 6 / SenseOffset block 14, now named `ReservedDigitCmp`. Surrounding addresses, widths and the record format do not move. Factory creation of a complete SenseOffset record writes 0. The production `LiveSettings` provider does not encode a complete SenseOffset block; ordinary P/S field patches can preserve an old reserved byte in the existing record. Validation and decoding ignore every previous byte value at that location, so an otherwise valid saved P/S record does not become invalid merely because it contains an old Digit-CMP value. Ordinary loading neither needs nor performs a rewrite just for this reserved byte. The byte is no longer an admitted host or internal patch field.

Before removal, the complete feature was **factory-Off**: the initial live boolean was false and the factory EEPROM byte was 2. Valid saved 1 meant On and 2 meant Off. The preceding default change had measured 0 B Flash /0 B global SRAM cost. [Exact predecessor settings](https://github.com/Nibbels/Repetier-Firmware/blob/eab86b81859891efca3e82b9cbe19fef08f622f6/Repetier/EepromZoneDefaults.h) · [Predecessor validator](https://github.com/Nibbels/Repetier-Firmware/blob/eab86b81859891efca3e82b9cbe19fef08f622f6/Repetier/EepromZoneValidation.h) · [Current reserved field](../../Repetier/EepromZoneFieldDefinitions.h).

If the owner later selects restoration, use the inverse of **5d05f4bee60d2d076552289b054efc0cb99b9cfe** as the coherent source/test/tool change, then reconcile it with the current source, UI and linked layout. This restores the predecessor's factory-Off default; it does not mean every existing machine will necessarily start Off, because a surviving old valid 1 record would again mean On.

**A newly written reserved 0 record is incompatible with the predecessor's 1/2 switch validator.** Restoring that validator unchanged can make the complete SenseOffset block invalid and invoke its whole-block default recovery, affecting the stored P/S pair as well as Digit CMP. Review and test that exact persistence outcome before selecting a restored image. Do not silently promise that all saved settings survive an inverse patch, and do not invent a migration or schema change here.

Restoration also needs current-source consumer review, full four-board Canonical/Native/CMake/Pair/Supplemental qualification, actual Flash/SRAM/recovery/layout and timing checks, and updated current documentation. The former historical hardware uncertainties remain. The separate documentation commit records the feature; its reversal is not the firmware implementation. No future executable restoration command is prescribed here.

## New-image measurement boundary

Measure the actual removal against **eab86b81859891efca3e82b9cbe19fef08f622f6**, with identical compiler/profile/date inputs and both recovery margins, rather than attributing unrelated preceding SenseOffset or scan cleanups to Digit CMP. [Task0043](../../coordination/tasks/Task0043.md) owns the exact current candidate, workflow results, original-artifact checks and resource table. The earlier fully accepted b443/0b9 images remain an overall reference, but their difference from a later combined candidate is not automatically the isolated Digit-CMP cost.

### Current removal: local four-image measurement

The unchanged native AVR/recovery builder was run on clean predecessor `eab86b81859891efca3e82b9cbe19fef08f622f6` and removal `5d05f4bee60d2d076552289b054efc0cb99b9cfe`. All four builds and each board's 36 recovery boot cases passed. Both builds used the same pinned AVR 7.3.0-atmel3.6.1-arduino7 compiler and bootloader hashes, with their actual commit epochs producing the same `COMPILED:Dec 12 2026` date. This is measured local diagnosis; the complete hosted qualification remains a separate gate.

| Board | Before removal | After removal | Digit-CMP saving | Global SRAM before → after | Growth after both margins |
| --- | ---: | ---: | ---: | ---: | ---: |
| RF1000 | 244658 B | 244300 B | **358 B** | 4408 → 4406 B | 9396 B |
| RF2000 | 251888 B | 251554 B | **334 B** | 4549 → 4549 B | 2142 B |
| RF2000v2 | 251848 B | 251514 B | **334 B** | 4569 → 4569 B | 2182 B |
| RF2000-X44 | 246940 B | 246596 B | **344 B** | 4417 → 4415 B | 7100 B |

Each Flash total includes exactly 256 B before the fixed recovery entry at `0x20000`. The growth column additionally subtracts 256 B before the bootloader at `0x3e000`; no recovery padding is reclaimed. Actual ELF/DWARF and symbol inspection confirms the 23-byte shared object and every offset above on all four boards. The retained Flow functions and SenseOffset/pressure/Z owners remain linked; the retired exclusive symbols are absent. ELF and nine relevant source-input hashes per board agree with the builder's actual input audits.

The preceding scan-output cleanup saved a separate **30 B Flash and 2 B global SRAM on each board**. The combined closeout reduction relative to the already qualified `b4437c31` candidate is therefore **388 / 364 / 364 / 374 B Flash** and **4 / 2 / 2 / 4 B global SRAM**, respectively. The scan saving is not attributed to Digit CMP. No automatic-reference implementation was added.

The source, targeted EEPROM/force-invariance/pause/selection/manual-control tests and linked-layout review are complete. The [Task0043 checkpoint](../../coordination/tasks/Task0043.md) distinguishes local diagnosis from the final Canonical/Native/CMake/Pair/Supplemental acceptance. The historical experiment below has different exact inputs and resource totals.

## Historical isolated experiment: measured Flash and SRAM

This earlier experiment, before the final Main composition, removed the whole Digit-Z feature surface, not merely its enable condition. Its baseline was runtime head `1e2388c5d84c6b9524d6d6d27b2fe2c64904a855`, production tree `56ed565c6975903f911e6dd72ad226958990baca`. It used the same compiler executable hashes, normal build recipe, bootloader and compilation date as the baseline. Both lower recovery padding and upper bootloader margin were preserved.

| Board | Existing runtime Flash | Isolated removal Flash | **Potential saving** | Global SRAM: existing → experiment |
| --- | ---: | ---: | ---: | ---: |
| RF1000 | 246014 B | 245652 B | **362 B** | 4410 → 4410 B |
| RF2000 | 253182 B | 252824 B | **358 B** | 4553 → 4551 B |
| RF2000v2 | 253142 B | 252784 B | **358 B** | 4573 → 4571 B |
| RF2000-X44 | 248232 B | 247894 B | **338 B** | 4419 → 4419 B |

The historical saving was approximately **0.33–0.35 KiB Flash**. It was a small opportunity of a few hundred bytes, not a multi-kilobyte budget. Those values are not measurements of `5d05f4bee60d2d076552289b054efc0cb99b9cfe` and are not added to current free space. In the predecessor, merely switching Digit CMP off retained the implementation, menu, codec and text and reclaimed none of this amount.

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

### Historical finite instruction-cost measurement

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

These are finite examples of the removable foreground work, not WCET, whole-routine cycle deltas, concurrent IRQ simulation or a printer-speed benchmark. On that exact predecessor image, an already-off setting followed only the5-cycle flag path; full removal eliminates that source path as well, but a new whole-function or image timing delta must be measured independently. Shared floating-point libraries remain linked for other consumers. The main operational question is the force-following motion itself, not a large CPU saving.

### Historical experiment evidence and limits

The isolated candidate's four native AVR/recovery builds and actual ELF/DWARF checks passed. Targeted force-invariance, park/resume, retained Flow/filter, Fresh-runtime ADC/thermal/deposition/settlement, EEPROM domain/storage, selection lifetime and16/20-column presentation tests passed with deliberately migrated expectations.

The one-time complete local host diagnosis executed244 Python runners plus2 C++ programs. The original run had245 successful test units; CU-031 stopped because LeakSanitizer cannot operate under the current ptrace environment. Its isolated rerun with leak detection disabled passed3711989 checks, but that does not qualify LeakSanitizer. Nine optional AVR/ABI probes reported their unavailable local toolchain; their host portions passed. The separate four native AVR builds above did run. The892 captured production/test/tool inputs remained byte-identical across the host run, with inventory SHA-256 `5715d16518125cf0a9cfe9556011a174b9e07e818e5e5e63dbcd5b58ae708412`.

The following limits apply to that earlier local experiment, not to the subsequent production retirement qualification. At that historical boundary no hosted removal qualification had been started. Additional linked-component test preparation was stopped without execution after the owner's retention decision; there is no claimed PASS for it. The original Task0043 Canonical#2815 source-pin and live-storage/UART-overlap failures were still open at the experiment boundary; their subsequent bounded repairs are recorded [separately](../first-layer-control/research/qualification-repair-20261212.md). This study never waived them or changed the original failed run into acceptance.

### Reproducibility identities

The baseline image checkout was local commit `36e26a9033aac5ed37cad4b90eaf0f0d9cd26fb0`, production tree `56ed565c6975903f911e6dd72ad226958990baca`. The clean removal build checkout was local commit `543877db0d9527c0591737dae8179d6feae03521`, experimental production tree `ad741121bb4504dad9a3d1d3312e702907a33659`. These local IDs identify the earlier experiment; they are not the published retirement commit above. Exactly17 intended production inputs changed in that experiment. The current deletion and fixture migration have their separate exact commit; no generated binary is included in Git.

The unchanged build entry was `tools/task0039-native-build.py`, AVR7.3.0-atmel3.6.1-arduino7, with `SOURCE_DATE_EPOCH=1797026547` so both image sets contain `COMPILED:Dec 11 2026`. Bootloader SHA-256: `081bd53f385df747b03bdafe7e154c1f72589f490be8138f3c4cc5517c93253b`. Experimental ELF identities:

| Board | SHA-256 |
| --- | --- |
| RF1000 | `12853fb73ff0b5734cdeb584f54952ef36bda3ffeb664c50c29353c9df3901a2` |
| RF2000 | `91f6f55e07330c842bb423df8dddba104d3cf910afd980897fc83b6f72c88872` |
| RF2000v2 | `bfc5b89c6b95644efbf4d9083af13b7c14a8682e172b0ceb048c257caab207db` |
| RF2000-X44 | `2029749d9474d8f076edc00fbdbf5c98bc7c4473cd6b28fb1e1b816d8fc41af0` |

Generated logs/images remain outside Git. Their local presence is not a durable artifact-retention promise. This authored feature record, immutable predecessor references and the single retirement commit preserve the findings and restoration path. New measurements belong to the exact current candidate and its qualification record.
