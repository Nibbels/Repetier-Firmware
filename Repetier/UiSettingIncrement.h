#pragma once

#include <stdint.h>
#include "RMathBounds.h"

namespace UiSettingIncrement {
// Keep one linked copy of each operation for the many cold panel actions.
// The panel supplies a signed 8-bit increment and nonnegative steps.
// A uint16_t step times any such increment fits int32_t, including -128.
// Compute in that wider domain before clamping to the destination range.
__attribute__((noinline, noclone)) inline int32_t integer(int32_t value, int8_t increment, uint16_t step,
                       int32_t minimum, int32_t maximum) {
    const int32_t delta = int32_t(increment) * int32_t(step);
    if (delta > 0 && value > INT32_MAX - delta) return maximum;
    if (delta < 0 && value < INT32_MIN - delta) return minimum;
    return RMath::clamp(value + delta, minimum, maximum);
}

__attribute__((noinline, noclone)) inline float real(float value, int8_t increment, float step,
                  float minimum, float maximum) {
    return RMath::clamp(value + increment * step, minimum, maximum);
}

} // namespace UiSettingIncrement
