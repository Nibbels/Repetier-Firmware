# Retired mesh-shape correction (owner decision, 2026-12-02)

**Status:** removed from the scan research candidate by explicit owner request. Reconsider only after the faster complete HBS has passed the four-image software gates, repeatability/timing tests and separately authorized acceptance on the printer. No hardware testing is implied by this decision.

## Original intent and limits

A mechanically tilted bed could be re-aligned by changing the existing compensation matrix instead of repeating the historically slow full scan. The former ZOS distance-weighted correction (M3900/M3901 P) applied a normalized radial weight to the measured residual. The former M3900 R and panel Auto Mesh Level action performed seven successive point scans: center with a uniform full correction, then six anchors with 80% correction and full distance weighting. These updates approximated a changed shape; they were not a rigid plane fit, and could also distort measured local topography. The full HBS directly measures the new surface, including nonplanar changes.

## Disposition and recovery

Remove the seven-point state machine, weighted transform, unused dimension-read helper, UI menu/action and text, serial text, and old weighting-specific tests/measurement tool. Keep ordinary single-point ZOS (uniform correction, X/Y point selection, S learning rate, persistence, Z screw advice), full mesh HBS and thermal nozzle-length correction. M3900/M3901 with P or R now reject before motion or settings writes rather than silently reinterpret old commands. No new EEPROM format.

Pinned predecessor: [ee55952b9abe16366966cbb6d89fdc82e28ae381](https://github.com/Nibbels/Repetier-Firmware/tree/ee55952b9abe16366966cbb6d89fdc82e28ae381). The implementation and old tests are preserved in Git history, including ZOffsetScan.cpp, BedMesh.cpp, tests/task0039-bed-mesh-weight.py and tools/task0039-bed-mesh-cost.py. The preceding research candidate had local evidence but was not fully AVR-qualified; do not restore it wholesale to production. If measured full-scan latency/repeatability or the intended operator workflow warrants revisiting this feature, define the correction as a plane residual or appropriate rigid transformation, preserve intrinsic bed shape, and reuse the shared point probe. Compare with full HBS under the same thermal and mechanical conditions before selecting a replacement. No dormant implementation or legacy selector in firmware.
