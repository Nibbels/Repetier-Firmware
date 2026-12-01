// Private implementation fragment; included only by BedMatrix.cpp.
#ifndef BED_MATRIX_INTERPOLATION_H
#define BED_MATRIX_INTERPOLATION_H

namespace {
struct MatrixSpan {
    uint8_t low, high;
    uint32_t distance, width;

    long depth(long lowDepth, long highDepth) const {
        return lowDepth + BedCompensation::scaledDelta(int32_t(highDepth-lowDepth), distance, width);
    }
};

// Share the actual binary32 coordinate calculation between admission and
// interpolation. Never validate a host long (which can be wider than AVR).
inline float matrixCoordinate(uint8_t axis, uint8_t index, float stepsPerMm) {
    const int16_t mm = axis == X_AXIS ? g_ZCompensationMatrix[index][0] : g_ZCompensationMatrix[0][index];
    return float(mm) * stepsPerMm;
}

inline bool validMatrixCoordinates(uint8_t lastX, uint8_t lastY) {
    for (uint8_t axis = X_AXIS; axis <= Y_AXIS; ++axis) {
        const float steps = Printer::stepsPerMm(axis);
        if (!(steps > 0.0f)) return false;
        const uint8_t last = axis == X_AXIS ? lastX : lastY;
        int32_t previous = 0;
        for (uint8_t i = 1; i <= last; ++i) {
            const float scaled = matrixCoordinate(axis, i, steps);
            // Upper bound is exclusive: binary32 rounds INT32_MAX up.
            if (!(scaled >= -2147483648.0f && scaled < 2147483648.0f)) return false;
            const int32_t current = int32_t(scaled);
            if (i != 1 && current <= previous) return false;
            previous = current;
        }
    }
    return true;
}

MatrixSpan matrixSpan(uint8_t axis, long position) {
    const float stepsPerMm = Printer::stepsPerMm(axis);
    const auto coordinate = [axis, stepsPerMm](uint8_t index) {
        // Only admitted coordinates reach interpolation.
        return int32_t(matrixCoordinate(axis, index, stepsPerMm));
    };

    uint8_t low = 1;
    long start = coordinate(low);
    if (position > start) {
        for (uint8_t high = 2; high <= g_uZMatrixMax[axis]; ++high) {
            const long end = coordinate(high);
            if (position <= end)
                return {low, high, uint32_t(position) - uint32_t(start), uint32_t(end) - uint32_t(start)};
            low = high;
            start = end;
        }
    }
    return {low, low, 0, 0};
}
} // namespace

static long getZMatrixDepth(long x, long y) {
    const auto column = matrixSpan(X_AXIS, x);
    const auto row = matrixSpan(Y_AXIS, y);
    const long front = column.depth(g_ZCompensationMatrix[column.low][row.low], g_ZCompensationMatrix[column.high][row.low]);
    const long back = column.depth(g_ZCompensationMatrix[column.low][row.high], g_ZCompensationMatrix[column.high][row.high]);
    return row.depth(front, back);
}

#endif // BED_MATRIX_INTERPOLATION_H
