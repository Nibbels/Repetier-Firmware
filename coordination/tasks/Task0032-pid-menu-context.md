# Task0032 handover — PID heater menu context

## Current resumption — 2026-12-07

1. **Goal / acceptance:** the selected heater is derived from the live menu graph, never numeric navigation depth or row position. Display, four edit actions, robust/dynamic autotune, EEPROM writes must agree; missing/invalid context must not write or start tuning. Preserve menu labels/order, fallback display fields, heater safety and persisted calibration.
2. **Reference:** source base `faf937c0b67c0265d1869d4f7875e485f2779869`. The Task0032 checkpoint identifies the last qualified main `1ee8f676b13d082a2dbd16ae4648ff20ba68091c`; intervening integration CI is owned by Task0032.
3. **Candidate:** reuse the existing submenu ID field (0 ordinary; heater index + 1 for the distinct PID records). Share all six menu entries and both confirmation pages. Resolve only live ancestors, ignore action-page IDs and reject unknown nonzero IDs. No extra mutable state. Existing source-extraction tests use the actual resolver and menu IDs; complete menu graph is tested under reversed entries and multiple depths; preserve all sensor/power, LCD, confirmation, and EEPROM fault cases. Four AVR, native/pair and supplemental CI pending; no resource or release claim.
4. **Next:** inspect exact candidate PR checks; compare four linked resources and safety/IRQ checks. Task0032 is sole integration owner; reconcile shared UI/replay files with #159/#160/#177, never overwrite their changes. No change to thermal control, EEPROM schema, pins or hardware authorization. No self-merge.

