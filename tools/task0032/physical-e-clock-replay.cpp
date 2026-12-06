// SPDX-License-Identifier: GPL-3.0-or-later
#include "../../Repetier/PhysicalEClock.h"
#include <cassert>
#include <cstdio>
#include <cmath>
#include <algorithm>
#include <random>

using namespace PhysicalEClock;

// Independent exact-real product of two binary32 significands, multiplied
// by an integer tick count. 48+32 bits fit __uint128_t on the host.
// Compare without any binary32 division or rounding.
static bool sufficient(float feed,float steps,uint32_t ticks) {
    const uint32_t a=bits(feed),b=bits(steps);
    assert(a>0 && a<0x7f800000UL && b>0 && b<0x7f800000UL);
    if(!ticks)return false;
    const int ea=(a>>23)?int(a>>23)-150:-149;
    const int eb=(b>>23)?int(b>>23)-150:-149;
    const uint64_t ma=(a&0x7fffffUL)|((a>>23)?0x800000UL:0);
    const uint64_t mb=(b&0x7fffffUL)|((b>>23)?0x800000UL:0);
    const __uint128_t product=__uint128_t(ma)*mb*ticks;
    const int e=ea+eb;
    if(e>=18)return true;
    if(e>=0)return (product<<e)>=timerHz;
    if(e<=-64)return false; // RHS >=82 bits, product <80 bits
    return product>=(__uint128_t(timerHz)<<-e);
}
static uint32_t exact(float feed,float steps) {
    if(!sufficient(feed,steps,UINT32_MAX))return 0;
    uint32_t lo=0,hi=UINT32_MAX;
    while(hi-lo>1) {
        const uint32_t mid=lo+(hi-lo)/2;
        if(sufficient(feed,steps,mid))hi=mid;else lo=mid;
    }
    return hi;
}
int main() {
    unsigned admitted=0,unrepresentable=0,maxExtra=0;
    std::mt19937 rng(0x320039);
    // Feasible tool range: manual jog .25 mm and signed16 calibration
    // envelope give [2,262142) steps/mm; EEPROM feed is positive <100.
    // Include deliberately tiny feeds, neighboring integer boundaries,
    // power-of-two seams, factory rates and random binary32 operands.
    auto check=[&](float f,float s) {
        const uint32_t minimum=exact(f,s),candidate=prepareInterval(f,s);
        if(!candidate) {
            assert(!minimum || minimum>0xfff00000UL);
            ++unrepresentable;return;
        }
        assert(minimum && candidate>=minimum && sufficient(f,s,candidate));
        assert(double(candidate-minimum)<=1+double(minimum)*0.000001);
        maxExtra=std::max(maxExtra,candidate-minimum);++admitted;
    };
    for(float s:{2.0f,256.0f,280.0f,262140.0f})for(float f:{25.0f,0.01f,0.00001f,0.00000001f,99.99999f})check(f,s);
    assert(prepareInterval(25,256)==40 && prepareInterval(25,280)==36);
    assert(!prepareInterval(0,280) && !prepareInterval(-1,280) && !prepareInterval(INFINITY,280));
    for(unsigned n=0;n<200000;++n) {
        const float s=value(0x40000000UL+rng()%(0x487fff00UL-0x40000000UL));
        const float f=value(1+rng()%(0x42c7ffffUL-1));
        check(f,s);
        // Stress the exact threshold for each representable short/long
        // timer interval, including rounding across integer boundaries.
        const uint32_t requested=1+rng()%0x4000000UL;
        const float nominal=float(timerHz)/(s*float(requested));
        if(nominal>0 && nominal<99.99999f) {
            check(nominal,s);
            check(value(bits(nominal)-1),s);
            check(value(bits(nominal)+1),s);
        }
    }

    // Exhaust every possible TCNT0 and prescaler phase for short offsets.
    // The test uses absolute elapsed cycles, not modulo subtraction.
    unsigned long long phases=0;
    for(uint32_t interval=1;interval<=254;++interval)
        for(unsigned counter=0;counter<256;++counter)for(unsigned phase=0;phase<64;++phase) {
            uint32_t remaining=interval;
            const uint8_t offset=takeOffset(remaining);
            const uint64_t sample=counter*64+phase;
            const uint64_t match=(uint64_t(counter)+offset)*64;
            const uint64_t flag=match+64; // DS40002211A figure 16-10
            assert(!remaining && offset>=2 && match-sample>=interval*64);
            assert(uint8_t(match/64)==uint8_t(counter+offset));
            assert(flag-sample>=(interval+1)*64+1 && flag-sample<=(interval+2)*64);
            ++phases;
        }

    // Chunk composition across wrap, arbitrary ISR lateness and
    // post-edge/sample delay. Every chunk's late service lengthens,
    // never reduces, the minimum absolute elapsed time.
    unsigned long long chunks=0;
    for(unsigned n=0;n<10000;++n) {
        uint32_t remaining=1+rng()%100000;
        const uint32_t interval=remaining;
        uint64_t pulse=rng(),now=pulse;
        while(remaining) {
            now+=rng()%128; // execution before sample can only add time
            const uint32_t before=remaining;
            const auto offset=takeOffset(remaining);
            assert(offset>=2 && before-remaining==uint32_t(offset-1));
            const uint64_t match=(now/64+offset)*64;
            assert(match-now>=uint64_t(before-remaining)*64);
            now=match+64+(rng()%3==0?rng()%100000:rng()%128);
            ++chunks;
        }
        assert(now-pulse>=uint64_t(interval)*64);
    }
    // Full-width bound without a 16-million-event simulation.
    uint32_t remaining=UINT32_MAX;
    assert(takeOffset(remaining)==255 && remaining==UINT32_MAX-254);
    std::printf("PhysicalEClock: %u exact-real admitted, %u unrepresentable, max extra %u timer ticks; %llu short phases, %llu delayed long chunks PASS\n",
                admitted,unrepresentable,maxExtra,phases,chunks);
}
