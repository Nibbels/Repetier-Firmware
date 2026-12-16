#pragma once
#include <stdint.h>

namespace PartFanControl {
// Timer0 COMPB: 512 us diagnostic per serviced event. A fan start is
// independent of its steady-state modulation and cannot be renewed by edits.
constexpr uint16_t KickTicks = 196; // 100.352 ms
constexpr bool validCarrier(uint8_t c) {
    return c <= 3 || c == 7;
}
constexpr bool validRange(uint8_t minimum, uint8_t maximum) {
    return minimum != 0 && minimum < maximum;
}
inline uint8_t nextCarrier(uint8_t c, bool forward) {
    if (forward) return c < 3 ? c + 1 : c == 3 ? 7 : 0;
    return c == 0 ? 7 : c == 7 ? 3 : c - 1;
}
inline uint8_t scale(uint8_t speed, uint8_t minimum, uint8_t maximum) {
    // At most 254*254, including the full uint8_t range, fits uint16_t.
    return speed ? minimum + uint16_t(speed - 1) * uint8_t(maximum - minimum) / 254 : 0;
}
}
