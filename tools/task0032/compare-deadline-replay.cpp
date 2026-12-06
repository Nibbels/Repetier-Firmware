#include "compare-deadline.h"
#include <cassert>
#include <cstdint>
#include <iostream>

static uint32_t random32(uint32_t& x) {
    x ^= x << 13; x ^= x >> 17; x ^= x << 5; return x;
}

int main() {
    // Exact arithmetic at long-chunk boundary, full timer range, and
    // nominal/split equality. Use independent absolute elapsed oracle.
    for (uint32_t t : {0UL, 1UL, 2999UL, 3000UL, 6002UL, 32768UL,
                       65279UL, 65280UL, 65535UL, 65536UL, 0xffffffUL}) {
        uint32_t remaining=t+1;
        uint64_t elapsed=0;
        while(remaining) {
            uint16_t top=CompareDeadline::firstTop(remaining-1,0);
            remaining=CompareDeadline::remaining(remaining-1,top,false);
            elapsed+=uint32_t(top)+1;
            assert(elapsed+remaining==uint64_t(t)+1);
        }
        assert(elapsed==uint64_t(t)+1);
    }
    uint64_t vectors=0, nominal=0, service=0, ambiguous=0, late=0;
    for (uint32_t seed=1;seed<=32;++seed) {
        uint32_t rng=seed*0x9e3779b9UL;
        for (unsigned i=0;i<10000;++i) {
            const uint32_t original=1+random32(rng)%200000;
            uint32_t remaining=original;
            uint64_t elapsed=0;
            unsigned calls=0;
            while (remaining) {
                assert(++calls<2000);
                const uint32_t correction=(random32(rng)&1) ? 1+random32(rng)%51017 : 0;
                uint16_t top=CompareDeadline::firstTop(remaining-1,correction);
                const uint16_t clamp=uint16_t(101+random32(rng)%2500);
                if(top<clamp) { top=clamp; ++late; }
                const bool pending=(random32(rng)&31)==0;
                const uint32_t next=CompareDeadline::remaining(remaining-1,top,pending);
                if(pending) {
                    assert(next==remaining);
                    // Sticky compare may be serviced immediately. Credit
                    // no time in scheduler; oracle may have progressed.
                    elapsed+=random32(rng)%uint32_t(top+1UL);
                    ++ambiguous;
                } else {
                    elapsed+=uint32_t(top)+1UL;
                    if (next) assert(elapsed+next>=original);
                }
                ++vectors;
                if(next) ++service;
                else { ++nominal; assert(elapsed>=original); }
                remaining=next;
            }
        }
    }
    assert(nominal==320000 && service && ambiguous && late);
    std::cout << "Compare deadline " << nominal << " nominal events, " << vectors
              << " vectors, " << service << " service-only, " << ambiguous
              << " ambiguous, " << late << " clamped; no premature nominal event\n";
}
