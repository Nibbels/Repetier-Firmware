#pragma once

#include "BoardConfiguration.h"

// Factory scan margins in mm. X depends on the installed tool count.
constexpr int heatBedScanXStartMm = NUM_EXTRUDER == 2 ? 0 : 15;
constexpr int heatBedScanXEndMm = NUM_EXTRUDER == 2 ? 0 : 5;
constexpr int heatBedScanYStartMm = 30;
constexpr int heatBedScanYEndMm = 5;
// Fixed XY spacing for both scan traversal and working-mesh capacity.
constexpr int heatBedScanStepMm = 20;
// Measured supports plus the coordinate header. Dual-tool X has zero
// margins; retain the additional real support admitted by the old domain.
#define COMPENSATION_MESH_MAX_X long((X_MAX_LENGTH_PRINT - heatBedScanXStartMm - heatBedScanXEndMm) / heatBedScanStepMm + 2 + (NUM_EXTRUDER == 2))
#define COMPENSATION_MESH_MAX_Y long((Y_MAX_LENGTH - heatBedScanYStartMm - heatBedScanYEndMm) / heatBedScanStepMm + 2)
