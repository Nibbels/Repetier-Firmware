#pragma once
#include "StopTailEnergy.h"

// Distance-domain reference for ordinary direct moves. Prepared once before
// pulse admission, no per-queue-slot state. The backward stopping envelope
// is enforced during acceleration as well as cruise/deceleration.
namespace PreparedDirectProfile {

// Fixed 16-round restoring division of the constant 32000000 by a
// 16-bit denominator. For d>=489, initial remainder488<d and quotient
// fits in 16 bits. Carry out of the remainder forces subtraction.
static inline uint32_t ceilEnergyPeriod(uint16_t d) {
    if (d<489) return d ? (32000000UL+d-1)/d : 0;
    uint16_t q=18432,rem=488;
#ifdef __AVR__
    uint8_t rounds=16;
    asm volatile(
        "1: lsl %A[q]\n\t"
        "rol %B[q]\n\t"
        "rol %A[r]\n\t"
        "rol %B[r]\n\t"
        "brcs 2f\n\t"
        "cp %A[r],%A[d]\n\t"
        "cpc %B[r],%B[d]\n\t"
        "brlo 3f\n\t"
        "2: sub %A[r],%A[d]\n\t"
        "sbc %B[r],%B[d]\n\t"
        "ori %A[q],1\n\t"
        "3: dec %[n]\n\t"
        "brne 1b\n\t"
        : [q] "+&d"(q),[r] "+&r"(rem),[n] "+&r"(rounds)
        : [d] "r"(d)
        : "cc");
#else
    for(uint8_t n=0;n<16;++n) {
        uint32_t x=uint32_t(rem)*2+(q>>15);
        q=uint16_t(q<<1);
        if(x>=d){x-=d;q|=1;}
        rem=uint16_t(x);
    }
#endif
    return uint32_t(q)+uint32_t(rem!=0);
}

// Exact quotient hint, never a rate limit. Any hint (including stale
// segment, retry or truncated long-period state) is admissible input.
// A zero return is not an interval: the caller must divide exactly.
static inline uint16_t tryHintedEnergyPeriod(uint16_t d,uint16_t hint) {
    if(d<8192 || !hint || hint>4096) return 0;
    const int32_t delta=int32_t(uint32_t(hint)*d)-32000000L;
    if(delta< -65536L || delta>65535L)return 0;
    uint16_t r=uint16_t(delta<0 ? -1-delta : delta);
    uint8_t correction=0;
    if(d<16384){
        const uint16_t four=uint16_t(d<<2);
        if(r>=four){r-=four;correction=4;}
    }
    if(d<32768){
        const uint16_t two=uint16_t(d<<1);
        if(r>=two){r-=two;correction+=2;}
    }
    if(r>=d)++correction;
    return uint16_t(delta<0 ? hint+correction+1 : hint-correction);
}

struct Limits {
    uint32_t ceiling, exitEnergy, drop, horizon;
    bool valid;
    uint32_t plateauTicks;
};
inline Limits prepare(uint16_t maximum, uint16_t exitRate, uint32_t acceleration) {
    const uint32_t ceiling=uint32_t(maximum)*maximum;
    const uint32_t floor=uint32_t(exitRate)*exitRate;
    if(!maximum || !acceleration || floor>ceiling)return {ceiling,floor,0,0,false,0};
    const uint32_t drop=acceleration>UINT32_MAX/2?UINT32_MAX:2*acceleration;
    const uint32_t diff=ceiling-floor;
    return {ceiling,floor,drop,diff/drop+uint32_t(diff%drop!=0),true,
        uint32_t((16000000UL+maximum-1)/maximum)};
}
inline uint32_t cap(const Limits& lim,uint32_t remaining) {
    return remaining>=lim.horizon?lim.ceiling:lim.exitEnergy+lim.drop*remaining;
}
// Start energy must be within the remaining-distance envelope. A group is
// committed only after all of its admitted logical primary cycles execute.
// This models average group time, not physical pulses clustered within it.
template<class Root>
inline StopTailEnergy::Group next(const Limits& lim,uint32_t energy,uint16_t previousRoot,
                                  uint32_t remaining,uint8_t requested,Root root) {
    const uint8_t count=remaining<requested?uint8_t(remaining):requested;
    if(!lim.valid || !count || requested>10 || energy>cap(lim,remaining))return {energy,0,previousRoot,0};
    const uint32_t ceiling=cap(lim,remaining-count);
    uint32_t end=energy;
    for(uint8_t n=0;n<count && end<ceiling;++n){
        const uint32_t diff=ceiling-end;
        end=diff<=lim.drop?ceiling:end+lim.drop;
    }
    if(end>ceiling)end=ceiling;
    const uint16_t nextRoot=root(end);
    uint32_t denominator=uint32_t(previousRoot)+nextRoot;
    // Rest-to-rest group: symmetric triangle, no discontinuous floor speed.
    if(!denominator){
        uint32_t peak=0;
        for(uint8_t n=0;n<count && peak<lim.ceiling;++n){
            const uint32_t rise=lim.drop/2;
            const uint32_t diff=lim.ceiling-peak;
            peak=diff<=rise?lim.ceiling:peak+rise;
        }
        denominator=root(peak);
        if(!denominator)return {energy,0,previousRoot,0};
    }
    const uint32_t numerator=32000000UL*count;
    return {end,numerator/denominator+uint32_t(numerator%denominator!=0),nextRoot,count};
}
}
