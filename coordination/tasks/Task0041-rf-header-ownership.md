# Task0041 / Task0032 — RF header ownership (owner-requested candidate)

## Current resumption — 2026-12-06

1. **Goal / remaining acceptance:** dissolve the historical RF.h declaration umbrella without behavior or policy changes. Qualify the exact latest test merge of [PR #164](https://github.com/Nibbels/Repetier-Firmware/pull/164), then hand off to sole Task0032/0039 integration owner. No flashing or release authorization.
2. **Last qualified main:** refer to the current Task0032 checkpoint; candidate is based on actual integration HEAD `098b95d1238919071d9abb8734904c4ddfa607c9` (PR #155 merge), not asserted independently qualified by this task.
3. **Secured:** `863e06dccacb64ce83af2a25634e5219bb218131` UI IDs/messages and stale G-code comment; `4ce1186212be2c6632ebf836107d247a719d7705` scan/mesh declarations and geometry; `eec6c33012a49b8bd4d3775ace5072f9d1bffe1d` accessory, DMS and motion safety interfaces; this follow-up fixes the start-line-motion extraction anchor. Prior candidate exact test merge `2d06b90c488299a2b8bff94fd6d3bd31e839c75e`: [supplemental #1035](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47710977397) green, [canonical #2079](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47710977409) and [native #515](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47710977396) pending at observation. Do not reuse this as proof of the new head.
4. **Next:** inspect exact current head runs and fix real failures. Reconcile #158 (EEPROM layout/COMPENSATION_MESH_SIZE retirement now touches ScanGeometry.h, not RF.h; preserve its ScanSettings/BedMesh constants and independent test assertions), #159 and #160 (UI/Printer and replay anchors). Sole integration owner handles shared paths, synchronizes to latest target and obtains all required gates. Do not merge this overlapping candidate independently.

## Scope / rationale

- Ui.h is the existing owner of panel action IDs and messages; preserve all action values, types, flash declarations and default arguments.
- CalibrationScan.h declares scan lifecycle/dispatch and shared pressure reading. ScanSettings.h declares lift access. ScanGeometry.h separates board-selected factory geometry from host-independent ScanSettings/BedMesh interfaces so the replays can still deliberately use synthetic grid dimensions.
- BedMesh.h owns its existing selection/bounds/compensation API. AccessoryOutputs.h, MotionSafety.h and PressureFeatures.h declare the actual independent services. Keep the six RF.cpp integration entry points in RF.h, with only QueueTask.h as a dependency. No new catch-all facade.
- Repetier.h retains the existing shared firmware umbrella; Printer.h now names its actual scan/mesh dependencies. No production function bodies changed. The DMS service declaration uses uint32_t, the exact existing millis_t underlying type.
- Historical G-code comments removed; current dispatch remains authoritative. Replay extraction paths changed, no behavioral oracle/expected value weakened. Z-offset fixture uses the real default argument instead of redeclaring it. No hardware experiments.

## Task0032 integration repair

Exact canonical #2080 ([artifact 16012369886](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47711194542)), tested merge `310fb63abdcfc9889bbcfbb1a1efafda6063d37d`, ZIP SHA256 `b4c9efeda05285affb28b4befc708233ba07c41df01a21962e2ea3518fd5d0a1`: all four AVR builds, two host fixture failures. The EEPROM fixture declared its own Point type, now ambiguous with real ZOffsetScanPoint; use the actual type. Thermal replay had a static stub for a now-visible external scan-service declaration; use external linkage, same body. Reconcile all shared hunks with #157/#162/#161 on `226f706f273b7eb143c624908403f86a02a2714a` without changing menu count, masks or values. No test assertions removed. Fresh exact CI required; no release or hardware claim.
