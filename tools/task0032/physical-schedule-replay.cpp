#include "physical-schedule.h"
#include <cassert>
#include <cstdio>
#include <random>
#include <tuple>
using namespace MotionAdmission;
static bool legal(const Envelope& e, uint32_t p, uint8_t h, uint8_t n) {
    unsigned prev=0;
    uint64_t own=0;
    for (unsigned i=1;i<=n;++i) {
        const unsigned end=(i*h)/n, g=end-prev; prev=end;
        if (g>e.maxGroup || uint64_t(g)*p>e.maxCompareTicks) return false;
        const auto& c=e.groups[g];
        const auto floor=i==n?c.publicationMinPeriod:c.regularMinPeriod;
        const auto cycles=i==n?c.publicationOwn:c.regularOwn;
        if (!cycles || !floor || floor>p) return false;
        own+=cycles;
    }
    return own*e.ownDenominator<=uint64_t(h)*p*e.ownNumerator;
}
int main() {
    std::mt19937 rng(3201436);
    unsigned long cases=0;
    for (unsigned iteration=0;iteration<400;++iteration) {
        GroupCost c[MaxSlots+1]{};
        for (auto& x:c) x={uint32_t(rng()%300),uint32_t(rng()%400),uint32_t(rng()%40),uint32_t(rng()%60)};
        Envelope e{c, uint32_t(100+rng()%4000),uint16_t(1+rng()%16),16,
                   uint8_t(1+rng()%20), uint8_t(1+rng()%20)};
        for (uint32_t phase=1;phase<=40;++phase) for (uint32_t req: {1u,20u,51u,127u,511u}) {
            auto s=select(e,req,phase);
            // Independent enumeration with monotone binary search
            // tests every actual group in the balanced partition.
            auto key=std::make_tuple(UINT32_MAX,255u,255u);
            for (unsigned h=1;h<=e.maxProfileSlots && h<=phase;++h) for (unsigned n=1;n<=h;++n) {
                if (h<phase && h%n) continue;
                const unsigned maxg=(h+n-1)/n;
                uint32_t lo=req,hi=e.maxCompareTicks/maxg;
                if (lo>hi || !legal(e,hi,h,n)) continue;
                while (lo<hi) { auto mid=lo+(hi-lo)/2; if (legal(e,mid,h,n)) hi=mid; else lo=mid+1; }
                const auto k=std::make_tuple(lo,maxg,255-h);
                if(k<key)key=k;
            }
            assert(s.valid()==(std::get<0>(key)!=UINT32_MAX));
            if(s.valid()) {
                assert(key==std::make_tuple(s.period,unsigned(s.maxPhysical()),255u-s.slots));
                unsigned sum=0;for(unsigned i=0;i<s.groups;++i)sum+=s.groupAt(i);
                assert(sum==s.slots && s.groupAt(s.groups-1)==s.maxPhysical());
                assert(legal(e,s.period,s.slots,s.groups));
            }
            ++cases;
        }
    }
    Envelope bad{}; assert(!select(bad,1,1).valid());
    GroupCost c[2]{{},{1,1,1,1}};
    Envelope edge{c,UINT32_MAX,1,1,1,1};
    assert(select(edge,UINT32_MAX,UINT32_MAX).period==UINT32_MAX);
    assert(!select(edge,0,1).valid() && !select(edge,1,0).valid());
    std::printf("%lu selector cases passed\n", cases);
}
