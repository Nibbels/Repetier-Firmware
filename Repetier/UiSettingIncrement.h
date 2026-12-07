#pragma once

#include <stdint.h>
#include "RMathBounds.h"

namespace UiSettingIncrement {
// The panel supplies a signed 8-bit increment and nonnegative steps.
// A uint16_t step times any such increment fits int32_t, including -128.
// Compute in that wider domain before clamping to the destination range.
inline int32_t integer(int32_t value, int8_t increment, uint16_t step,
                       int32_t minimum, int32_t maximum) {
    const int32_t delta = int32_t(increment) * int32_t(step);
    if (delta > 0 && value > INT32_MAX - delta) return maximum;
    if (delta < 0 && value < INT32_MIN - delta) return minimum;
    return RMath::clamp(value + delta, minimum, maximum);
}

inline float real(float value, int8_t increment, float step,
                  float minimum, float maximum) {
    return RMath::clamp(value + increment * step, minimum, maximum);
}

// Inactivity durations have a zero lower bound. Keep subtraction and
// addition in range even for a duration initially above the menu maximum.
inline uint32_t timeout(uint32_t value, int8_t increment, uint16_t step,
                        uint32_t maximum) {
    const int32_t delta = int32_t(increment) * int32_t(step);
    if (delta < 0) {
        const uint32_t amount = uint32_t(-delta);
        if (value <= amount) return 0;
        value -= amount;
    } else {
        const uint32_t amount = uint32_t(delta);
        if (value >= maximum || amount > maximum - value) return maximum;
        value += amount;
    }
    return RMath::clamp(value, uint32_t(0), maximum);
}
} // namespace UiSettingIncrement
