#pragma once
// Test-only original general anchored cap from d15be417 (unchanged arithmetic).
// The shipping planner has only a zero-anchor caller. Retain the general
// oracle and its independent energy/adjacent-float tests outside production.
#include "../../Repetier/MotionNumericDomain.h"
namespace Task0032Reference {
using namespace MotionNumericDomain;
// Greatest representable speed <= requested whose quantized rate is
// reachable from anchor over the segment. Prepared positive operands:
// acceleration < 1024000000, steps >= 1, maximum != 0, finite speeds.
// No wide product: only multiply after proving drop*steps < rate gap.
// The sqrt is an estimate, never the admissibility criterion.
inline __attribute__((noinline)) float referenceProfileSpeed(float anchor,float requested,float inverse,
                                                          uint16_t maximum,uint32_t acceleration,uint32_t steps) {
    if(requested<=anchor)return requested;
    const uint16_t base=quantizedProfileRate(anchor,inverse,maximum);
    const uint16_t target=quantizedProfileRate(requested,inverse,maximum);
    if(target<=base)return requested;
    const uint32_t base2=uint32_t(base)*base;
    const uint32_t gap=uint32_t(target)*target-base2;
    const uint32_t drop=acceleration<<1;
    if(drop>=gap || steps>(gap-1)/drop)return requested;
    const uint32_t energy=base2+drop*steps;

    // Positive finite binary32 bit patterns are ordered by value. Keep
    // an admitted lower endpoint and a rejected upper endpoint; find
    // the exact last admissible float, including quantization plateaus.
    uint32_t lo=bits(anchor),hi=bits(requested);
    const uint16_t root=floorEnergyRoot(energy);
    const float firstRejectedRate=float(root)+1.0f;
    const uint32_t guess=bits(firstRejectedRate/(maximum*inverse));
    const auto admitted=[&](uint32_t raw) {
        // Here root < target <= maximum. The truncated rate is <= root
        // exactly when the rounded binary32 product is below root+1.
        // Preserve the two roundings shared with profile publication.
        const float factor=floatFromBits(raw)*inverse;
        return maximum*factor<firstRejectedRate;
    };
    // The rounded estimate is usually adjacent to the first rejection.
    // Probe nearby floats, then bisect any interval still unclassified.
    uint32_t probe=guess;
    for (uint8_t i=0; i<4 && lo<probe && probe<hi; ++i) {
        if (admitted(probe)) {
            lo=probe;
            ++probe;
        } else {
            hi=probe;
            --probe;
        }
    }
    while(hi-lo>1) {
        const uint32_t mid=lo+(hi-lo)/2;
        if(admitted(mid))lo=mid;
        else hi=mid;
    }
    return floatFromBits(lo);
}
} // namespace Task0032Reference
