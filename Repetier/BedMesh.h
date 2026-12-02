#ifndef BED_MESH_H
#define BED_MESH_H

#include "CalibrationScan.h"

namespace BedMesh {

// A raw scan is not an available compensation mesh. Only completed,
// validated preparation may publish the EEPROM format marker.
constexpr int16_t scanGridMarker = -1;
// Reserved in newly acquired raw scan cells only; not an EEPROM format change.
constexpr int16_t missingScanPoint = INT16_MAX;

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
uint8_t storedMaxIndex(uint8_t axis);
short entry(uint8_t x, uint8_t y);
char prepareWorking();
void updateExtents();
void report(char format = 0);
bool applyThermalOffset(long zSteps);
bool saveScannedGrid();

struct ZOffsetResult {
    bool overflow;
    bool tooHigh;
    bool aboveZero;
};

ZOffsetResult applyZOffset(long offset, ZOffsetScanPoint point, float gradient, long maximumHeight);
void finishZOffset();

} // namespace BedMesh

#endif
