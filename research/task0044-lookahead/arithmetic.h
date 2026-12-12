#pragma once
// Research kernels for positive normal binary32. Never substitute these
// approximations for a hard rate, axis, pulse-period or braking limit.
#include <stdint.h>
#include <string.h>
#include <math.h>
#ifdef __AVR__
#include <avr/pgmspace.h>
#endif

namespace math44 {
inline uint32_t bits(float v) {
    uint32_t u;
    memcpy(&u,&v,sizeof(u));
    return u;
}
inline float value(uint32_t u) {
    float v;
    memcpy(&v,&u,sizeof(v));
    return v;
}

// Quake III-style seed, then Newton for y = 1/sqrt(x).
template<unsigned Iterations> inline float invNewton(float x) {
    float y = value(0x5f3759dfUL-(bits(x)>>1));
    const float h = x*0.5f;
    for (unsigned i = 0; i < Iterations; ++i) y *= 1.5f-(h*y)*y;
    return y;
}

// Comparison with the project's interpolation technique. Each knot is
// floor(32750 / sqrt(1 + i/16)). Endpoints differ by exactly a factor
// of two. The 18-unit margin covers interpolation and fraction truncation.
static const uint16_t inverseKnots[]
#ifdef __AVR__
PROGMEM
#endif
= {
    32750,31772,30876,30053,29292,28586,27929,27315,26740,26200,
    25691,25210,24756,24326,23917,23528,23157,22804,22466,22143,
    21833,21536,21251,20976,20712,20458,20213,19977,19748,19528,
    19314,19108,18908,18714,18526,18343,18166,17994,17826,17664,
    17505,17351,17201,17054,16912,16772,16637,16504,16375
};
inline uint16_t knot(uint8_t i) {
#ifdef __AVR__
    return pgm_read_word(inverseKnots+i);
#else
    return inverseKnots[i];
#endif
}
inline float invTable(float x) {
    static_assert(sizeof(float) == 4 && __BYTE_ORDER__ == __ORDER_LITTLE_ENDIAN__, "binary32");
    uint8_t b[4];
    memcpy(b,&x,4);
    const uint8_t e = uint8_t((b[3]<<1)|(b[2]>>7));
    if ((b[3]&128) || e == 0 || e == 255) return 1.0f/sqrtf(x);
    uint16_t m = uint16_t(b[1]) | (uint16_t(b[2]|128u)<<8);
    if (e&1) m >>= 1;
    const uint8_t i = uint8_t((m-16384u)>>10);
    const uint8_t f = uint8_t(m>>2);
    const uint16_t a = knot(i), d = a-knot(i+1);
    const uint16_t lo = uint16_t(uint8_t(d))*f;
    uint16_t q = a-uint16_t(uint8_t(d>>8))*f-(lo>>8);
    uint8_t exp = 190-((e+1)>>1);
    if (q < 16384) { q <<= 1; --exp; }
    b[0] = 0;
    b[1] = uint8_t(q<<1);
    b[2] = uint8_t(((q>>7)&127) | ((exp&1)<<7));
    b[3] = exp>>1;
    memcpy(&x,b,4);
    return x;
}

// Exact division by a power of two via the exponent. The fallback covers
// exceptional, underflow and zero inputs. Used on positive rates.
inline float perSteps(float v, uint32_t n) {
    if (n && n <= 256 && !(n&(n-1))) {
        const uint8_t shift = uint8_t(__builtin_ctz(uint16_t(n)));
        // The straightforward uint32_t shifts by 23 compiled to two
        // 23-iteration loops with our AVR compiler. Touch two bytes only.
        uint8_t b[4];
        memcpy(b,&v,4);
        const uint8_t exp = uint8_t((b[3]<<1)|(b[2]>>7));
        if (exp > shift && exp < 255) {
            const uint8_t next = exp-shift;
            b[2] = uint8_t((b[2]&127) | ((next&1)<<7));
            b[3] = uint8_t((b[3]&128) | (next>>1));
            memcpy(&v,b,4);
            return v;
        }
    }
    return v/float(n);
}

// For *any* squared ratio r in [1/2,2], including fractions wider than
// the Ratio kernels below. k = floor(r * 2^31), with 0 encoding r = 2.
// A caller must supply a proven coefficient. Fail closed if its interval
// crosses an integer. UINT32_MAX means "requires exact fallback", never E.
inline uint32_t certified(uint32_t e, uint32_t k) {
    if (!k) return e+e;
    const uint64_t p = uint64_t(e)*k;
    const uint32_t lo = uint32_t(p) & 0x7fffffffUL;
    if (lo+e > 0x80000000UL) return UINT32_MAX;
    // floor(p/2^31), without a variable-length 64-bit shift.
    return (uint32_t(p>>32)<<1) | uint32_t((uint32_t(p)&0x80000000UL)!=0);
}

// Squared scale ratio n/d in [1/2,2], 16-bit factors, E <= 31250^2.
// These are projection kernels only. Admission must check the receiver
// ceiling, acceleration, mechanical limits and one-sided rest separately.
struct Ratio {
    uint16_t n,d;
    uint32_t fraction;

    uint16_t remainder() const { return n<d ? n : n-d; }
    uint32_t base(uint32_t e) const { return n<d ? 0 : e; }
    bool twice() const { return uint32_t(n)==2UL*d; }

    uint32_t prepare() const {
        return twice() ? 0 : uint32_t((uint64_t(remainder())<<32)/d);
    }
    uint32_t floor16(uint32_t e, uint16_t f) const {
        if (twice()) return e+e;
        return base(e)+uint32_t(uint16_t(e>>16))*f+((uint32_t(uint16_t(e))*f)>>16);
    }
    uint32_t once16(uint32_t e) const {
        return floor16(e,uint16_t((uint32_t(remainder())<<16)/d));
    }
    uint32_t exact(uint32_t e) const {
        if (twice()) return e+e;
        // A truncated Q32 factor loses less than E / 2^32 < 1 unit.
        // Thus q is exact or one low. The true residue is in [0,2d),
        // so subtracting the low 32 bits of the products suffices.
        const uint32_t q = base(e)+uint32_t((uint64_t(e)*fraction)>>32);
        const uint32_t residue = e*n-q*d;
        return q+uint32_t(residue>=d);
    }
    uint32_t split(uint32_t e) const {
        // Exact base-65536 long division of the 48-bit numerator.
        const uint32_t lo = uint32_t(uint16_t(e))*n;
        const uint32_t hi = uint32_t(uint16_t(e>>16))*n+(lo>>16);
        const uint32_t tail = ((hi%d)<<16) | uint16_t(lo);
        return ((hi/d)<<16) + tail/d;
    }
};
} // namespace math44
