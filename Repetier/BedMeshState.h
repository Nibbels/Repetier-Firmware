// Private implementation of the single working bed mesh.
#pragma once

namespace {

struct MeshSpan;

class WorkingBedMesh {
public:
    uint8_t activeSlot() const { return slot_; }
    short format() const { return cells_[0][0]; }
    bool available() const { return format() == BedMesh::Storage::formatVersion; }
    int32_t highestZSteps() const { return highestZSteps_; }
    short lowestZSteps() const { return lowestZSteps_; }

    void clearWorking();
    void beginScanGrid() {
        clearWorking();
        // Raw 0 is a genuine contact coordinate, not an unwritten cell.
        for (uint8_t x = 1; x < COMPENSATION_MESH_MAX_X; ++x)
            for (uint8_t y = 1; y < COMPENSATION_MESH_MAX_Y; ++y)
                cells_[x][y] = BedMesh::missingScanPoint;
        cells_[0][0] = BedMesh::scanGridMarker;
    }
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
    short entry(uint8_t x, uint8_t y) const { return cells_[x][y]; }
    long depthAt(long x, long y) const;
    char prepareGrid();
    void updateExtents();

    bool foldManualOffset(uint8_t slot);
    bool reportSlot(uint8_t slot, bool millimeters) const;
    BedMesh::ZOffsetResult applyZOffset(long offset, long maximumHeight);

    void restoreAtStartup(void (*progress)());
    void prepareForUse(void (*progress)() = nullptr);
    bool invalidateAllStored(void (*progress)());
    bool selectSlot(char slot);
    bool reload(void (*progress)() = nullptr);
    bool saveScannedGrid();

private:
    static unsigned int slotAddress(uint8_t slot) { return BedMesh::Storage::sectorSize * slot; }
    unsigned int activeAddress() const { return slotAddress(activeSlot()); }
    bool writeSlotSelection(uint8_t slot);
    bool finishFold(uint8_t slot);
    bool loadSector(unsigned int address, void (*progress)());
    bool saveSector(unsigned int address);
    bool printGrid(uint8_t slot, bool millimeters, bool stored) const;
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
    uint8_t slot_; // 0 = Off, 1..9 = user mesh.

};

} // namespace

