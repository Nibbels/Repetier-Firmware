#include "../../Repetier/RampArithmetic.h"
#include <cassert>
#include <cstdio>
#include <random>
#include <algorithm>
using namespace RampArithmetic;
static uint16_t reference(uint32_t t, uint32_t a, uint8_t e) {
    const uint64_t ticks=(uint64_t(e)<<32)|t;
    return std::min<uint64_t>(UINT16_MAX,((ticks>>8)*a)>>10);
}
int main(){
    const uint32_t values[]={0,1,2,3,4,5,255,256,257,1023,1024,1025,65534,65535,65536,65537,0x3ffff,0x40000,0x3fffff,0x400000,0xfffffe,0xffffff,0x1000000,0x1000001,0x3fffffff,0x40000000,0x7fffffff,0x80000000,0xffffff00,0xffffffff};
    unsigned n=0;
    for (uint8_t e=0;e<=4;++e) for(uint32_t a:values) for(uint32_t t:values) {
        assert(gain(t,a,e)==reference(t,a,e)); ++n;
    }
    std::mt19937 rng(3201546);
    for(unsigned i=0;i<2000000;++i){
        uint32_t t=rng(),a=rng(); uint8_t e=rng()%5;
        t>>=rng()%32;a>>=rng()%32;
        if(i%2==0)e=0;
        assert(gain(t,a,e)==reference(t,a,e));
        uint16_t v=rng(),m=rng(),d=rng();if(v>m)std::swap(v,m);
        assert(accelerate(v,m,d)==std::min<uint32_t>(uint32_t(v)+d,m));
        assert(decelerate(m,v,d)==std::max<int32_t>(v,int32_t(m)-d));
    }
    for(unsigned j=0;j<1000;++j){
        uint32_t t=rng();uint8_t e=0;uint64_t ref=t;uint32_t a=1+j%17;
        for(unsigned i=0;i<1000;++i){uint32_t dt=rng();advance(t,e,dt);ref+=dt;
            assert(t==uint32_t(ref)&&e==std::min<uint64_t>(4,ref>>32));
            assert(gain(t,a,e)==std::min<uint64_t>(65535,((ref>>8)*a)>>10));
        }
    }
    printf("%u boundary products, 2000000 randomized products and rate clamps, 1000000 wrap updates PASS\n",n);
}
