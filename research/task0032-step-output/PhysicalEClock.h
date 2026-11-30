// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <stdint.h>
#include <string.h>

// Research-only candidate for the existing ExtrusionOutput owner.
// No second clock or pulse writer. Timer0 free-runs at F_CPU/64.
namespace PhysicalEClock {
constexpr uint32_t timerHz=250000;
constexpr uint8_t maximumChunk=254;
inline uint32_t bits(float v) { uint32_t raw;memcpy(&raw,&v,4);return raw; }
inline float value(uint32_t raw) { float v;memcpy(&v,&raw,4);return v; }

// Cold calibration. For positive normal binary32 products, use the
// preceding representable product as a lower bound, then the successor
// of the rounded quotient as an upper bound. The exact-real comparator
// in the host replay is independent of these floating operations.
// 0 means no representable delay, NOT permission to run at max speed.
// Every otherwise admitted E segment has nominal duration <= INT32_MAX
// CPU cycles; its nonzero base count makes the feasible period far below
// the unsigned 32-bit Timer0 tick domain. Extremely low invalid requests
// must be rejected before publication, not silently accelerated.
inline uint32_t prepareInterval(float feed,float stepsPerMM) {
    const uint32_t f=bits(feed),s=bits(stepsPerMM);
    if(!f || f>=0x7f800000UL || !s || s>=0x7f800000UL)return 0;
    const uint32_t rate=bits(feed*stepsPerMM);
    if(rate<=1 || rate>=0x7f800000UL)return 0;
    const uint32_t ratio=bits(float(timerHz)/value(rate-1));
    if(ratio>=0x4f7fffffUL)return 0; // successor would reach/exceed 2^32
    const float upper=value(ratio+1);
    const uint32_t floor=uint32_t(upper);
    return floor+uint32_t(float(floor)<upper);
}

// Precondition remaining > 0. Sample TCNT0 AFTER the previous rising
// edge (or after a service-only compare); add this offset to the sample.
// One extra tick covers unknown prescaler phase. The elapsed time to
// the new compare is strictly greater than chunk*64-1 clocks; no
// repayment of latency, even after an entire Timer0 wrap.
// Linked sample->OCR->flag-clear must fit the first 64 clocks when
// the offset is 2. This host model is not that linked proof.
inline uint8_t takeOffset(uint32_t& remaining) {
    const uint8_t chunk=remaining>maximumChunk?maximumChunk:uint8_t(remaining);
    remaining-=chunk;
    return uint8_t(chunk+1);
}
}
