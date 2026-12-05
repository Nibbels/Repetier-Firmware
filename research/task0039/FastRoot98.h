// SPDX-License-Identifier: GPL-3.0-or-later
// Task0039 isolated candidate. Include only from ONE implementation TU if
// adopted; do not copy this internal-linkage table into every caller.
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
static const uint16_t roots1024[] PROGMEM = {
    16384,16888,17377,17854,18317,18770,19211,19643,20066,20480,
    20885,21283,21673,22057,22434,22805,23170,23529,23883,24232,
    24576,24914,25249,25579,25905,26227,26545,26859,27169,27476,
    27780,28080,28377,28672,28963,29251,29536,29819,30099,30376,
    30651,30924,31194,31461,31727,31990,32251,32510,32768
};
// For positive normal binary32 inputs only: lower <= mathematical sqrt,
// upper >= mathematical sqrt. Max relative shortfall/excess 0.030197% /
// 0.036622%. Others use standard sqrtf semantics (not directional bounds).
// Not qualified for integer energy conversion or composed motion limits.
static __attribute__((noinline,noclone)) float shared98(float input, bool upper) {
    uint32_t b;
    memcpy(&b, &input, 4);
    const uint8_t high=uint8_t(b>>24), middle=uint8_t(b>>16);
    const uint8_t e=uint8_t((high<<1)|(middle>>7));
    if ((high&0x80) || e==0 || e==255) return sqrtf(input);
    uint16_t m=uint16_t(b>>8)|0x8000U;
    if (e&1) m >>= 1;
    const uint8_t i=uint8_t((m-16384U)>>10);
    const uint16_t a=pgm_read_word(roots1024+i);
    const uint16_t delta=pgm_read_word(roots1024+i+1)-a;
    const uint8_t fraction=uint8_t(m>>2);
    uint16_t r=a+uint16_t((uint32_t(delta)*fraction)>>8);
    uint8_t outE=(e>>1)+63+(e&1);
    if (upper) {
        r+=6;
        if (r>=32768U) { r=16384U; ++outE; }
    }
    const uint8_t outMiddle=uint8_t((r>>7)&0x7f)|uint8_t(outE<<7);
    b=(uint32_t(outE>>1)<<24)|(uint32_t(outMiddle)<<16)|(uint32_t(uint8_t(r<<1))<<8);
    memcpy(&input,&b,4);
    return input;
}
