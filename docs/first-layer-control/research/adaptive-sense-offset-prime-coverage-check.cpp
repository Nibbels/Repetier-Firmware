#include <cassert>
#include <cmath>
#include <cstdio>
#include <initializer_list>
struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };
#include "DigitCompensation.h"

int main() {
    const volatile char bed = 1;
    for (int16_t digits : {1000,2250,3000,3750,4500,6000}) {
        DigitCompensation dc(1500,4500);
        dc.setFlowProfile({1500,4500,-70,-83});
        float feed[140], amount[140];
        for (unsigned i=0;i<140;++i) {
            dc.observe(digits,bed,[]{return true;});
            feed[i]=dc.feedrateFactor(); amount[i]=dc.extrusionFactor();
        }
        unsigned first=3; // filter not primed at visits 1..3
        while (first<140 && feed[first]!=feed[139]) ++first;
        assert(first<140);
        for(unsigned i=first;i<140;++i) assert(feed[i]==feed[139]);
        const double fraction=digits<=1500?0:digits>=4500?1:(digits-1500)/3000.0;
        assert(std::fabs(feed[139]-(1-.83*fraction))<1e-6);
        assert(std::fabs(amount[139]-(1-.70*fraction))<1e-6);
        std::printf("constant=%d first_final_factor_visit=%u feed=%.8f amount=%.8f scale=%u\n",int(digits),first+1,double(feed[139]),double(amount[139]),unsigned(dc.intervalScale()));
    }
    DigitCompensation hot(1500,4500);
    hot.setFlowProfile({1500,4500,-70,-83});
    for(unsigned i=0;i<140;++i)hot.observe(4500,bed,[]{return true;});
    hot.resetFlow();
    assert(hot.feedrateFactor()==1 && hot.extrusionFactor()==1);
    hot.observe(1000,bed,[]{return true;});
    assert(hot.filteredDigits()==3625 && hot.feedrateFactor()<1);
    std::printf("preconditioned filter after resetFlow and next 1000 digits: filtered=%d feed=%.8f amount=%.8f\n",hot.filteredDigits(),double(hot.feedrateFactor()),double(hot.extrusionFactor()));
    std::puts("actual DigitCompensation constant-force and retained-filter history PASS");
}
