# Task0041/0032 — internal UI and pressure constants

## Current resumption

1. **Goal / acceptance:** remove the ten owner-requested internal timing/sample macros from Configuration.h. Preserve all behavior, actual factory limits and sample comparison boundaries. Require canonical four-board AVR/host replay, native/CMake/pair and supplemental CI on the exact candidate, then current main integration by sole Task0032/0039 owner.
2. **Basis:** inspected main `098b95d1238919071d9abb8734904c4ddfa607c9` (merge #155). No independent qualification claim for the new candidate; Task0032's own checkpoint identifies the last qualified integration.
3. **Candidate:** private UI translation-unit constants for status redraw and key debounce/repeat; private static constexpr members for SenseOffsetControl and PressureProtection. Typed intervals/counts preserve conversion domains, signed int repeat decrement remains signed. No instance members, policy values, EEPROM defaults, digit limits, checks or control flow changed. Source-extracted UI replays use the actual declarations with independent expected values. Pressure replay uses independent timing and count expectations, additionally exercises exact interval boundary and unsigned rollover. Status-page test adds exact 4000 ms boundary and unchanged 1000 ms redraw. Existing preprocessing inventory rejects all retired names in maintained firmware and new names in preprocessor consumers. Docs updated.
4. **Next:** open PR for Task0032/0039, inspect exact hosted runs and resource/timing reports, reconcile simultaneous #157/#158 Configuration.h/test edits and #159/#160 fixture/UI edits on current main; only sole integrator may merge. No hardware authorization. No local or hosted result claimed at preparation.

| Previous macro | New owner/name | Value |
|---|---|---:|
| `UI_PAGES_DURATION` | Ui.cpp / `statusPageRedrawMs` | 4000 ms |
| `UI_KEY_BOUNCETIME` | Ui.cpp / `keyDebounceMs` | 10 ms |
| `UI_KEY_FIRST_REPEAT` | Ui.cpp / `keyFirstRepeatMs` | 500 ms |
| `UI_KEY_REDUCE_REPEAT` | Ui.cpp / `keyRepeatReductionMs` | 50 ms |
| `UI_KEY_MIN_REPEAT` | Ui.cpp / `keyMinRepeatMs` | 50 ms |
| SENSIBLE_PRESSURE_INTERVAL | SenseOffsetControl / sampleIntervalMs | 50 ms |
| EMERGENCY_PAUSE_INTERVAL | PressureProtection / pauseSampleIntervalMs | 100 ms |
| EMERGENCY_PAUSE_CHECKS | PressureProtection / pauseSampleCount | 10 |
| EMERGENCY_STOP_INTERVAL | PressureProtection / stopSampleIntervalMs | 10 ms |
| EMERGENCY_STOP_CHECKS | PressureProtection / stopSampleCount | 3 |

The existing strictly greater-than timing tests remain strict; products of nominal interval and count are not hard response-time bounds. No coupling of independent equal-valued policies, including the unrelated 4000 ms startup condition. Keep all original behavioral assertions. This branch is an isolated owner-requested preparation, not a second production integration lane.

## Task0032 integration repair

Exact canonical [#2078](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47710679243), merge `69783e656462bf7fa373c709d4f0395992d7b1d6`, artifact 16012314453, SHA256 `f31930f1d88cdb2f133dc60fcd18073ccdb0dd47b06da739518c169a1205be13`: four AVR builds, one host failure (start-line-motion). The overlay extracted slowAction without the five private timing definitions, and the fixture still used UI_KEY_BOUNCETIME. Extract the actual namespace and keep an independent 10 ms debounce expectation; no changed behavior assertions. Reconcile #157/#162/#161 on `226f706f273b7eb143c624908403f86a02a2714a`. Full CI required.
