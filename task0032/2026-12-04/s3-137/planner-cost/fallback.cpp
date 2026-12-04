// Compile with -I PATH/TO/Repetier. Only fixed, prepared magnitudes are used.
#include "MotionNumericDomain.h"
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <algorithm>
#include <random>

int main() {
    using namespace MotionNumericDomain;
    std::mt19937 rng(321372);
    unsigned checked=0,clipped=0,outside=0;
    for (int e=-145;e<=127;++e) {
        for (unsigned i=0;i<1024;++i) {
            const float inverse=std::ldexp(1.0f+(rng()%1024)/1024.0f,e);
            if (!positive(inverse)) continue;
            const uint16_t maximum=1+rng()%31250;
            // Very small and very large inverse cover coarse speed grids,
            // as well as overflow of maximum*inverse in the initial hint.
            const float requested=std::min(double(FLT_MAX),(.51+(rng()%490)/1000.0)/inverse);
            const float anchor=i%2 ? requested*0.25f : 0.0f;
            const uint32_t acceleration=62+rng()%100;
            const uint32_t count=1+rng()%8;
            const auto rate=[&](float speed){
                const float factor=speed*inverse;
                const float scaled=maximum*factor;
                return static_cast<uint32_t>(std::min<float>(maximum,scaled));
            };
            const uint32_t startRate=rate(anchor);
            const uint64_t energy=uint64_t(startRate)*startRate+2ULL*acceleration*count;
            const auto allowed=[&](float speed){uint32_t r=rate(speed);return uint64_t(r)*r<=energy;};
            const float got=limitProfileSpeed(anchor,requested,inverse,maximum,acceleration,count);
            assert(got>=anchor && got<=requested && allowed(got));
            if(allowed(requested)) assert(got==requested);
            else {
                assert(!allowed(std::nextafter(got,INFINITY)));
                const float hint=(float(floorEnergyRoot(energy))+1.0f)/(maximum*inverse);
                outside+=!(anchor<hint && hint<requested);
                ++clipped;
            }
            ++checked;
        }
    }
    printf("%u cases, %u clipped, %u with estimate outside open bracket\n",checked,clipped,outside);
    assert(checked>275000 && clipped>190000 && outside>5000);
}
