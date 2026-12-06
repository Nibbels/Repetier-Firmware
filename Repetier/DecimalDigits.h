#ifndef RF_DECIMAL_DIGITS_H
#define RF_DECIMAL_DIGITS_H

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
}
#endif
