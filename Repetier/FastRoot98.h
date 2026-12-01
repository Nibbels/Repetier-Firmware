// SPDX-License-Identifier: GPL-3.0-or-later
// Task0039 upper geometry owner. Include only from Motion.cpp.
// A uniform +6 table bias gives the exact historical upper result
// without a runtime lower/upper selector or separate geometry path.
// Based on the project's Task0032 Q14 root table; independently derived
// byte interpolation and upper margin, no vendor library source copied.
#pragma once
#include <stdint.h>
#include <float.h>
#include <math.h>
#include <string.h>
#include <avr/pgmspace.h>
static_assert(sizeof(float)==4 && FLT_RADIX==2 && FLT_MANT_DIG==24 &&
              FLT_MAX_EXP==128, "Requires binary32");
// Near Flash reads: combined linked image MUST prove table end <= 0x10000.
static const uint16_t roots1024Upper[] PROGMEM = {
    16390,16894,17383,17860,18323,18776,19217,19649,20072,20486,
    20891,21289,21679,22063,22440,22811,23176,23535,23889,24238,
    24582,24920,25255,25585,25911,26233,26551,26865,27175,27482,
    27786,28086,28383,28678,28969,29257,29542,29825,30105,30382,
    30657,30930,31200,31467,31733,31996,32257,32516,32774
};
// Positive normal binary32: upper >= mathematical sqrt, relative excess
// <= 0.036622%. Uniform table bias leaves all interpolation deltas and
// normalization identical to shared98(input,true). Exceptional values
// retain sqrtf semantics. Never use for integer-energy conversion.
static __attribute__((noinline,noclone)) float fastGeometryUpperRoot(float input) {
    // AVR and the reference host are little-endian binary32. Express
    // the byte mapping directly so GCC7 need not widen byte assembly.
    static_assert(__BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__, "binary32 byte order");
    uint8_t b[4];
    memcpy(b, &input, 4);
    const uint8_t e=uint8_t((b[3]<<1)|(b[2]>>7));
    if ((b[3]&0x80) || e==0 || e==255) return sqrtf(input);
    uint16_t m=uint16_t(b[1]) | (uint16_t(b[2]|0x80U)<<8);
    if (e&1) m >>= 1;
    const uint8_t i=uint8_t((m-16384U)>>10);
    const uint16_t a=pgm_read_word(roots1024Upper+i);
    // Every adjacent table delta is in [258,504], so its high byte
    // is exactly one. floor((256+d)*f/256) = f+floor(d*f/256).
    // Only an unsigned 8x8 product is needed, with no error change.
    const uint8_t d=uint8_t(pgm_read_word(roots1024Upper+i+1)-a);
    const uint8_t fraction=uint8_t(m>>2);
    const uint16_t product=uint16_t(d)*fraction;
    uint16_t r=a+fraction+uint8_t(product>>8);
    uint8_t outE=(e>>1)+63+(e&1);
    if (r>=32768U) { r=16384U; ++outE; }
    b[0]=0;
    b[1]=uint8_t(r<<1);
    b[2]=uint8_t((r>>7)&0x7f)|uint8_t(outE<<7);
    b[3]=uint8_t(outE>>1);
    memcpy(&input, b, 4);
    return input;
}
