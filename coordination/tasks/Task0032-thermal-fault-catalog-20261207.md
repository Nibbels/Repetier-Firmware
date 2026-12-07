# Thermal fault catalogue — Task0032 cleanup candidate

## Current resumption

1. Goal: single definition of all 12 thermal fault ordinals, severities, wire reason mappings and display strings, preserving the existing safety and persistent diagnostic contracts. Integration remains with combined Task0032/0039.
2. Reference: `faf937c0b67c0265d1869d4f7875e485f2779869` (inspected source; exact current integration qualification not claimed). Last qualified predecessor recorded by Task0032: `1ee8f676b13d082a2dbd16ae4648ff20ba68091c` (#2132/#568/#1088). No production merge or hardware authorization.
3. Candidate: `cleanup/thermal-fault-catalog-20261207`. Compile-time X-macro only, no data tables or new runtime objects. Generated enum, severity predicate, host and LCD cases, both wire directions. Preserve the existing fast identity encoder, generic fallback, unknown values and separate EventLog shared reason constant (32); scan reasons 12..31 and EEPROM schema unchanged. Existing panel replay extended with independent frozen 12-row oracle, all 256 enum/wire values, both LCD widths, all channels and non-identity encoder; pre-existing assertions retained. Hosted qualification pending.
4. Next: inspect canonical host/AVR/A73/IRQ and native/pair/supplemental runs on exact PR merge SHA, compare linked flash/SRAM and thermal service timing; hand over to Task0032 for synchronized integration and actual push qualification. No direct integration push from this worker.

## Scope

Only the five catalogue consumers, one new catalogue header and the thermal emergency panel replay change. No edits to controller, heater interlocks, watchdog, EEPROM layout, event log ring or UI state machine. Existing `Cause::Count`, ordinal mask bit positions, severity semantics and strings remain unchanged. No SRAM lookup tables or new dynamic memory. Existing `PSTR` placement retained. All qualification and final-image safety gates remain in force.
