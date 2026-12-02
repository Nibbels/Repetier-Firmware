// Private implementation fragment; included only by BedMesh.cpp.
#ifndef BED_MESH_GRID_H
#define BED_MESH_GRID_H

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

static void reportBedMeshSlot(long slot) {
    reportBedMeshField(PSTR("slot "), slot, 1, EEPROM_MAX_HEAT_BED_SECTORS);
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
    short x;
    short y;

    // perform some safety checks first
    if (cells_[0][0] != BedMesh::scanGridMarker) {
        reportBedMeshField(PSTR("scan format "), cells_[0][0], BedMesh::scanGridMarker, BedMesh::scanGridMarker);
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

    for (uint8_t ix = 2; ix <= lastIndex_[X_AXIS]; ++ix)
        for (uint8_t iy = 2; iy <= lastIndex_[Y_AXIS]; ++iy)
            if (cells_[ix][iy] == BedMesh::missingScanPoint) {
                printBedMeshMessage(PSTR("has missing scan points"));
                return -1;
            }

    // Padding stores the machine extents as signed16 millimetres.
    // Reject an unrepresentable scan grid, not the general motion setting.
    const float lengthX = Printer::axisLengthMm(X_AXIS);
    const float lengthY = Printer::axisLengthMm(Y_AXIS);
    if (!(lengthX > 0.0f && lengthX < 32768.0f &&
          lengthY > 0.0f && lengthY < 32768.0f)) {
        cells_[0][0] = 0;
        return -1;
    }
    const bool padLeft = cells_[2][0] > 0;
    const bool padFront = cells_[0][2] > 0;
    const bool padRight = cells_[lastIndex_[X_AXIS]][0] < short(Printer::axisLengthMm(X_AXIS));
    const bool padBack = cells_[0][lastIndex_[Y_AXIS]] < short(Printer::axisLengthMm(Y_AXIS));
    const int lastX = lastIndex_[X_AXIS] - !padLeft + padRight;
    const int lastY = lastIndex_[Y_AXIS] - !padFront + padBack;
    if (lastX < 2 || lastX >= COMPENSATION_MESH_MAX_X || lastY < 2 || lastY >= COMPENSATION_MESH_MAX_Y) {
        printBedMeshMessage(PSTR("padding exceeds grid size"));
        return -1;
    }

    if (padLeft) {
        // we have to fill x[1] with the values of x[2]
        cells_[1][0] = 0;
        for (y = 1; y <= lastIndex_[Y_AXIS]; y++) {
            cells_[1][y] = cells_[2][y];
        }
    } else {
        // we have to shift all x columns one index
        for (x = 1; x < lastIndex_[X_AXIS]; x++) {
            for (y = 0; y <= lastIndex_[Y_AXIS]; y++) {
                cells_[x][y] = cells_[x + 1][y];
            }
        }

        // we have one x column less now
        lastIndex_[X_AXIS]--;
    }

    if (padRight) {
        // we have to fill x[lastIndex_[X_AXIS]] with the values of x[lastIndex_[X_AXIS]-1]
        cells_[lastIndex_[X_AXIS] + 1][0] = short(Printer::axisLengthMm(X_AXIS));
        for (y = 1; y <= lastIndex_[Y_AXIS]; y++) {
            cells_[lastIndex_[X_AXIS] + 1][y] = cells_[lastIndex_[X_AXIS]][y];
        }

        // we have one x column more now
        lastIndex_[X_AXIS]++;
    } else {
        // there is nothing else to do here
    }

    if (padFront) {
        // we have to fill y[1] with the values of y[2]
        cells_[0][1] = 0;
        for (x = 1; x <= lastIndex_[X_AXIS]; x++) {
            cells_[x][1] = cells_[x][2];
        }
    } else {
        // we have to shift all y columns one index
        for (x = 0; x <= lastIndex_[X_AXIS]; x++) {
            for (y = 1; y < lastIndex_[Y_AXIS]; y++) {
                cells_[x][y] = cells_[x][y + 1];
            }
        }

        // we have one y column less now
        lastIndex_[Y_AXIS]--;
    }

    if (padBack) {
        // we have to fill y[lastIndex_[Y_AXIS]] with the values of y[lastIndex_[Y_AXIS]-1]
        cells_[0][lastIndex_[Y_AXIS] + 1] = short(Printer::axisLengthMm(Y_AXIS));
        for (x = 1; x <= lastIndex_[X_AXIS]; x++) {
            cells_[x][lastIndex_[Y_AXIS] + 1] = cells_[x][lastIndex_[Y_AXIS]];
        }

        // we have one y column more now
        lastIndex_[Y_AXIS]++;
    }

    // The final padded grid (not the raw scan indices) is the
    // interpolation domain. A collapsed cell is invalid even when its
    // millimetre headers differ.
    if (!validCoordinates(lastIndex_[X_AXIS], lastIndex_[Y_AXIS])) {
        cells_[0][0] = 0;
        reportInvalidMeshCoordinates();
        return -1;
    }
    // determine the minimal distance between extruder and heat bed
    updateExtents();
    cells_[0][0] = EEPROM_FORMAT;

    return 0;
}

void WorkingBedMesh::updateExtents() {
    short x;
    short y;
    short uMax = -32768;
    short uMin = 32767;

    for (x = 1; x <= lastIndex_[X_AXIS]; x++) {
        for (y = 1; y <= lastIndex_[Y_AXIS]; y++) {
            if (cells_[x][y] > uMax) {
                uMax = cells_[x][y];
            }
            if (cells_[x][y] < uMin) {
                uMin = cells_[x][y];
            }
        }
    }
    lowestZSteps_ = uMin;
    highestZSteps_ = uMax;
}

bool WorkingBedMesh::shiftFits(long deltaZ) const {
    // The stored format reserves INT16_MAX. A uniform shift preserves the order of the depth extrema.
    return deltaZ >= INT16_MIN - long(lowestZSteps_) &&
           deltaZ < INT16_MAX - long(highestZSteps_);
}

__attribute__((noinline)) void WorkingBedMesh::shiftDepths(long deltaZ) {
    for (uint8_t x = 1; x <= lastIndex_[X_AXIS]; ++x)
        for (uint8_t y = 1; y <= lastIndex_[Y_AXIS]; ++y)
            cells_[x][y] = short(cells_[x][y] + deltaZ);
    highestZSteps_ = short(highestZSteps_ + deltaZ);
    lowestZSteps_ = short(lowestZSteps_ + deltaZ);
}

bool WorkingBedMesh::alignThermalDepth(long target) {
    // The prepared grid bounds the interpolated depth. Keep the difference in the wide domain.
    if (!available() || target < INT16_MIN || target >= INT16_MAX)
        return false;
    const long deltaZ = target - getZMeshDepth_CurrentXY();
    if (!shiftFits(deltaZ))
        return false;
    shiftDepths(deltaZ);
    return true;
}

__attribute__((noinline)) bool WorkingBedMesh::ensureAvailable() {
    if (!available())
        prepareForUse();
    return available();
}

WorkingBedMesh::ShiftResult WorkingBedMesh::shiftWorking(long deltaZ, float stepsPerMm, bool transfer, long& newTop) {
    if (!shiftFits(deltaZ))
        return ShiftResult::Overflow;

    newTop = long(highestZSteps_) + deltaZ;
    const auto& probe = ::Calibration::probeSettings();
    if (newTop > long(stepsPerMm * probe.startLiftMm) + probe.fastApproachSteps)
        return ShiftResult::Collision;

    shiftDepths(deltaZ);
    if (transfer)
        Printer::zOffset.beginMeshTransfer(stepsPerMm);
    dirty_ = 1;
    return ShiftResult::Applied;
}

void WorkingBedMesh::repairDeepestHole() {
    if (!ensureAvailable()) {
        Com::printFLN(Com::tError);
        updateExtents();
        return;
    }

    long deepest = 0;
    uint8_t peakX = 0, peakY = 0;
    const uint8_t lastX = lastIndex_[X_AXIS], lastY = lastIndex_[Y_AXIS];
    for (uint8_t x = 1; x <= lastX; ++x) {
        const uint8_t firstNeighborX = x > 1 ? x - 1 : x;
        const uint8_t lastNeighborX = x < lastX ? x + 1 : x;
        for (uint8_t y = 1; y <= lastY; ++y) {
            const uint8_t firstNeighborY = y > 1 ? y - 1 : y;
            const uint8_t lastNeighborY = y < lastY ? y + 1 : y;
            const short center = cells_[x][y];
            long heights = -long(center);
            uint8_t neighbors = 0;
            for (uint8_t xx = firstNeighborX; xx <= lastNeighborX; ++xx)
                for (uint8_t yy = firstNeighborY; yy <= lastNeighborY; ++yy) {
                    heights += cells_[xx][yy];
                    ++neighbors;
                }
            --neighbors; // Exclude the center.
            if (neighbors <= 3)
                continue;
            // At most eight int16_t depths. Binary32 division on this
            // domain cannot round across an integer truncation boundary.
            const long depth = heights / neighbors - center;
            if (depth > deepest) {
                deepest = depth;
                peakX = x;
                peakY = y;
            }
        }
    }

    if (deepest > 100) {
        cells_[peakX][peakY] += deepest;
        Com::printFLN(PSTR("Hole filled to [steps] "), cells_[peakX][peakY]);
        dirty_ = 1;
    } else {
        Com::printFLN(PSTR("No hole repair needed, depth [steps] "), deepest);
    }
    updateExtents();
}

void WorkingBedMesh::flatten() {
    discardMeshOffsetTransfer();
    if (ensureAvailable()) {
        for (uint8_t x = 1; x <= lastIndex_[X_AXIS]; ++x)
            for (uint8_t y = 1; y <= lastIndex_[Y_AXIS]; ++y)
                cells_[x][y] = 0;
        dirty_ = 1;
        printBedMeshMessage(PSTR("flattened"));
    } else {
        Com::printFLN(Com::tError);
    }
    updateExtents();
}

#endif // BED_MESH_GRID_H
