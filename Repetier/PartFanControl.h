#ifndef RF_PART_FAN_CONTROL_H
#define RF_PART_FAN_CONTROL_H
#include <stdint.h>

namespace PartFanControl {
// Timer0 COMPB: 256 us nominal per serviced event. A fan start is
// independent of its steady-state modulation and cannot be renewed by edits.
constexpr uint16_t KickTicks = 391; // 100.096 ms
constexpr bool validCarrier(uint8_t c) {
    return c <= 3 || c == 5 || c == 7;
}
constexpr bool validRange(uint8_t minimum, uint8_t maximum) {
    return minimum != 0 && minimum < maximum;
}
inline uint8_t nextCarrier(uint8_t c, bool forward) {
    if (forward) return c == 7 ? 0 : c < 3 ? c + 1 : c + 2;
    return c == 0 ? 7 : c <= 3 ? c - 1 : c - 2;
}
inline uint8_t scale(uint8_t speed, uint8_t minimum, uint8_t maximum) {
    // At most 254*254, including the full uint8_t range, fits uint16_t.
    return speed ? minimum + uint16_t(speed - 1) * uint8_t(maximum - minimum) / 254 : 0;
}
}
#endif
