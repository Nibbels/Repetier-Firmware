// Private implementation fragment; included only by BedMesh.cpp.
#pragma once

namespace {
struct MeshSpan {
    uint8_t low, high;
    uint32_t distance, width;

    long depth(long lowDepth, long highDepth) const {
        return lowDepth + BedCompensation::scaledDelta(int32_t(highDepth-lowDepth), distance, width);
    }
};
} // namespace

// Share the actual binary32 coordinate calculation between admission and
// interpolation. Never validate a host long (which can be wider than AVR).
inline float WorkingBedMesh::coordinateSteps(uint8_t axis, uint8_t index, float stepsPerMm) const {
    const int16_t mm = signedWord(axis == X_AXIS ? cells_[index][0] : cells_[0][index]);
    return float(mm) * stepsPerMm;
}

inline bool WorkingBedMesh::validCoordinates(uint8_t lastX, uint8_t lastY) const {
    for (uint8_t axis = X_AXIS; axis <= Y_AXIS; ++axis) {
        const float steps = Printer::stepsPerMm(axis);
        if (!(steps > 0.0f)) return false;
        const uint8_t last = axis == X_AXIS ? lastX : lastY;
        int32_t previous = 0;
        for (uint8_t i = 1; i <= last; ++i) {
            const float scaled = coordinateSteps(axis, i, steps);
            // Upper bound is exclusive: binary32 rounds INT32_MAX up.
            if (!(scaled >= -2147483648.0f && scaled < 2147483648.0f)) return false;
            const int32_t current = int32_t(scaled);
            if (i != 1 && current <= previous) return false;
            previous = current;
        }
    }
    return true;
}

MeshSpan WorkingBedMesh::span(uint8_t axis, long position) const {
    const float stepsPerMm = Printer::stepsPerMm(axis);
    const auto coordinate = [this, axis, stepsPerMm](uint8_t index) {
        // Only admitted coordinates reach interpolation.
        return int32_t(coordinateSteps(axis, index, stepsPerMm));
    };

    uint8_t low = 1;
    long start = coordinate(low);
    if (position > start) {
        for (uint8_t high = 2; high <= lastIndex_[axis]; ++high) {
            const long end = coordinate(high);
            if (position <= end)
                return {low, high, uint32_t(position) - uint32_t(start), uint32_t(end) - uint32_t(start)};
            low = high;
            start = end;
        }
    }
    return {low, low, 0, 0};
}

long WorkingBedMesh::shapeCorrectionAt(long x, long y) const {
    const auto column = span(X_AXIS, x);
    const auto row = span(Y_AXIS, y);
    // Convert before subtracting: unsigned relief can span 65535 steps,
    // and AVR int is only 16 bits. X-then-Y truncation stays unchanged.
    const long front = column.depth(-long(cells_[column.low][row.low]), -long(cells_[column.high][row.low]));
    const long back = column.depth(-long(cells_[column.low][row.high]), -long(cells_[column.high][row.high]));
    return row.depth(front, back);
}

