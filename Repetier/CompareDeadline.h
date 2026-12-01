#ifndef RF_TASK0032_COMPARE_DEADLINE_H
#define RF_TASK0032_COMPARE_DEADLINE_H

#include <stdint.h>

// Timer1 CTC compare values are inclusive (TOP + 1 elapsed ticks).
// A nonzero remainder designates a service-only vector, not a nominal
// slot. No nominal work, idle-relax tick, or profile update is consumed.
struct CompareDeadline {
    static constexpr uint16_t longThreshold = 65280;
    static constexpr uint16_t longChunk = 32768;
    static uint16_t firstTop(uint32_t nominalTop, uint32_t correctionTop) {
        uint16_t top = nominalTop < longThreshold ? uint16_t(nominalTop) : longChunk;
        if (correctionTop && correctionTop < top)
            top = uint16_t(correctionTop);
        return top;
    }
    static uint32_t remaining(uint32_t nominalTop, uint16_t programmedTop, bool pending) {
        // A flag observed after writing TOP may refer to an older compare.
        // Do not assume its entire newly programmed period elapsed.
        if (pending)
            return nominalTop + 1UL;
        return nominalTop > programmedTop ? nominalTop - programmedTop : 0;
    }
};

#endif
