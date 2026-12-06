# Temperature sensor catalogue cleanup — isolated Task0041/0032 candidate

## Current resumption

1. **Goal / remaining acceptance:** replace duplicate sensor ID dispatch and parallel flash tables without changing any stored ID, curve, ADC validity, optional-sensor behavior or panel cycle. Sole Task0032/0039 owns integration. No hardware experiments or flashing.
2. **Last qualified main:** `547d4696aea76f975b126102ed6ccdac79d2dd8b` (Task0032 checkpoint, exact push #2081/#517/#1037 success); isolated source base `cb4725eab7eb32640d306820200783e555c68e86` is a development head, not a fully qualified image.
3. **Secured candidate:** typed persistent IDs and single conversion/curve-index classification in TemperatureSensorCatalog.h; common raw acquisition, compact flash pointer/row-count entries, no double NTC inversion or ANALOG_REDUCE_BITS. Preserve all 12 table bodies byte-for-byte, all 15 IDs (including disabled sentinel), retired IDs 5–7, the raw rail check and calibration arithmetic. Panel cycle and labels use the named IDs; EEPROM validation calls the shared predicate. Existing independent golden transcript hashes unchanged; stale cases extended to every measuring ID and EEPROM validation to all 256 IDs for every fitted heater. Source transformation checks confirmed table bodies unchanged; linked builds and host replays pending. Synchronized against integration 525e7ddf790b0abc4d5d41780214fdf43d783179 by retaining all independent #158 changes, including BedMesh.h include in UiSettings.cpp. Original isolated candidate a5f12c47ab50c74764f5a8aa8507a439a6cb48c7 retained as merge parent.
4. **Next:** run existing canonical/native/pair/supplemental gates and inspect actual linked Flash/SRAM/timing. Integrator must reconcile #158/#159/#160/#164/#165 overlaps in HAL.h, UI, extracted thermal/EEPROM fixtures and source pins. Do not waive any exact-image gate or change source hashes without reviewing the affected proof.

## Acceptance

- Both RF1000/RF2000 board calibration transcript hashes from temperature-sensors-replay.py must remain exact, for all 256 IDs × 4096 ADC codes × diagnostic/ticket reads; new stale cases must reject authorization. No changed calibration data or reordered floating-point operations.
- Existing UI sensor-selection replay retains its independent forward/backward edge oracle and exhaustive increment domain; formatter and EEPROM block validation retain independent labels/IDs and persist ordering.
- Compare linked resource and IRQ/foreground evidence on all four actual AVR builds. Compact catalogue metadata is derived to drop from 45 bytes to 36 bytes on AVR; total linked delta is not yet measured. No additional SRAM table. No release qualification claimed.
