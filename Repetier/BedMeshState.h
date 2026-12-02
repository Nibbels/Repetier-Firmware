// Private implementation of the single working bed mesh.
#ifndef BED_MESH_STATE_H
#define BED_MESH_STATE_H

namespace {

struct MeshSpan;

class WorkingBedMesh {
public:
    uint8_t activeSlot() const { return activeSlotIndex_ + 1; }
    short format() const { return cells_[0][0]; }
    bool available() const { return format() == EEPROM_FORMAT; }
    bool hasUnsavedChanges() const { return dirty_; }
    int32_t highestZSteps() const { return highestZSteps_; }
    short lowestZSteps() const { return lowestZSteps_; }
    void invalidateForReload() { cells_[0][0] = EEPROM_FORMAT - 1; }

    void clearWorking();
    void beginScanGrid() { cells_[0][0] = BedMesh::scanGridMarker; }
    void recordScanColumn(uint8_t x, short positionMm) { cells_[x][0] = positionMm; }
    void recordScanPoint(uint8_t x, uint8_t y, short positionMm, short zSteps) {
        cells_[x][y] = zSteps;
        cells_[0][y] = positionMm;
        if (x > lastIndex_[X_AXIS])
            lastIndex_[X_AXIS] = x;
        if (y > lastIndex_[Y_AXIS])
            lastIndex_[Y_AXIS] = y;
    }
    uint8_t maxIndex(uint8_t axis) const { return lastIndex_[axis]; }
    uint8_t storedMaxIndex(uint8_t axis) const;
    short entry(uint8_t x, uint8_t y) const { return cells_[x][y]; }
    long depthAt(long x, long y) const;
    char prepareGrid();
    void updateExtents();
    void report(char format) const;

    enum class ShiftResult : uint8_t { Applied, Overflow, Collision };
    ShiftResult shiftWorking(long deltaZ, float stepsPerMm, bool transfer, long& newTop);
    bool alignThermalDepth(long target);
    void repairDeepestHole();
    void flatten();
    BedMesh::ZOffsetResult applyZOffset(long offset, ZOffsetScanPoint point, float gradient, long maximumHeight);
    void finishZOffset();
    ScanAbort applyTilt(const BedMesh::TiltMeasurements& measurements, float toleranceSteps,
                        long maximumHeight, bool& aboveZero);

    void restoreAtStartup(void (*progress)());
    void prepareForUse(void (*progress)() = nullptr);
    bool ensureAvailable();
    bool invalidateAllStored(void (*progress)());
    bool selectSlot(char slot);
    bool reload(void (*progress)() = nullptr);
    bool saveSlot(uint8_t slot);
    bool saveScannedGrid();
    bool clearSlot(uint8_t slot);

private:
    static unsigned int slotAddress(uint8_t slot) { return EEPROM_SECTOR_SIZE * slot; }
    unsigned int activeAddress() const { return slotAddress(activeSlot()); }
    bool writeSlotSelection(char slot);
    bool readSlotSelection();
    char loadSector(unsigned int address, void (*progress)());
    bool saveSector(unsigned int address);
    bool writeSector(unsigned int address, bool clear);
    bool invalidateStoredMarkers(void (*progress)());
    bool shiftFits(long deltaZ) const;
    void shiftDepths(long deltaZ);
    float coordinateSteps(uint8_t axis, uint8_t index, float stepsPerMm) const;
    bool validCoordinates(uint8_t lastX, uint8_t lastY) const;
    MeshSpan span(uint8_t axis, long position) const;

    short cells_[COMPENSATION_MESH_MAX_X][COMPENSATION_MESH_MAX_Y];
    uint8_t lastIndex_[2];
    short highestZSteps_;
    short lowestZSteps_;
    // EEPROM slot numbering is one-based. A zero-initialized object starts
    // at slot 1 and can live entirely in .bss on AVR.
    uint8_t activeSlotIndex_;
    volatile uint8_t dirty_;
};

} // namespace

#endif // BED_MESH_STATE_H
