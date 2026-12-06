# BedMesh — compact capacity from the actual 20 mm scan raster

## Current handover (2026-12-06)

1. **Goal / acceptance:** owner explicitly requests immediate removal of the historical 10 mm storage-sizing reserve. The firmware is not deployed; older incompatible meshes may be rescanned. Keep 20 mm physical scan spacing, existing margins, geometry, interpolation, safety/abort behavior and the fixed external EEPROM format and sector addresses. Verify factory raw/padded grid, dimension rejection before payload access and linked four-image SRAM/Flash/stack/timing.
2. **Reference:** source `ba28dac1f1fbeb76ecb0e413a89194fd7f4b1423` (merge #154). Exact current main push qualification must be refreshed by the sole Task0032/0039 integrator. No hardware/flash/release authorization.
3. **Candidate:** one shared `heatBedScanStepMm = 20` in RF.h, used by actual ScanSettings stride and capacity formulas. Remove `heatBedScanMinStepMm` and the duplicate local scan constant. No change to grid arithmetic or EEPROM layout besides the smaller array capacity. Extend real ScanSettings host replay with independent expected dimensions, byte sizes, unchanged sector/address constants and raw/padded stock indices at five calibrated scale factors. Existing bed-mesh replay already rejects dimensions at capacity before payload access and tests exact capacity, padding overflow, and interrupted persistence. No existing assertion removed.
4. **Next:** canonical/native/CMake/pair/supplemental on exact candidate; inspect linked global SRAM and workingMesh symbol versus reference, affected scan/CMP/stack/IRQ/foreground evidence and all regressions. Integrate promptly through sole 0032 lane; reconcile #155 changes in RF.h, ScanSettings.cpp and both tests without restoring the retired constant. Confirm exact main push. If linked proof or test fails, fix before integration.

| Factory board | old array | new array | derived static SRAM saving |
|---|---:|---:|---:|
| RF1000 | 26 x 25 x 2 = 1300 | 15 x 14 x 2 = 420 | 880 B |
| RF2000 | 22 x 25 x 2 = 1100 | 13 x 14 x 2 = 364 | 736 B |
| RF2000v2 | 21 x 29 x 2 = 1218 | 12 x 16 x 2 = 384 | 834 B |
| RF2000-X44 | 25 x 25 x 2 = 1250 | 14 x 14 x 2 = 392 | 858 B |

These are array-size calculations, not yet linked measurements. No extra storage for hypothetical dense legacy meshes. Compatible stored grids remain readable; incompatible dimensions are rejected before any payload access. A live calibration exceeding capacity may abort with MeshDimensions; do not silently truncate the scan, change physical spacing, or alter machine travel. A custom build can set the correct factory travel. Existing layout checks, EEPROM fold recovery and all safety gates remain in force. Existing padding reserve +4 is kept, not optimized further. The remaining ownership cleanup of RF.h is independent; keep this change small.
