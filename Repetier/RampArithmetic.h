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

// Exact min(65535, floor((elapsed>>8)*acceleration/1024)).
// Split the shifted time and acceleration at bit 16. The high-high
// term, if nonzero, alone exceeds the saturation threshold 2^26.
// At most one cross product remains. If it reaches 1024, it alone
// saturates. Otherwise its contribution after >>10 is exactly 64*cross.
// Only 16x16->32 products; no wide multiplication or division.
inline __attribute__((noinline)) uint16_t gain(uint32_t ticks, uint32_t acceleration, uint8_t epochs) {
    const uint16_t tl=uint16_t(ticks>>8), al=uint16_t(acceleration);
    const uint16_t th=uint16_t(ticks>>24) | (uint16_t(epochs)<<8);
    const uint16_t ah=uint16_t(acceleration>>16);
    if (th && ah) return UINT16_MAX;
    const uint32_t cross=th ? uint32_t(th)*al : uint32_t(ah)*tl;
    if (cross>=1024) return UINT16_MAX;
    const uint32_t result=(uint32_t(tl)*al>>10)+(cross<<6);
    return result>=UINT16_MAX ? UINT16_MAX : uint16_t(result);
}

inline uint16_t accelerate(uint16_t start, uint16_t maximum, uint16_t increment) {
    return increment >= uint16_t(maximum-start) ? maximum : uint16_t(start+increment);
}
inline uint16_t decelerate(uint16_t peak, uint16_t exit, uint16_t decrement) {
    return peak<=exit || decrement>=uint16_t(peak-exit) ? exit : uint16_t(peak-decrement);
}
} // namespace RampArithmetic
