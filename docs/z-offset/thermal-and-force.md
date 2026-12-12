# Thermal expansion, real nozzle gap and DMS interpretation

## Physical model (engineering intuition)

The nozzle-to-bed gap depends on the entire mechanical path: heated bed, heater/support plate, Z frame/screws, hotend, carriage and strain-gauge mount. Bed heating and hotend heating may change effective nozzle/bed separation in different directions; slow heat transfer means the gap may continue drifting after sensors have reached their targets.

The original project's intent was to allow a carefully calibrated, slightly close nominal first-layer setting, and use bounded SenseOffset to *increase clearance when high extrusion force suggests the gap became too tight*. This assumes DMS force limits are calibrated for actual nozzle, material, temperature, feedrate and extrusion flow. It does not prove that measured force uniquely maps to Z gap.

## Elastic hotend deflection and Digit-Z

Extrusion resistance loads the hotend's DMS mount. In the historical measured assembly, its deflection moved the nozzle toward the bed. The now-retired Digit-Z feature lowered the bed by an estimate of that displacement. The physical compliance remains after the software correction is removed. The original 2017 implementation called this `FEATURE_SENSIBLE_COMPENSATION` and used **0.01 mm per 1,000 digits**. The later source note gives roughly **0.05 mm of deflection at 5,500 digits**. These are historical estimates for the measured assembly. [Original implementation](https://github.com/Nibbels/Repetier-Firmware/commit/e4fba6b263942764cac9912d31430a4848298477) · [Later source note](https://github.com/Nibbels/Repetier-Firmware/blob/0383de5146238e5816f90ffc45d96f73dbe7d195/Repetier/RF.cpp#L2101)

