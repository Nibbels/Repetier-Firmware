#ifndef SCAN_APPROACH_BUDGET_H
#define SCAN_APPROACH_BUDGET_H
#include <stdint.h>

namespace Calibration {

// Owner's provisional design limits, not a measured stiffness guarantee.
// 131072 digits/mm is the historical Digit-Z displacement model.
// Keep 512 digits (about 4 um in that model) unspent for uncertainty.
// Even with zero preload do not command more than 60 um per decision.
constexpr int32_t approachDigitCeiling = 8000;
constexpr int32_t approachDigitReserve = 512;

inline int32_t approachStepBudget(float stepsPerMm, int16_t digits, int32_t requested) {
    if (!(stepsPerMm > 0.0f && stepsPerMm <= 1000000.0f) || requested <= 0)
        return 0;
    const int32_t magnitude = digits < 0 ? -int32_t(digits) : int32_t(digits);
    const int32_t remaining = approachDigitCeiling - approachDigitReserve - magnitude;
    if (remaining <= 0)
        return 0;
    // The denominator is a power of two. The reserve also makes the
    // calculated travel strictly less than 60 um for all accepted inputs.
    const int32_t available = int32_t(stepsPerMm * (float(remaining) / 131072.0f));
    return available < requested ? available : requested;
}

} // namespace Calibration
#endif
