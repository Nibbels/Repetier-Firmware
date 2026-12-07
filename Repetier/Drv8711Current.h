#pragma once

// Caller includes the resolved board configuration first. These are physical
// current codes, in X/Y/Z/E0/E1 order, not amperes. Board configuration owns
// the electrical choices; the driver owns the single read interface.
// Inline function-local static tables have one program-wide entity each.
// Keep them in flash on AVR, including the cold EEPROM validation path.
#include "Drv8711.h"
#ifdef __AVR__
#include <avr/pgmspace.h>
#endif

namespace Drv8711 {
constexpr uint8_t minimumCurrent{MOTOR_CURRENT_MIN};

inline uint8_t maximumCurrent(uint8_t axis) {
    static constexpr uint8_t values[]
#ifdef __AVR__
        PROGMEM
#endif
        = MOTOR_CURRENT_MAX;
    static_assert(sizeof(values) == channelCount, "five physical current limits");
#ifdef __AVR__
    return pgm_read_byte(values + axis);
#else
    return values[axis];
#endif
}

inline uint8_t factoryCurrent(uint8_t axis) {
    static constexpr uint8_t values[]
#ifdef __AVR__
        PROGMEM
#endif
        = MOTOR_CURRENT_NORMAL;
    static_assert(sizeof(values) == channelCount, "five physical factory currents");
#ifdef __AVR__
    return pgm_read_byte(values + axis);
#else
    return values[axis];
#endif
}
} // namespace Drv8711
