#pragma once
#include <stdint.h>
#ifdef __AVR__
#include <avr/pgmspace.h>
#endif

namespace ExactQueuedPeriod {
// floor(32000000 / (8192 + 256*i)), i=0..224. The final
// knot is 65536 (not representable as a uint16_t denominator).
static const uint16_t periodQuotientTable[225]
#ifdef __AVR__
PROGMEM
#endif
= {
    3906, 3787, 3676, 3571, 3472, 3378, 3289, 3205, 3125, 3048, 2976, 2906,
    2840, 2777, 2717, 2659, 2604, 2551, 2500, 2450, 2403, 2358, 2314, 2272,
    2232, 2192, 2155, 2118, 2083, 2049, 2016, 1984, 1953, 1923, 1893, 1865,
    1838, 1811, 1785, 1760, 1736, 1712, 1689, 1666, 1644, 1623, 1602, 1582,
    1562, 1543, 1524, 1506, 1488, 1470, 1453, 1436, 1420, 1404, 1388, 1373,
    1358, 1344, 1329, 1315, 1302, 1288, 1275, 1262, 1250, 1237, 1225, 1213,
    1201, 1190, 1179, 1168, 1157, 1146, 1136, 1126, 1116, 1106, 1096, 1086,
    1077, 1068, 1059, 1050, 1041, 1033, 1024, 1016, 1008, 1000, 992, 984,
    976, 968, 961, 954, 946, 939, 932, 925, 919, 912, 905, 899,
    892, 886, 880, 874, 868, 862, 856, 850, 844, 838, 833, 827,
    822, 816, 811, 806, 801, 796, 791, 786, 781, 776, 771, 766,
    762, 757, 753, 748, 744, 739, 735, 730, 726, 722, 718, 714,
    710, 706, 702, 698, 694, 690, 686, 683, 679, 675, 672, 668,
    664, 661, 657, 654, 651, 647, 644, 641, 637, 634, 631, 628,
    625, 621, 618, 615, 612, 609, 606, 603, 600, 598, 595, 592,
    589, 586, 584, 581, 578, 576, 573, 570, 568, 565, 563, 560,
    558, 555, 553, 550, 548, 545, 543, 541, 538, 536, 534, 531,
    529, 527, 525, 523, 520, 518, 516, 514, 512, 510, 508, 506,
    504, 502, 500, 498, 496, 494, 492, 490, 488
};

static inline uint16_t tableWord(uint8_t i) {
#ifdef __AVR__
    return pgm_read_word(periodQuotientTable+i);
#else
    return periodQuotientTable[i];
#endif
}

// Exact ceil(32000000/d), independent of the preceding slot.
// Zero requests the existing full division, not a rate restriction.
// For a<=d<b, b-a=256, the reciprocal chord exceeds the true
// quotient by N*(d-a)*(b-d)/(a*b*d) < 1 (a>=8192).
// Flooring the two knots loses <1; rounding the interpolation up
// adds <1. Hence q differs from the exact ceil by at most one.
// The largest knot difference is 119: the fractional product fits
// uint16_t. Let t=ceil(N/d). Since q=t+k, |k|<=1, residual lies in
// [-d,2*d-1]. Its low 24 bits therefore preserve the sign and every
// nonnegative value. No 32-bit product or carry into bit24 is needed.
static inline uint16_t period(uint16_t d) {
    // Requires d>=8192; caller selects exact division otherwise.
    const uint8_t i=uint8_t(d>>8)-32;
    uint16_t a;
    uint8_t next;
#ifdef __AVR__
    // Three consecutive flash bytes suffice: knot difference <=119,
    // so the subtraction of the low bytes is the exact unsigned slope.
    const uint16_t* p=periodQuotientTable+i;
    asm volatile(
        "lpm %A[a], Z+\n\t"
        "lpm %B[a], Z+\n\t"
        "lpm %[next], Z\n\t"
        : [a] "=&r"(a), [next] "=&r"(next), "+z"(p));
#else
    a=tableWord(i);
    next=uint8_t(tableWord(uint8_t(i+1)));
#endif
    const uint8_t slope=uint8_t(uint8_t(a)-next);
    const uint16_t q=a-((uint16_t(slope)*uint8_t(d))>>8);
    uint16_t low;
    uint8_t high;
#ifdef __AVR__
    // Explicit low 24-bit unsigned product. N mod 2^24 = 0xe84800.
    // The result is residual mod 2^24, no lost sign or magnitude within
    // the proved [-65535,131069] interval. Preserve AVR's zero register.
    asm volatile(
        "mul %A[q], %A[d]\n\t"
        "mov %A[lo], r0\n\t"
        "mov %B[lo], r1\n\t"
        "mul %B[q], %B[d]\n\t"
        "mov %[hi], r0\n\t"
        "mul %A[q], %B[d]\n\t"
        "add %B[lo], r0\n\t"
        "adc %[hi], r1\n\t"
        "mul %B[q], %A[d]\n\t"
        "add %B[lo], r0\n\t"
        "adc %[hi], r1\n\t"
        "clr r1\n\t"
        "subi %B[lo], 0x48\n\t"
        "sbci %[hi], 0xe8\n\t"
        : [lo] "=&d"(low), [hi] "=&d"(high)
        : [q] "r"(q), [d] "r"(d)
        : "r0", "r1", "cc");
#else
    const uint32_t residual=uint32_t(q)*d-32000000UL;
    low=uint16_t(residual);
    high=uint8_t(residual>>16);
#endif
    if(high&0x80U) return uint16_t(q+1);
    if(high || low>=d) return uint16_t(q-1);
    return q;
}
static inline uint16_t tryPeriod(uint16_t d) {
    return d>=8192?period(d):0;
}
}
