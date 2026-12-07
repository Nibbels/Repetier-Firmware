// Private implementation of the single working bed mesh.
#pragma once

namespace {

struct MeshSpan;

class WorkingBedMesh {
public:
    uint8_t activeSlot() const { return slot_; }
    short format() const { return signedWord(cells_[0][0]); }
    bool available() const { return format() == BedMesh::Storage::formatVersion; }
    int32_t highestZSteps() const { return referenceZSteps_; }
    short lowestZSteps() const { return short(int32_t(referenceZSteps_) - reliefSteps_); }
    uint16_t reliefSteps() const { return reliefSteps_; }

    void clearWorking();
    void beginScanGrid() {
        clearWorking();
        // Raw 0 is a genuine contact coordinate, not an unwritten cell.
        for (uint8_t x = 1; x < COMPENSATION_MESH_MAX_X; ++x)
            for (uint8_t y = 1; y < COMPENSATION_MESH_MAX_Y; ++y)
                cells_[x][y] = BedMesh::missingScanPoint;
        cells_[0][0] = uint16_t(BedMesh::scanGridMarker);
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
    // Raw scan cells and XY coordinates are signed words. An admitted
    // mesh stores unsigned depths relative to its highest point (zero).
    // Preserve the absolute diagnostic/accessor contract for format 9.
    short entry(uint8_t x, uint8_t y) const {
        return x && y && available()
            ? short(int32_t(referenceZSteps_) - cells_[x][y])
            : signedWord(cells_[x][y]);
    }
    // Canonical format-10 payload: measured X, measured Y, x-major shape.
    uint16_t profileWord(uint16_t index) const {
        const uint8_t nx = lastIndex_[X_AXIS], ny = lastIndex_[Y_AXIS];
        if (index < nx) return cells_[index + 1][0];
        index -= nx;
        if (index < ny) return cells_[0][index + 1];
        index -= ny;
        return cells_[index / ny + 1][index % ny + 1];
    }
    long shapeCorrectionAt(long x, long y) const;
    long depthAt(long x, long y) const { return referenceZSteps_ + shapeCorrectionAt(x, y); }
    char prepareGrid();
    // Only call for a complete, validated rectangle of signed raw words.
    void normalizeRawGrid();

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
    static int16_t signedWord(uint16_t bits) {
        return bits <= INT16_MAX ? int16_t(bits) : int16_t(-1 - int32_t(UINT16_MAX - bits));
    }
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

    uint16_t cells_[COMPENSATION_MESH_MAX_X][COMPENSATION_MESH_MAX_Y];
    uint8_t lastIndex_[2];
    int16_t referenceZSteps_;
    uint16_t reliefSteps_;
    uint8_t slot_; // 0 = Off, 1..9 = user mesh.

};

} // namespace

