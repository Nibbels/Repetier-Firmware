#ifndef BED_COMPENSATION_H
#define BED_COMPENSATION_H

#include <stdint.h>

namespace BedCompensation {
struct Geometry {
    int32_t nominalZSteps;
    int32_t fadeStartSteps;
    int32_t fadeEndSteps;
    int32_t previousLayerSteps;
    int32_t currentLayerSteps;
    int32_t matrixTopSteps;
};

struct Result {
    int32_t zCorrectionSteps;
    float extraExtrusionPerStep;
};

// Exact truncation toward zero for two signed16 depths and an ordered
// coordinate interval. The 16x16 product is sufficient in normal cells;
// the full-width coordinate domain needs a 48-bit numerator.
inline int32_t scaledDelta(int32_t delta, uint32_t distance, uint32_t width) {
    if (!width || !delta || !distance) return 0;
    const uint32_t magnitude = delta < 0 ? uint32_t(-delta) : uint32_t(delta);
    const uint32_t scaled = distance <= UINT16_MAX
        ? (magnitude * distance) / width
        : uint32_t((uint64_t(magnitude) * distance) / width);
    return delta < 0 ? -int32_t(scaled) : int32_t(scaled);
}

inline float extrusionRatio(int32_t riseSteps, uint32_t spanSteps) {
    return riseSteps > 0 && spanSteps ? float(riseSteps) / float(spanSteps) : 0.0f;
}

// At a crossing, preserve the original integer-products-then-float
// operation order without the signed32 overflow. The ordered differences
// are unsigned even if the previous nominal layer was below zero.
inline float crossingRatio(int32_t rise, uint32_t fadeSpan,
                           uint32_t overlap, uint32_t layerSpan) {
    return rise > 0 && fadeSpan && layerSpan
        ? float(uint64_t(uint32_t(rise)) * overlap) /
          float(uint64_t(fadeSpan) * layerSpan)
        : 0.0f;
}

// The matrix reader supplies the local bed height only when the active region needs it.
template <typename MatrixReader>
Result calculate(const Geometry& geometry, MatrixReader readMatrixDepth) {
    constexpr int32_t zeroZClearanceSteps = 13;
    const int32_t z = geometry.nominalZSteps;
    if (z < 0)
        return {geometry.matrixTopSteps + zeroZClearanceSteps, 0.0f};

    if (z >= geometry.fadeEndSteps) {
        float extraExtrusion = 0.0f;
        if (geometry.previousLayerSteps < geometry.fadeEndSteps && geometry.fadeEndSteps <= geometry.currentLayerSteps) {
            const int32_t rise = geometry.matrixTopSteps - readMatrixDepth();
            const uint32_t overlap = uint32_t(geometry.fadeEndSteps) - uint32_t(geometry.previousLayerSteps);
            const uint32_t layerSpan = uint32_t(geometry.currentLayerSteps) - uint32_t(geometry.previousLayerSteps);
            const uint32_t fadeSpan = uint32_t(geometry.fadeEndSteps) - uint32_t(geometry.fadeStartSteps);
            extraExtrusion = crossingRatio(rise, fadeSpan, overlap, layerSpan);
        }
        return {geometry.matrixTopSteps, extraExtrusion};
    }

    const int32_t bedDepth = readMatrixDepth();
    if (z <= geometry.fadeStartSteps)
        return {bedDepth + (z == 0 ? zeroZClearanceSteps : 0), 0.0f};

    const uint32_t fadeSpan = uint32_t(geometry.fadeEndSteps) - uint32_t(geometry.fadeStartSteps);
    const int32_t localDelta = bedDepth - geometry.matrixTopSteps;
    const uint32_t remainingFade = uint32_t(geometry.fadeEndSteps) - uint32_t(z);
    const int32_t correction = geometry.matrixTopSteps + scaledDelta(localDelta, remainingFade, fadeSpan);

    // At the first crossing only the part of the layer inside the fade stretches.
    const int32_t rise = geometry.matrixTopSteps - bedDepth;
    if (geometry.previousLayerSteps < geometry.fadeStartSteps && geometry.fadeStartSteps < geometry.currentLayerSteps)
        return {correction, crossingRatio(rise, fadeSpan,
            uint32_t(geometry.currentLayerSteps) - uint32_t(geometry.fadeStartSteps),
            uint32_t(geometry.currentLayerSteps) - uint32_t(geometry.previousLayerSteps))};
    return {correction, extrusionRatio(rise, fadeSpan)};
}

inline int32_t digitZSteps(float digits, float stepsPerMm) {
    // Use the magnitude for either sensor polarity and the calibrated 2^17 divisor.
    const int32_t scaledForce = int32_t(digits * stepsPerMm);
    const uint32_t magnitude = scaledForce < 0 ? 0U - uint32_t(scaledForce) : uint32_t(scaledForce);
    const int32_t steps = magnitude >> 17;
    constexpr int32_t maxDigitZSteps = 600;
    return steps > maxDigitZSteps ? maxDigitZSteps : steps;
}
} // namespace BedCompensation

#endif // BED_COMPENSATION_H
