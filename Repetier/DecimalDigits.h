#pragma once

#include <stdint.h>
#ifdef __AVR__
#include <avr/pgmspace.h>
#endif

namespace DecimalDigits {
inline uint32_t place(uint8_t exponent) {
#ifdef __AVR__
    static const uint32_t values[] PROGMEM =
#else
    static const uint32_t values[] =
#endif
        {1,10,100,1000,10000,100000UL,1000000UL,10000000UL,100000000UL,1000000000UL};
#ifdef __AVR__
    return pgm_read_dword(&values[exponent]);
#else
    return values[exponent];
#endif
}

// Append the decimal representation to [out,end). Overflow leaves its leading
// digits in the available space. A complete value returns the first free byte.
inline char* append(char* out, char* end, uint32_t value) {
    uint8_t exponent = value > UINT16_MAX ? 9 : 4;
    bool started = false;
    for (;;) {
        const uint32_t divisor = place(exponent);
        uint8_t digit = 0;
        while (value >= divisor) { value -= divisor; ++digit; }
        if (digit || started || !exponent) {
            if (out == end) return nullptr;
            *out++ = char('0' + digit);
            started = true;
        }
        if (!exponent--) return out;
    }
}

// For a finite binary32 fractional remainder in [0,1), return its next
// decimal character and retain the remainder for the next digit. Rounding
// and exceptional-value policy belong to the caller, not to digit generation.
inline char nextFractionDigit(float& remainder) {
    remainder *= 10.0;
    const uint8_t digit = static_cast<uint8_t>(remainder);
    remainder -= digit;
    return char('0' + digit);
}
}
