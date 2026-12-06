# EEPROM, time and linked SRAM cleanup (2026-12-06)

## Current resumption

1. **Goal / remaining acceptance:** owner requests remove unused EEPROM constants, place live internal constants in the owning class/namespace, review time arithmetic and identify immutable linked SRAM data. Preserve external EEPROM addresses/format, all thermal/scan safety and actual four-board timing.
2. **Qualified reference:** ba28dac1f1fbeb76ecb0e413a89194fd7f4b1423 (merge #154, exact main #2057/#493/#1013 green); [canonical artifact](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47701183444/artifacts/16009827522). Candidate synchronized with integrated compact mesh #156 at 3ae48fca2840e1dd7b30f5824fa358820f119447.
3. **Secured:** [source/ELF inventory](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47704953530) green on audit head bfcff10c18217ee34d16e1a27101189e154980fe. EEPROM migration ed888f6e: unused sector-format and Y-dimension offsets retired, driver wait scoped locally (10 ms before both byte operations); BedMesh layout constants and slot count scoped. Actual array sizeof now guards sector fit. Tests use actual EEPROM layout with independent frozen expected addresses; retain fixture dimensions and all rejection/interrupt assertions. DMS timestamps and durations share uint32_t, stored rate interval remains uint16_t (125..1000 ms; no existing overflow). Local automatic command bytes replace address-taken constants; new single-byte TWI lifetime and all-rate age boundary regressions. TemperatureReading ages now match uint32_t arithmetic, unchanged thresholds; verified original pin before rebinding its Git blob fadf537b4756f51c5fc632df8a20a340d5d50e85 -> 648ad1d4c2a5cd3308079fea49b7a892a535bc40, linked proof must rerun.
4. **Next:** targeted actual-source replay #5 is green on 818a6b1f; temporary workflow removed from final PR tree. Require exact canonical/native/pair/supplemental gates and linked data/Flash/stack/timing. Integrator reconciles #155 overlaps; #156's new capacity test uses actual BedMesh::Storage constants and sizeof array instead of retired COMPENSATION_MESH_SIZE. No hardware/flash/release authorization.

## Exact linked SRAM reference

| Board | .data | .bss | .noinit | Named .data object bytes |
|---|---:|---:|---:|---:|
| RF1000 | 708 | 4766 | 5 | 692 |
| RF2000 | 814 | 4630 | 5 | 799 |
| RF2000v2 | 814 | 4748 | 5 | 799 |
| RF2000-X44 | 712 | 4745 | 5 | 696 |

No large immutable named array in linked .data. Most named spans are mutable controller, motion, calibration or acquisition state. The two DMS command bytes (0x1c, 0x9c) were 1 B each on every image. The thermal controller pointer table is 4/6/6/4 B; keep hot direct RAM access until a measured replacement earns its cost. Anonymous/padding/other symbol bytes are not identified as reclaimable merely by subtraction. A mutable ScanSettings object includes fixed-policy fields; inspect further without eliminating purposeful varying host test inputs. Existing PROGMEM remains. The diagnostic script parses section and object spans, groups aliases, and pins summary SHA; not a new build or final qualification.

## Additional consumer review and changes

- Exact targeted host replays [#3](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47705562428) green on EEPROM migration ed888f6e; [#4](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47705635284) green on dc9c9015 (time/command-byte changes), including TWI/ADS, dynamic scan, temperature and earlier storage cases. No canonical linked claim.
- The three TYPE_EEPROM layout macros are only used by hardwareTypeMatches in RF.cpp. Replace with local constexpr int values 0/2/1. Actual-source boot replay retains independent read/write event order and checks actual format 1 instead of the former artificial 1234.
- Whole-tree assignment audit on #3 found six ScanSettings values that never vary in production or maintained tests. Make them static constexpr members of the existing class with unchanged types and values (fast step 1 ms, idle 250 ms, contact/retry 10/5, idle force limits -7500/+7500). Remove 19 redundant same-value test assignments; test parameters still use actual production definitions and the factory settings replay independently pins every value. Expected 12 B reduction, 55 -> 43 B on AVR; linked measurement pending. Retain slow settle, pressure sample count/spacing/tolerance as instance fields for the existing deliberate alternative-policy test inputs (e.g. 180 ms settle, count 2/4, delay 3, tolerance 10). Do not remove variable-input tests for a further 7 B or add a new shipping test selector. These 7 B can be reconsidered with a deliberate isolated variant replay design, rather than broadening this integration.
- The immutable tempController mapping has no observed assignment beyond initialization; retain direct RAM pointer-table access (4/6/6/4 B) in the thermal service hot path, no change to pointer/API representation without a measured benefit.
- All board-identity and mesh layout values, rates, thresholds, scan geometry, EEPROM format, addresses and recovery contracts are unchanged. No SRAM increase for stored time intervals. The two-byte DMS saving plus 12-byte fixed scan policy saving are source-derived; exact linked totals/stack/time may differ.

## Final targeted qualification

[Temporary audit #5](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47705834881) completed successfully on 818a6b1fe0d5af829a8313321d81ebbf38fdefbe: all selected mesh, scan, TWI/DMS, thermal, pause, constants and board identity host replays passed. The linked SRAM audit script remains reusable; the temporary workflow is removed, not integrated. All standard exact-image gates remain mandatory. Compare the candidate against the actual merged #156 (or later qualified main), not the older #154 data total; the large BedMesh reduction is independent of this cleanup.