At candidate `0de751f`, the implementation uses `abs(filteredDigits) / 131072` mm, truncated to whole microsteps and capped at 600 steps. This gives **7.63 µm per 1,000 digits** before quantization. At 5,500 digits and the compiled 1,280 Z steps/mm it requests **53 steps, or 41.4 µm**, about 9 µm below the 50 µm estimate. The divisor and the single historical measurement establish the approximate scale. Actual accuracy across force, direction and different hotend mounts requires displacement measurements. [Preserved Digit-Z calculation](https://github.com/Nibbels/Repetier-Firmware/blob/eab86b81859891efca3e82b9cbe19fef08f622f6/Repetier/BedCompensation.h) · [Microstep setting](../../Repetier/Configuration.h#L238) · [Steps per mm](../../Repetier/RF2000.h#L134)

At a steady raw reading of 5,530 digits, the old filter gave 53 steps after approaching from below and 54 after approaching from above. It discarded the division remainder on each update, which could leave the filtered result up to three digits from a constant input. The filter carries the remainder into the next update. The historical host replay converged to 54 steps from both directions and for both sensor polarities. [DMS filter](../../Repetier/DigitCompensation.h) · [Host replay and physical measurement task](../maintenance-tasks.md#strain-gauge-and-digit-z)

The ADS1100 shown in the RF1000 and RF2000 schematics now performs single conversions at a target of up to **8 samples/s**. The retained foreground filter uses the latest valid reading on its nominal 50-ms service path and when pressure-pause/stop sampling is due, so filter updates are not guaranteed to be exactly 50 ms apart and can reuse the same conversion. After startup, each update adds one quarter of the input to three quarters of the previous filtered result. A historical host replay of a step in the input reached about **90% after eight updates**, roughly **0.4 s** at that service rate. The observation starts at the first changed reading. ADC conversion, foreground target refresh and actual stepper motion all contribute to the load-to-bed delay. [RF1000 schematic](https://asset.conrad.com/media10/add/160267/c1/-/en/001007508CD01/circuit-diagramm-1007508-renkforce-rf1000-3d-printer.pdf) · [RF2000 schematic](https://asset.conrad.com/media10/add/160267/c1/-/en/001395717CD01/schema-electrique-1395717-renkforce-rf2000-imprimante-3d-appareil-pret-a-lemploi-banc-dimpression-chauffant.pdf) · [DMS acquisition](scans-and-persistence.md#shared-dms-acquisition) · [Foreground scheduling](../../Repetier/Commands.cpp) · [Stepper following](../../Repetier/StepExecutor.cpp)

A later, separately selected restoration would need nozzle-deflection measurements through rising and falling force at fixed XYZ, plus DMS, target Z correction and applied Z correction recorded together during load changes. This gives both the force-to-deflection slope and the residual gap error during a transient. SenseOffset remains the slower first-layer clearance adjustment and can retain learned clearance as the load falls. [SenseOffset](../first-layer-control/sense-offset.md)

## Digit CMP retirement — 12 December 2026

The owner superseded the earlier retention instruction and selected complete removal in one commit, immediately followed by its documentation. The [Digit CMP / Digit-Z feature record](digit-cmp-flash-reserve.md) preserves the exact removal and predecessor, former formula/scope, panel and EEPROM surfaces, shared components that remain, and the restoration compatibility contract.

Changing extrusion speeds, path widths and volume flow can change force independently of the intended gap. The delayed force signal and physical Z following can request a correction at a different point in the path from the original load change; Advance, filtering and the mechanical response have different timing. That provides a plausible reason to question final running smoothness, but no printer measurement here proves instability, an actual following-error defect or a quality improvement from removal. Physical elastic deflection remains and loses its former estimated compensation.

The earlier isolated experiment measured 362/358/358/338 B potential Flash reduction on its pinned RF1000/RF2000/RF2000v2/X44 baseline. Those historical values are retained in the feature record; they are not the new image's measured savings. Current qualification and resource measurements belong to [Task0043](../../coordination/tasks/Task0043.md).

## Historical values found in source: advisory only

`ZScrewAdjustment::calculate()` in `ZScrewAdjustment.cpp` uses:
- **0.95 µm / °C** for hotend length change;
- **1.5 µm / °C** for bed expansion;
- **150 µm** as a maximum additional 'Nachdehnung' / warming allowance;
- **50 µm** desired remaining margin at the projected upper temperatures.

It prints **Z-screw correction advice** after ZOS and does **not** apply live corrections to the manual or effective offset held by `Printer::zOffset` as bed/hotend temperature changes. The coefficients are approximate assumptions for the historic hardware, **not calibrated for E3D** or interchangeable hotends. The precise thermal drift in the first ~10 minutes was not established from source; a rough 0.01 mm observed transient and the 150 µm source allowance are **different quantities** and should not be equated.

This distinction is essential for diagnosing a 'random Z-offset': an observed physical gap change can occur while every software offset variable is unchanged.

[Screw calculation](../../Repetier/ZScrewAdjustment.cpp) · [Z-offset scan finish](../../Repetier/ZOffsetScan.cpp).

## Illustrative SenseOffset thresholds (not universal defaults)

User experience, as examples of meaningful DMS digits limits with correctly configured flow/material:
- PLA: roughly **1500–2000 digits**;
- PETG: roughly **2500–3500 digits**;
- flexible filament: **below ~1000 digits**.

These are **empirical machine-specific examples**, not recommended universal settings. Extrusion force depends on nozzle diameter and geometry, polymer rheology, temperature, print speed, flow, sensor baseline and mounting. A small nozzle or a cold/blocked hotend can raise digits without a bed-distance error. The firmware's baseline/zero-digits option can also affect displayed digit readings.

Only enable aggressive first-layer clearance correction after establishing the normal force for the chosen nozzle/material/temperature/speed combination, and maintain an appropriate maximum offset (current compiled default 180 µm; menu/G-code can configure up to 300 µm).

## Contact scan error sources

The nozzle/hotend is held through DMS strain gauges, but the filament strand, heater wires, thermistor and fan wiring also exert external loads. Thermal expansion or changing filament tension can appear as force even without true nozzle/bed contact. A residue of melted filament at the nozzle tip can act like a deformable spacer, or ooze while measuring. A compliant build surface or contaminated spot also changes the force-versus-displacement contact curve.

A good calibration requires stable heat distribution, minimal side loading and a clean, firm contact interface. `readAveragePressure()` checks short-window repeatability, not a fundamental guarantee of exact zero distance. Repeat readings, temperature logs and carefully managed cable/filament routing are better evidence than assuming every stable digit value means firm contact.

## Operator capitalization of a learned correction

Whether learned clearance reflects durable setup error or reversible thermal/material effects is a physical assumption, not proven by a DMS reading. See the [operator-controlled transfer procedure and constraints](history-and-workflows.md); do not automatically persist learned pressure correction.

## Observational troubleshooting

Record **temperature and elapsed time** alongside the Z ledger: bed/nozzle actual and target temps, time since heating started, last HBS/ZOS temperature profile, tool, scanned mesh slot, menu ZOffset, dynamic SenseOffset, active compensation and measured DMS digits. Distinguish (1) software state jump, (2) continuous thermal drift, and (3) a bad scan that installed a biased mesh.

Relevant technical details: [scan reliability](scans-and-persistence.md), [offset lifecycle](lifecycle-and-findings.md), [SenseOffset](../first-layer-control/sense-offset.md).

