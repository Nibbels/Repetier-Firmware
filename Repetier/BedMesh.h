#pragma once

#include "CalibrationScan.h"

namespace BedMesh {

// A raw scan is not an available compensation mesh. Only completed,
// validated preparation may publish the EEPROM format marker.
constexpr int16_t scanGridMarker = -1;
// Reserved in newly acquired raw scan cells only; not an EEPROM format change.
constexpr int16_t missingScanPoint = INT16_MAX;

bool readFoldIntent(bool& pending);
void restoreAtStartup(void (*progress)() = nullptr);
void clearWorking();
// Caller owns idle motion and heater admission and must not acknowledge
// the associated settings recovery until this durable invalidation succeeds.
bool invalidateAllStored(void (*progress)() = nullptr);
bool reloadActive();
void beginScanGrid();
void recordScanColumn(uint8_t x, short positionMm);
void recordScanPoint(uint8_t x, uint8_t y, short positionMm, short zSteps);
uint8_t maxIndex(uint8_t axis);
short entry(uint8_t x, uint8_t y);
char prepareWorking();
bool saveScannedGrid();

struct ZOffsetResult {
    bool overflow;
    bool tooHigh;
    bool aboveZero;
};

ZOffsetResult applyZOffset(long offset, long maximumHeight);

} // namespace BedMesh

// Active mesh selection, bounds and compensation interface (BedMesh.cpp).
extern long getZMeshDepth_CurrentXY(void);

extern bool switchActiveHeatBed(char newActiveHeatBed);
uint8_t activeBedMeshSlot();
bool bedMeshAvailable();
long bedMeshHighestZSteps();
short bedMeshLowestZSteps();
long bedMeshFadeEndSteps();
extern void recalculateZCompensation(void);
