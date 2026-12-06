#pragma once

#include "CalibrationScan.h"

namespace BedMesh {

constexpr int maxSlots = 9;

// External EEPROM layout, not user configuration. Sector zero is reserved
// for the global format/selection and the interrupted-offset-fold stage;
// sectors 1..maxSlots each store one mesh with its own format and dimensions.
namespace Storage {
constexpr int formatVersion = 9; // Signed depths at fixed Z microsteps.
constexpr int sectorSize = 1536;
constexpr int globalFormatAddress = 0;
constexpr int activeSlotAddress = 4;
constexpr int dimensionXOffset = 2; // The following word is Y.
constexpr int payloadOffset = 28;
// In user slots the format is at base + 0. Bytes 6..27 are reserved.
// Sector zero reserves bytes 2..3, and stages dimensions at 6/8,
// format at 10, intent at 12 and target slot at 14.
}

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
