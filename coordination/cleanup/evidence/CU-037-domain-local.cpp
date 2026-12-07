#include "BedTemperatureLimit.h"
#include <cassert>
#include <algorithm>
#include <cstdio>
int maxTarget(int c){return c>=40 && c<=150?c-10:0;}
bool accepted(int c){return c==0||(c>=40&&c<=150);}
int main(){
    unsigned n=0, caps=0, targetDiff=0, uiDiff=0;
    for(int a=0;a<256;++a){
        BedTemperatureLimit first{uint8_t(a)};
        assert(first.commissioned()==(accepted(a)?a:0));
        assert(first.monitor()==(a>=40&&a<=150?a:120));
        assert(first.maximumTarget()==maxTarget(a));
        for(int b=0;b<256;++b){
            auto v=first;
            assert(v.publish(uint8_t(b))==accepted(b));
            assert(v.commissioned()==(accepted(b)?b:0));
            assert(v.monitor()==(b>=40&&b<=150?b:first.monitor()));
            assert(v.maximumTarget()==maxTarget(b));
            ++n;
        }
        const int cap=first.maximumTarget();
        assert(std::min(180,cap)==cap && std::min(160,cap)==cap);
        if(std::min(80,cap)!=cap) ++targetDiff;
        if(std::min(80,cap)!=cap) ++uiDiff;
        ++caps;
    }
    assert(BedTemperatureLimit::MaximumStoredTargetC==140);
    assert(targetDiff==60 && uiDiff==60);
    std::printf("Exact BedTemperatureLimit.h: %u transitions PASS; %u cap states PASS; %u lower-target / %u lower-UI cap differing states\n",n,caps,targetDiff,uiDiff);
}
