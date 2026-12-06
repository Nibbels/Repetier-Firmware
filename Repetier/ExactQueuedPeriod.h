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
// Lower-denominator knots. Shared boundaries: 512..1024 by 2,
// 1024..2048 by 8, 2048..4096 by 32, 4096..8192 by 64.
// 513 uint16_t entries. Exact floor(32000000/d), maximum slope 244.
static const uint16_t periodQuotientLowTable[513]
#ifdef __AVR__
PROGMEM
#endif
= {
    62500, 62256, 62015, 61776, 61538, 61302, 61068, 60836, 60606, 60377, 60150, 59925,
    59701, 59479, 59259, 59040, 58823, 58608, 58394, 58181, 57971, 57761, 57553, 57347,
    57142, 56939, 56737, 56537, 56338, 56140, 55944, 55749, 55555, 55363, 55172, 54982,
    54794, 54607, 54421, 54237, 54054, 53872, 53691, 53511, 53333, 53156, 52980, 52805,
    52631, 52459, 52287, 52117, 51948, 51779, 51612, 51446, 51282, 51118, 50955, 50793,
    50632, 50473, 50314, 50156, 50000, 49844, 49689, 49535, 49382, 49230, 49079, 48929,
    48780, 48632, 48484, 48338, 48192, 48048, 47904, 47761, 47619, 47477, 47337, 47197,
    47058, 46920, 46783, 46647, 46511, 46376, 46242, 46109, 45977, 45845, 45714, 45584,
    45454, 45325, 45197, 45070, 44943, 44817, 44692, 44568, 44444, 44321, 44198, 44077,
    43956, 43835, 43715, 43596, 43478, 43360, 43243, 43126, 43010, 42895, 42780, 42666,
    42553, 42440, 42328, 42216, 42105, 41994, 41884, 41775, 41666, 41558, 41450, 41343,
    41237, 41131, 41025, 40920, 40816, 40712, 40609, 40506, 40404, 40302, 40201, 40100,
    40000, 39900, 39800, 39702, 39603, 39506, 39408, 39312, 39215, 39119, 39024, 38929,
    38834, 38740, 38647, 38554, 38461, 38369, 38277, 38186, 38095, 38004, 37914, 37825,
    37735, 37647, 37558, 37470, 37383, 37296, 37209, 37122, 37037, 36951, 36866, 36781,
    36697, 36613, 36529, 36446, 36363, 36281, 36199, 36117, 36036, 35955, 35874, 35794,
    35714, 35634, 35555, 35476, 35398, 35320, 35242, 35164, 35087, 35010, 34934, 34858,
    34782, 34707, 34632, 34557, 34482, 34408, 34334, 34261, 34188, 34115, 34042, 33970,
    33898, 33826, 33755, 33684, 33613, 33542, 33472, 33402, 33333, 33264, 33195, 33126,
    33057, 32989, 32921, 32854, 32786, 32719, 32653, 32586, 32520, 32454, 32388, 32323,
    32258, 32193, 32128, 32064, 32000, 31936, 31872, 31809, 31746, 31683, 31620, 31558,
    31496, 31434, 31372, 31311, 31250, 31007, 30769, 30534, 30303, 30075, 29850, 29629,
    29411, 29197, 28985, 28776, 28571, 28368, 28169, 27972, 27777, 27586, 27397, 27210,
    27027, 26845, 26666, 26490, 26315, 26143, 25974, 25806, 25641, 25477, 25316, 25157,
    25000, 24844, 24691, 24539, 24390, 24242, 24096, 23952, 23809, 23668, 23529, 23391,
    23255, 23121, 22988, 22857, 22727, 22598, 22471, 22346, 22222, 22099, 21978, 21857,
    21739, 21621, 21505, 21390, 21276, 21164, 21052, 20942, 20833, 20725, 20618, 20512,
    20408, 20304, 20202, 20100, 20000, 19900, 19801, 19704, 19607, 19512, 19417, 19323,
    19230, 19138, 19047, 18957, 18867, 18779, 18691, 18604, 18518, 18433, 18348, 18264,
    18181, 18099, 18018, 17937, 17857, 17777, 17699, 17621, 17543, 17467, 17391, 17316,
    17241, 17167, 17094, 17021, 16949, 16877, 16806, 16736, 16666, 16597, 16528, 16460,
    16393, 16326, 16260, 16194, 16129, 16064, 16000, 15936, 15873, 15810, 15748, 15686,
    15625, 15384, 15151, 14925, 14705, 14492, 14285, 14084, 13888, 13698, 13513, 13333,
    13157, 12987, 12820, 12658, 12500, 12345, 12195, 12048, 11904, 11764, 11627, 11494,
    11363, 11235, 11111, 10989, 10869, 10752, 10638, 10526, 10416, 10309, 10204, 10101,
    10000, 9900, 9803, 9708, 9615, 9523, 9433, 9345, 9259, 9174, 9090, 9009,
    8928, 8849, 8771, 8695, 8620, 8547, 8474, 8403, 8333, 8264, 8196, 8130,
    8064, 8000, 7936, 7874, 7812, 7692, 7575, 7462, 7352, 7246, 7142, 7042,
    6944, 6849, 6756, 6666, 6578, 6493, 6410, 6329, 6250, 6172, 6097, 6024,
    5952, 5882, 5813, 5747, 5681, 5617, 5555, 5494, 5434, 5376, 5319, 5263,
    5208, 5154, 5102, 5050, 5000, 4950, 4901, 4854, 4807, 4761, 4716, 4672,
    4629, 4587, 4545, 4504, 4464, 4424, 4385, 4347, 4310, 4273, 4237, 4201,
    4166, 4132, 4098, 4065, 4032, 4000, 3968, 3937, 3906
};

