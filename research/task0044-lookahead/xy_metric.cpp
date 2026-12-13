// Isolated arithmetic probe. No planner, Timer1 or printer build target.
#include <stdint.h>
#include "ExactQueuedPeriod.h"
#include "PreparedDirectProfile.h"

#ifdef __AVR__
#include "ExactEnergyRoot.h"
struct HAL { static uint16_t integerSqrt(int32_t); };
#include "metric_root.inc"
#define PROBE extern "C" __attribute__((noinline,noclone,used,externally_visible))
#else
#include <cassert>
#include <cmath>
#include <cstdio>
struct HAL {
    static uint16_t integerSqrt(int32_t x) { return uint16_t(std::sqrt(double(x))); }
};
#define PROBE
#endif

// 1 <= major <= 64, minor <= major. One virtual unit is one XY motor
// pitch. Return the excess over one in units of 1/512. The root's input
// is at most ((64^2+64^2) << 18)-1 = INT32_MAX.
PROBE uint8_t xyExcess(uint8_t major, uint8_t minor) {
    const uint16_t norm2 = uint16_t(major)*major + uint16_t(minor)*minor;
    const uint32_t below = (uint32_t(norm2)<<18)-1;
    const uint16_t q = HAL::integerSqrt(int32_t(below))/major + 1;
    return uint8_t(q-512);
}

// Match the existing denominator regions for comparison.
static inline __attribute__((always_inline)) uint32_t fromRoots(uint16_t d) {
    if (d>=8192) return ExactQueuedPeriod::period(d);
    if (d>=512) return ExactQueuedPeriod::lowPeriod(d);
    return PreparedDirectProfile::ceilEnergyPeriod(d);
}

PROBE uint32_t plainPeriod(uint16_t d) { return fromRoots(d); }

// d is a positive sum of virtual roots, <= 62500. Reuse the exact
// reciprocal result where it fits 16 bits. 32000000 / 512 = 62500.
PROBE uint32_t xyPeriod(uint16_t d, uint8_t excess) {
    if (d<489)
        return (62500UL*(512u+excess)+d-1)/d;
    const uint16_t t = uint16_t(fromRoots(d));
    // The low product plus 511 is <=54826. The high product and carry
    // are <= 255*213+214. Avoid a 32-bit shift loop on AVR.
    const uint16_t carry=(uint16_t(uint8_t(t))*excess+511u)>>8;
    const uint16_t upper=uint16_t(uint8_t(t>>8))*excess+carry;
    return uint32_t(t)+(upper>>1);
}

#ifdef NORMALIZED_XY
#include "xy_normalized.inc"
#endif

#ifdef __AVR__
// Keep a data section so the linked-image reader can initialize SRAM.
volatile uint8_t probeAnchor=1;
int main() { return probeAnchor; }
#else
int main() {
#ifdef NORMALIZED_XY
    double peak[150]={}, maximum=0;
    unsigned allowed=0;
    for (unsigned n=1; n<=64; ++n) {
        for (unsigned m=0; m<=n; ++m) {
            const unsigned b=xyDiscount(n,m), q=512-b;
            const uint64_t exact=uint64_t(n*n+m*m)<<17;
            assert(b<=149 && uint64_t(q-1)*(q-1)*n*n<exact && exact<=uint64_t(q)*q*n*n);
            const double ratio=q*n/std::sqrt(double(exact));
            if (ratio>peak[b]) peak[b]=ratio;
        }
    }
    for (unsigned b=0;b<=149;++b) {
        const unsigned k=512-b;
        for (unsigned d=1;d<=62500;++d) {
            const uint64_t p=normalizedPeriod(d,b), t=(32000000ULL+d-1)/d;
            const uint64_t ref=d<489 ? (62500ULL*k+d-1)/d : (t*k+511)/512;
            assert(p==ref && p*d>=62500ULL*k && p<=32000000);
            // Independently cap each virtual root before period lookup.
            if (d>2*(31250u*k/512)) continue;
            assert(p>=512);
            ++allowed;
            const double ratio=double(p)*d/(62500u*k)*peak[b];
            if (ratio>maximum) maximum=ratio;
        }
    }
    std::printf("normalized 2144 pairs, 9375000 periods, %u admitted, max excess %.6f%%\n",
                allowed,(maximum-1)*100);
#endif
    unsigned pairs=0, factors=0, periods=0, worstN=0, worstM=0, worstD=0, worstK=0;
    unsigned representativeN[214]={}, representativeM[214]={};
    bool reachable[214]={};
    double maxGeometry[214]={}, largestLength=0, largestPeriod=0, diagonal=0;
    for (unsigned n=1; n<=64; ++n) {
        for (unsigned m=0; m<=n; ++m) {
            const unsigned k=xyExcess(n,m), q=512+k;
            const uint64_t exact=uint64_t(n*n+m*m)<<18;
            assert(k<=213 && uint64_t(q-1)*(q-1)*n*n<exact && exact<=uint64_t(q)*q*n*n);
            const double ratio=q*n/std::sqrt(double(exact));
            if (ratio>maxGeometry[k]) {
                maxGeometry[k]=ratio;
                representativeN[k]=n;
                representativeM[k]=m;
            }
            if (ratio>largestLength) { largestLength=ratio; worstN=n; worstM=m; }
            if (!reachable[k]) ++factors;
            reachable[k]=true;
            ++pairs;
        }
    }
    assert(xyExcess(6,5)==155 && xyExcess(5,5)==213 && xyExcess(64,0)==0);
    for (unsigned d=1; d<=62500; ++d) {
        const uint32_t t=plainPeriod(d);
        assert(t==(32000000u+d-1)/d);
        for (unsigned k=0; k<=213; ++k) {
            const uint32_t p=xyPeriod(d,k);
            const uint64_t ideal=62500ULL*(512+k);
            const uint64_t residual=uint64_t(p)*d-ideal;
            assert(p>=t && uint64_t(p)*d>=ideal);
            assert(residual*512 < uint64_t(512+725)*d);
            if (d<489) assert(residual<d);
            else assert(p==t+(uint64_t(t)*k+511)/512);
            // Bound total delay against the *unrounded* geometric length.
            // p*d/(62500*q) * q*n/(512*sqrt(n^2+m^2)).
            const double ratio=double(p)*d/ideal*maxGeometry[k];
            if (ratio>largestPeriod) { largestPeriod=ratio; worstD=d; worstK=k; }
            if (d<=10000 && (k==155 || k==213)) {
                const double factor=k==155 ? std::sqrt(61.)/6 : std::sqrt(2.);
                const double r=double(p)*d/(32000000*factor);
                if (r>diagonal) diagonal=r;
            }
            ++periods;
        }
    }
    assert(pairs==2144 && periods==13375000 && largestPeriod < 1.0058);
    std::printf("worst period chord %u/%u, diagonal d<=10000 max %.6f%%\n",
                representativeN[worstK], representativeM[worstK], (diagonal-1)*100);
    std::printf("pairs %u, factors %u, periods %u, max length excess %.6f%% at %u/%u, "
                "max period excess %.6f%% at d=%u\n", pairs, factors, periods,
                (largestLength-1)*100, worstN, worstM, (largestPeriod-1)*100, worstD);
}
#endif
