#pragma once
#include <stdint.h>
#ifdef __AVR__
#include <avr/pgmspace.h>
#endif

namespace ExactEnergyRoot {
// Ceil(sqrt((64+i)*2^24))-32768, i=0..192.
// C28: normalized seed error strictly between -1.25 and +2.
// After denormalization by >=2, seed differs from the floor by <=1.
static const uint16_t rootKnots[193]
#ifdef __AVR__
PROGMEM
#endif
= {
    0, 256, 509, 760, 1009, 1256, 1502, 1746, 1988, 2229, 2468, 2705,
    2941, 3175, 3407, 3639, 3868, 4096, 4323, 4549, 4773, 4996, 5217, 5437,
    5656, 5874, 6091, 6306, 6520, 6733, 6945, 7155, 7365, 7573, 7781, 7987,
    8192, 8397, 8600, 8802, 9004, 9204, 9403, 9602, 9799, 9996, 10192, 10387,
    10580, 10774, 10966, 11157, 11348, 11538, 11726, 11915, 12102, 12288, 12474, 12659,
    12844, 13027, 13210, 13392, 13573, 13754, 13934, 14113, 14292, 14470, 14647, 14824,
    15000, 15175, 15350, 15524, 15697, 15870, 16042, 16214, 16384, 16555, 16725, 16894,
    17062, 17231, 17398, 17565, 17731, 17897, 18063, 18227, 18392, 18555, 18718, 18881,
    19043, 19205, 19366, 19527, 19687, 19847, 20006, 20164, 20323, 20480, 20638, 20795,
    20951, 21107, 21262, 21417, 21572, 21726, 21880, 22033, 22186, 22339, 22491, 22642,
    22793, 22944, 23094, 23244, 23394, 23543, 23692, 23840, 23988, 24136, 24283, 24430,
    24576, 24723, 24868, 25014, 25159, 25303, 25448, 25592, 25735, 25878, 26021, 26164,
    26306, 26448, 26589, 26730, 26871, 27012, 27152, 27292, 27431, 27570, 27709, 27848,
    27986, 28124, 28262, 28399, 28536, 28672, 28809, 28945, 29081, 29216, 29351, 29486,
    29621, 29755, 29889, 30023, 30156, 30290, 30423, 30555, 30687, 30820, 30951, 31083,
    31214, 31345, 31476, 31606, 31736, 31866, 31996, 32125, 32254, 32383, 32512, 32640,
    32768
};
static inline uint16_t knot(uint8_t i) {
#ifdef __AVR__
    return pgm_read_word(rootKnots+i);
#else
    return rootKnots[i];
#endif
}
static inline __attribute__((always_inline)) void shiftTwo(uint8_t& h,uint8_t& m,uint8_t& l) {
#ifdef __AVR__
    asm volatile("lsl %[l]\n\trol %[m]\n\trol %[h]\n\t"
                 "lsl %[l]\n\trol %[m]\n\trol %[h]"
                 : [h] "+&r"(h), [m] "+&r"(m), [l] "+&r"(l) :: "cc");
#else
    h=uint8_t((h<<2)|(m>>6));m=uint8_t((m<<2)|(l>>6));l=uint8_t(l<<2);
#endif
}
// Preconditions: 2^24 <= x < 2^30. HAL owns domain selection.
#ifdef __AVR__
static __attribute__((noinline,noclone))
#else
static inline
#endif
uint16_t fastEnergyRoot(uint32_t x) {
    uint8_t h=uint8_t(x>>24),m=uint8_t(x>>16),l=uint8_t(x>>8);
    uint8_t shift=1;
    if(h<16){
        shift=2;
        if(h<4){shift=3;shiftTwo(h,m,l);}
        shiftTwo(h,m,l);
    }
    shiftTwo(h,m,l);
    const uint8_t i=uint8_t(h-64), f=m;
    uint16_t a;
    uint8_t next;
#ifdef __AVR__
    const uint16_t* p=rootKnots+i;
    asm volatile("lpm %A[a], Z+\n\tlpm %B[a], Z+\n\tlpm %[next], Z"
                 : [a] "=&r"(a), [next] "=&r"(next), "+z"(p));
#else
    a=knot(i);next=uint8_t(knot(uint8_t(i+1)));
#endif
    // Delta is 256 only at i=0, where a=0 and the interpolation is f.
    // Every other slope is 1..255; low-byte subtraction is exact.
    const uint8_t slope=uint8_t(next-uint8_t(a));
    const uint16_t offset=slope ? uint16_t(a+((uint16_t(slope)*f+255U)>>8)) : f;
    uint16_t q=uint16_t(16384U+(offset>>1));
    if(shift==3) q>>=2;
    else if(shift==2) q>>=1;
    // t=floor(sqrt(x)); q=t+e, |e|<=1.
    // x-q*q is in [-2*t-1,4*t-1], safely inside signed24.
    // Square modulo 2^24 needs only three unsigned byte products.
    uint16_t lo=uint16_t(x);
    uint8_t hi=uint8_t(x>>16);
#ifdef __AVR__
    uint16_t square;
    uint8_t top;
    asm volatile(
        "mul %A[q],%A[q]\n\t"
        "mov %A[s],r0\n\t"
        "mov %B[s],r1\n\t"
        "mul %B[q],%B[q]\n\t"
        "mov %[t],r0\n\t"
        "mul %A[q],%B[q]\n\t"
        "lsl r0\n\t"
        "rol r1\n\t"
        "add %B[s],r0\n\t"
        "adc %[t],r1\n\t"
        "clr r1\n\t"
        "sub %A[lo],%A[s]\n\t"
        "sbc %B[lo],%B[s]\n\t"
        "sbc %[hi],%[t]"
        : [lo] "+&r"(lo), [hi] "+&r"(hi), [s] "=&r"(square), [t] "=&r"(top)
        : [q] "r"(q) : "r0","r1","cc");
#else
    const uint32_t a0=uint8_t(q),a1=q>>8;
    const uint32_t r=x-(a0*a0+((a0*a1)<<9)+((a1*a1)<<16));
    lo=uint16_t(r);hi=uint8_t(r>>16);
#endif
    if(hi&0x80U)return uint16_t(q-1);
    // Nonnegative residual proves q<=32767, so 2*q+1 fits uint16.
    if(hi || lo>=uint16_t(2U*q+1U))return uint16_t(q+1);
    return q;
}
}
