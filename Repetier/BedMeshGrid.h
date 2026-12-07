// Private implementation fragment; included only by BedMesh.cpp.
#pragma once

static inline const char* bedMeshPrefix() { return PSTR("Bed mesh "); }

static __attribute__((noinline)) void printBedMeshMessage(const char* detail) {
    Com::printF(bedMeshPrefix());
    Com::printFLN(detail);
}

static __attribute__((noinline)) void reportBedMeshField(const char* field, long value, int minimum, int maximum) {
    Com::printF(bedMeshPrefix());
    Com::printF(field, value);
    Com::printF(PSTR(", expected "), minimum);
    if (minimum != maximum)
        Com::printF(PSTR(".."), maximum);
    Com::println();
}

static inline const char* meshSizeLabel(uint8_t axis) {
    return axis == X_AXIS ? PSTR("X size ") : PSTR("Y size ");
}

static void reportInvalidMeshCoordinates() {
    printBedMeshMessage(PSTR("has invalid XY coordinates"));
}

static __attribute__((noinline)) bool requireNoScan() {
    if (!isAnyScanRunning())
        return true;
    Com::printFLN(PSTR("Finish or cancel scan first"));
    return false;
}

char WorkingBedMesh::prepareGrid() {
    // Validate the actual measured rectangle; span() clamps outside it.
    if (format() != BedMesh::scanGridMarker) {
        reportBedMeshField(PSTR("scan format "), format(), BedMesh::scanGridMarker, BedMesh::scanGridMarker);
        return -1;
    }

    if (lastIndex_[X_AXIS] >= COMPENSATION_MESH_MAX_X || lastIndex_[X_AXIS] < 2) {
        reportBedMeshField(meshSizeLabel(X_AXIS), lastIndex_[X_AXIS], 2, COMPENSATION_MESH_MAX_X - 1);
        return -1;
    }

    if (lastIndex_[Y_AXIS] >= COMPENSATION_MESH_MAX_Y || lastIndex_[Y_AXIS] < 2) {
        reportBedMeshField(meshSizeLabel(Y_AXIS), lastIndex_[Y_AXIS], 2, COMPENSATION_MESH_MAX_Y - 1);
        return -1;
    }

    for (uint8_t ix = 1; ix <= lastIndex_[X_AXIS]; ++ix)
        for (uint8_t iy = 1; iy <= lastIndex_[Y_AXIS]; ++iy)
            if (cells_[ix][iy] == BedMesh::missingScanPoint) {
                printBedMeshMessage(PSTR("has missing scan points"));
                return -1;
            }

    // Retain the existing acquisition-domain bound while format 9 is
    // still the draft's storage harness. No synthetic axis-end samples.
    const float lengthX = Printer::axisLengthMm(X_AXIS);
    const float lengthY = Printer::axisLengthMm(Y_AXIS);
    if (!(lengthX > 0.0f && lengthX < 32768.0f &&
          lengthY > 0.0f && lengthY < 32768.0f)) {
        cells_[0][0] = 0;
        return -1;
    }
    // A collapsed step coordinate is invalid even for distinct mm headers.
    if (!validCoordinates(lastIndex_[X_AXIS], lastIndex_[Y_AXIS])) {
        cells_[0][0] = 0;
        reportInvalidMeshCoordinates();
        return -1;
    }
    normalizeRawGrid();

    return 0;
}

void WorkingBedMesh::normalizeRawGrid() {
    int16_t top = INT16_MIN, bottom = INT16_MAX;
    for (uint8_t x = 1; x <= lastIndex_[X_AXIS]; ++x) {
        for (uint8_t y = 1; y <= lastIndex_[Y_AXIS]; ++y) {
            const int16_t height = signedWord(cells_[x][y]);
            if (height > top) top = height;
            if (height < bottom) bottom = height;
        }
    }
    referenceZSteps_ = top;
    reliefSteps_ = uint16_t(int32_t(top) - bottom);
    // Reuse the one raw array. The entire signed16 relief fits unsigned16.
    for (uint8_t x = 1; x <= lastIndex_[X_AXIS]; ++x)
        for (uint8_t y = 1; y <= lastIndex_[Y_AXIS]; ++y)
            cells_[x][y] = uint16_t(int32_t(top) - signedWord(cells_[x][y]));
    cells_[0][0] = BedMesh::Storage::formatVersion;
}

bool WorkingBedMesh::shiftFits(long deltaZ) const {
    // Preserve the format-9 absolute-height admission until its replacement.
    return deltaZ >= INT16_MIN - long(lowestZSteps()) &&
           deltaZ < INT16_MAX - long(referenceZSteps_);
}

__attribute__((noinline)) void WorkingBedMesh::shiftDepths(long deltaZ) {
    // Uniform shifts never change the measured shape or its relief.
    referenceZSteps_ = short(long(referenceZSteps_) + deltaZ);
}

