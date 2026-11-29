#pragma once
#include <stdint.h>

namespace RampArithmetic {
// Elapsed nominal ticks are a low word and a saturating epoch (0..4).
// Each update is less than 2^32 ticks; a fourth wrap alone yields a
// gain >=65536 for every nonzero scaled acceleration. A zero scaled
// acceleration (fixed guarded movement) must still give zero gain.
inline void advance(uint32_t& ticks, uint8_t& epochs, uint32_t elapsed) {
    const uint32_t before=ticks;
    ticks+=elapsed;
    if (ticks<before && epochs<4) ++epochs;
}

// Explicit AVR unsigned 16x16->32 product. GCC7 otherwise widens the
// operands, calls __mulsi3 and spills live values across that call.
inline __attribute__((always_inline)) uint32_t product16(uint16_t a, uint16_t b) {
#ifdef __AVR__
    uint32_t p;
    asm volatile(
        "mul %A1,%A2\n\t"
        "mov %A0,r0\n\t"
        "mov %B0,r1\n\t"
        "mul %B1,%B2\n\t"
        "mov %C0,r0\n\t"
        "mov %D0,r1\n\t"
        "mul %A1,%B2\n\t"
        "add %B0,r0\n\t"
        "adc %C0,r1\n\t"
        "clr r0\n\t"
        "adc %D0,r0\n\t"
        "mul %B1,%A2\n\t"
        "add %B0,r0\n\t"
        "adc %C0,r1\n\t"
        "clr r0\n\t"
        "adc %D0,r0\n\t"
        "clr r1\n\t"
        : "=&r"(p) : "r"(a), "r"(b) : "r0", "r1", "cc");
    return p;
#else
    return uint32_t(a)*b;
#endif
}

// Each admitted group advances at most 20 nominal periods. Keep the
// narrow multiplier explicit on AVR instead of a generic 32x32 call.
inline __attribute__((always_inline)) uint32_t periodProduct(uint32_t period, uint8_t slots) {
#ifdef __AVR__
    uint32_t p;
    asm volatile(
        "mul %A1,%2\n\t"
        "mov %A0,r0\n\t"
        "mov %B0,r1\n\t"
        "mul %B1,%2\n\t"
        "add %B0,r0\n\t"
        "mov %C0,r1\n\t"
        "clr r0\n\t"
        "adc %C0,r0\n\t"
        "mul %C1,%2\n\t"
        "add %C0,r0\n\t"
        "mov %D0,r1\n\t"
        "clr r0\n\t"
        "adc %D0,r0\n\t"
        "mul %D1,%2\n\t"
        "add %D0,r0\n\t"
        "clr r1\n\t"
        : "=&r"(p) : "r"(period), "r"(slots) : "r0", "r1", "cc");
    return p;
#else
    return period*slots;
#endif
}

// Exact min(65535, floor((elapsed>>8)*acceleration/1024)).
// Split at bit 16. The high-high term alone saturates. If only one
// high half is nonzero, its cross product contributes to the upper
// half of the 32-bit low product. Compare *before* narrowing/adding.
// The final upper half is at most 1023, so only 16-bit shifts remain.
inline __attribute__((noinline)) uint16_t gain(uint32_t ticks, uint32_t acceleration, uint8_t epochs) {
    const uint16_t tl=uint16_t(ticks>>8), al=uint16_t(acceleration);
    const uint16_t th=uint16_t(ticks>>24) | (uint16_t(epochs)<<8);
    const uint16_t ah=uint16_t(acceleration>>16);
    if (th && ah) return UINT16_MAX;
    uint16_t cross=0;
    if (th || ah) {
        const uint32_t wide=th ? product16(th,al) : product16(ah,tl);
        if (wide>=1024) return UINT16_MAX;
        cross=uint16_t(wide);
    }
    const uint32_t low=product16(tl,al);
    const uint16_t high=uint16_t(low>>16);
    if (high>=uint16_t(1024-cross)) return UINT16_MAX;
    return uint16_t((high+cross)<<6) | (uint8_t(low>>8)>>2);
}

inline uint16_t accelerate(uint16_t start, uint16_t maximum, uint16_t increment) {
    return increment >= uint16_t(maximum-start) ? maximum : uint16_t(start+increment);
}
inline uint16_t decelerate(uint16_t peak, uint16_t exit, uint16_t decrement) {
    return peak<=exit || decrement>=uint16_t(peak-exit) ? exit : uint16_t(peak-decrement);
}
} // namespace RampArithmetic
