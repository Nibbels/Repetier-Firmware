#pragma once

#include "CalibrationScan.h"
#include "BedMeshProfile.h"

namespace BedMesh {

constexpr int maxSlots = BedMeshProfile::maxSlots;
namespace Storage {
constexpr int formatVersion = BedMeshProfile::formatVersion;
constexpr int sectorSize = BedMeshProfile::sectorSize;
constexpr int payloadOffset = BedMeshProfile::pageSize;
}

// A raw scan is not an available compensation mesh. Only completed,
// validated preparation may publish the EEPROM format marker.
constexpr int16_t scanGridMarker = -1;
constexpr int16_t preparedGridMarker = -2; // normalized, not durably admitted
// Reserved in newly acquired raw scan cells only; not an EEPROM format change.
constexpr int16_t missingScanPoint = INT16_MAX;

bool setManualOffset(int32_t micrometers);
bool adjustManualOffset(int16_t deltaMicrometers);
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
    bool writeFailed;
    int32_t deltaSteps;
};

// Absolute measured reference, not a rounded delta from a stale mesh.
ZOffsetResult applyZOffset(long measuredReferenceSteps, uint8_t learningPercent, long maximumHeight);

} // namespace BedMesh

// Active mesh selection, bounds and compensation interface (BedMesh.cpp).
extern long getZMeshDepth_CurrentXY(void);

extern bool switchActiveHeatBed(char newActiveHeatBed);
uint8_t activeBedMeshSlot();
bool bedMeshAvailable();
bool bedCalibrationReady();
long bedMeshHighestZSteps();
short bedMeshLowestZSteps();
long bedMeshFadeEndSteps();
extern void recalculateZCompensation(void);
