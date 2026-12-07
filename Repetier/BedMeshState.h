// Private implementation of the single working bed mesh.
#pragma once
#include "BedMeshProfileStore.h"

namespace {

struct MeshSpan;

class WorkingBedMesh {
public:
    uint8_t activeSlot() const { return slot_; }
    short format() const { return signedWord(cells_[0][0]); }
    bool profileReady() const { return format() == BedMesh::Storage::formatVersion; }
    bool available() const { return slot_ && profileReady(); }
    bool normalized() const { return profileReady() || format() == BedMesh::preparedGridMarker; }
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
    // Reconstruct absolute diagnostic values from the calibrated reference.
    short entry(uint8_t x, uint8_t y) const {
        return x && y && normalized()
            ? short(int32_t(referenceZSteps_) - cells_[x][y])
            : signedWord(cells_[x][y]);
    }
    // Canonical format-10 payload: measured X, measured Y, x-major shape.
    uint16_t profileWord(uint16_t index) const {
        const auto cell = profileIndex(index);
        return cells_[cell.x][cell.y];
    }
    uint16_t word(uint16_t index) const { return profileWord(index); }
    // Store sink: geometry stays unpublished until verified load and
    // the profile owner's offset/admission commit have both succeeded.
    bool begin(const BedMeshProfile::Header& header);
    bool word(uint16_t index, uint16_t value);
    bool finish();
    template<class IO>
    BedMeshProfile::Result readVerifiedProfile(BedMeshProfile::Store<IO>& store, uint8_t slot,
                                               BedMeshProfile::Verified& result) {
        clearWorking();
        const auto status = store.load(slot, *this, result);
        if (status != BedMeshProfile::Result::Ok) clearWorking();
        return status;
    }
    // Caller has verified the header and admitted its paired offset.
    void publishVerifiedGeometry(uint8_t slot) {
        slot_ = slot;
        cells_[0][0] = BedMesh::Storage::formatVersion;
    }
    long shapeCorrectionAt(long x, long y) const;
    long depthAt(long x, long y) const { return referenceZSteps_ + shapeCorrectionAt(x, y); }
    char prepareGrid();
    // Only call for a complete, validated rectangle of signed raw words.
    void normalizeRawGrid();

    bool foldManualOffset(uint8_t slot);
    bool reportSlot(uint8_t slot, bool millimeters) const;
    BedMesh::ZOffsetResult applyZOffset(long measuredReference, uint8_t learningPercent, long maximumHeight);
    bool setManualOffset(int32_t micrometers);
    bool adjustManualOffset(int16_t deltaMicrometers);

    void restoreAtStartup(void (*progress)());
    bool invalidateAllStored(void (*progress)());
    bool selectSlot(char slot);
    bool reload(void (*progress)() = nullptr);
    bool saveScannedGrid();

private:
    struct ProfileCell { uint8_t x, y; };
    ProfileCell profileIndex(uint16_t index) const {
        const uint8_t nx = lastIndex_[X_AXIS], ny = lastIndex_[Y_AXIS];
        if (index < nx) return {uint8_t(index + 1), 0};
        index -= nx;
        if (index < ny) return {0, uint8_t(index + 1)};
        index -= ny;
        return {uint8_t(index / ny + 1), uint8_t(index % ny + 1)};
    }
    static int16_t signedWord(uint16_t bits) {
        return bits <= INT16_MAX ? int16_t(bits) : int16_t(-1 - int32_t(UINT16_MAX - bits));
    }
    static unsigned int slotAddress(uint8_t slot) { return BedMeshProfile::slotAddress(slot); }
    unsigned int activeAddress() const { return slotAddress(activeSlot()); }
    bool loadSector(unsigned int address, void (*progress)());
    bool saveSector(unsigned int address);
    bool printGrid(uint8_t slot, bool millimeters, bool stored) const;
    bool referenceFits(int32_t fine, int32_t& steps) const;
    bool saveProfileOffset(const BedMeshProfile::Offset& offset, int16_t sense);
    void abandonProfile();
    bool publishProfile(const BedMeshProfile::Verified& profile, int16_t sense);
    BedMeshProfile::Header currentHeader() const;
    bool invalidateStoredMarkers(void (*progress)());
    float coordinateSteps(uint8_t axis, uint8_t index, float stepsPerMm) const;
    bool validCoordinates(uint8_t lastX, uint8_t lastY) const;
    MeshSpan span(uint8_t axis, long position) const;

    static_assert(2UL * (COMPENSATION_MESH_MAX_X * COMPENSATION_MESH_MAX_Y - 1)
                  <= BedMeshProfile::payloadCapacity, "Mesh exceeds profile sector");
    uint16_t cells_[COMPENSATION_MESH_MAX_X][COMPENSATION_MESH_MAX_Y];
    uint8_t lastIndex_[2];
    int16_t referenceZSteps_;
    uint16_t reliefSteps_;
    uint32_t payloadCrc_;
    uint8_t slot_; // 0 = Off, 1..9 = user mesh.

};

} // namespace

