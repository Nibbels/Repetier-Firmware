#pragma once
#include "MotionNumericDomain.h"
// Host experiment only. Two sides share exactly one projection AND rest envelope.
// The caller has evaluated all direction, jump, E, Z, barrier and owner conditions.
// Failure here means run the previous code. Do not fast-accept malformed input.
static bool equalRate(float join,float invA,float invB,uint16_t maxA,uint16_t maxB,
                      uint32_t a,uint32_t b,uint32_t n,uint32_t m,uint16_t& out) {
    using namespace MotionNumericDomain;
    if(maxA!=maxB || bits(invA)!=bits(invB) || a!=b || n!=m) return false;
    if(!positive(join) || !positive(invA) || !maxA || maxA>31250 ||
       !primaryAccelerationFits(a) || !n || n>INT32_MAX) return false;
    const uint16_t requested=quantizedProfileRate(join,invA,maxA);
    if(!requested)return false;
    const uint32_t gap=uint32_t(requested)*requested;
    const uint64_t energy=uint64_t(a<<1)*n;
    if(energy>=gap){out=requested;return true;}
    const uint16_t root=floorEnergyRoot(uint32_t(energy));
    // Prove attainability of the discrete upper bound locally. No assumption that
    // guessed speed itself is a valid returned speed/last admitted binary32 point.
    const float den=maxA*invA;
    if(!positive(den))return false;
    const float witness=(float(root)+.5f)/den;
    if(!positive(witness) || witness>join || quantizedProfileRate(witness,invA,maxA)!=root)
        return false;
    out=root;
    return true;
}
