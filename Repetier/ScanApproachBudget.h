#ifndef SCAN_APPROACH_BUDGET_H
#define SCAN_APPROACH_BUDGET_H
#include <stdint.h>

namespace Calibration {

// Owner's provisional design limits, not a measured stiffness guarantee.
// 131072 digits/mm is the historical Digit-Z displacement model.
// Keep 512 digits (about 4 um in that model) unspent for uncertainty.
// Use the measured point-local idle reference, without changing global
// Digit Homing. Retain the independent corrected-digit protection.
constexpr int32_t approachDigitCeiling = 8000;
constexpr int32_t approachDigitReserve = 512;
constexpr int16_t scanOverloadDigits = 10000;

inline int32_t digitMagnitude(int32_t digits) {
    return digits < 0 ? -digits : digits;
}

inline bool contactOverload(int16_t digits, int16_t idle) {
    return digitMagnitude(int32_t(digits) - idle) >= approachDigitCeiling;
}

inline int32_t approachStepBudget(float stepsPerMm, int16_t digits, int16_t idle, int32_t requested) {
    if (!(stepsPerMm > 0.0f && stepsPerMm <= 1000000.0f) || requested <= 0)
        return 0;
    const int32_t relativeHeadroom = approachDigitCeiling - digitMagnitude(int32_t(digits) - idle);
    const int32_t absoluteHeadroom = scanOverloadDigits - digitMagnitude(digits);
    const int32_t remaining = (relativeHeadroom < absoluteHeadroom ? relativeHeadroom : absoluteHeadroom)
                            - approachDigitReserve;
    if (remaining <= 0)
        return 0;
    // The denominator is a power of two. The reserve also makes the
    // calculated travel strictly less than 60 um for all accepted inputs.
    const int32_t available = int32_t(stepsPerMm * (float(remaining) / 131072.0f));
    return available < requested ? available : requested;
}

// Retreat is away from contact. Estimate only the loaded part of the
// displacement, leaving 128 digits for the small withdrawal steps. The approach reserve remains 512.
// A softer bed may need further iterations; no claim of measured stiffness.
constexpr int32_t coarseReleaseDigitReserve = 128;

inline int32_t coarseReleaseStep(float stepsPerMm, int16_t digits, int16_t idle) {
    if (!(stepsPerMm > 0.0f && stepsPerMm <= 1000000.0f))
        return 0;
    const int32_t load = digitMagnitude(int32_t(digits) - idle);
    if (load <= coarseReleaseDigitReserve || load >= approachDigitCeiling)
        return 0;
    return int32_t(stepsPerMm * (float(load - coarseReleaseDigitReserve) / 131072.0f));
}

} // namespace Calibration
#endif