// Requires 512 <= d < 8192. For each interval [a,b], the reciprocal
// chord error is N*(d-a)*(b-d)/(a*b*d) < 1 (N=32000000).
// Flooring the two knots loses <1; ceiling the interpolation adds <1.
// Thus q differs from the exact ceil by at most one. Since d<8192,
// q*d-N is in [-d,2*d-1]; its signed 16-bit residue is exact.
// The 8-bit slope and fraction product fits uint16_t.
static inline uint16_t lowPeriod(uint16_t d) {
    const uint8_t high=uint8_t(d>>8), low=uint8_t(d);
    uint16_t i;
    uint8_t fraction;
    if (high<4) {
        i=uint8_t((uint8_t(high<<7)) | (low>>1));
        fraction=uint8_t(low<<7);
    } else if (high<8) {
        i=128U+uint8_t(uint8_t(high<<5) | (low>>3));
        fraction=uint8_t(low<<5);
    } else if (high<16) {
        i=320U+uint8_t(uint8_t(high<<3) | (low>>5));
        fraction=uint8_t(low<<3);
    } else {
        i=384U+uint8_t(uint8_t(high<<2) | (low>>6));
        fraction=uint8_t(low<<2);
    }
    uint16_t a;
    uint8_t next;
#ifdef __AVR__
    const uint16_t* p=periodQuotientLowTable+i;
    asm volatile(
        "lpm %A[a], Z+\n\t"
        "lpm %B[a], Z+\n\t"
        "lpm %[next], Z\n\t"
        : [a] "=&r"(a), [next] "=&r"(next), "+z"(p));
#else
    a=periodQuotientLowTable[i];
    next=uint8_t(periodQuotientLowTable[i+1]);
#endif
    const uint8_t slope=uint8_t(uint8_t(a)-next);
    const uint16_t q=a-((uint16_t(slope)*fraction)>>8);
    const uint16_t residual=uint16_t(uint32_t(q)*d-32000000UL);
    if(residual&0x8000U) return uint16_t(q+1);
    if(residual>=d) return uint16_t(q-1);
    return q;
}

static inline uint16_t tryPeriod(uint16_t d) {
    return d>=8192?period(d):0;
}
}
