// Research only. The production header and junction remain unchanged.
#pragma once
#include "MotionNumericDomain.h"

namespace RestResearch {
using namespace MotionNumericDomain;

// For a junction the anchor is exactly zero. The valid prepared domain is:
// 0 <= requested <= fullSpeed, finite positive inverse, maximum 1..31250,
// acceleration 62..1023999999 and steps 1..INT32_MAX. The product in the
// wide variant is < 2^62. Before narrowing, energy < target^2 < 2^30.
// Preserve the original two binary32 multiplications and exact plateau.
template<bool Wide>
inline __attribute__((noinline)) float cap(float requested,float inverse,
                    uint16_t maximum,uint32_t acceleration,uint32_t steps,uint16_t& rate) {
    rate=quantizedProfileRate(requested,inverse,maximum);
    const uint32_t gap=uint32_t(rate)*rate;
    const uint32_t drop=acceleration<<1;
    if(drop>=gap) return requested;
    uint32_t energy;
    if(Wide) {
        const uint64_t wide=uint64_t(drop)*steps;
        if(wide>=gap) return requested;
        energy=uint32_t(wide);
    } else {
        if(steps>(gap-1)/drop) return requested;
        energy=drop*steps;
    }
    const uint16_t root=floorEnergyRoot(energy);
    const float firstRejectedRate=float(root)+1.0f;
    const uint32_t guess=bits(firstRejectedRate/(maximum*inverse));
    uint32_t lo=0,hi=bits(requested);
    const auto admitted=[&](uint32_t raw) {
        const float factor=floatFromBits(raw)*inverse;
        return maximum*factor<firstRejectedRate;
    };
    uint32_t probe=guess;
    for(uint8_t i=0;i<4 && lo<probe && probe<hi;++i) {
        if(admitted(probe)) { lo=probe; ++probe; }
        else { hi=probe; --probe; }
    }
    while(hi-lo>1) {
        const uint32_t mid=lo+(hi-lo)/2;
        if(admitted(mid))lo=mid;
        else hi=mid;
    }
    const float result=floatFromBits(lo);
    rate=quantizedProfileRate(result,inverse,maximum);
    return result;
}

template<bool Wide>
inline void pair(float join,float invA,uint16_t maxA,uint32_t accA,uint32_t stepsA,
                 float invB,uint16_t maxB,uint32_t accB,uint32_t stepsB,
                 uint16_t& exitRate,uint16_t& entryRate) {
    const float first=cap<Wide>(join,invA,maxA,accA,stepsA,exitRate);
    const float second=cap<Wide>(first,invB,maxB,accB,stepsB,entryRate);
    // If the second constraint did not change the selected bit pattern,
    // use the rate already computed for the first constraint.
    if(bits(first)!=bits(second))
        exitRate=quantizedProfileRate(second,invA,maxA);
}
}
