#include "../../Repetier/MotionNumericDomain.h"
#include <cassert>
#include <cstring>
#include <cstdio>
#include <random>
using namespace MotionNumericDomain;
int main() {
    int32_t out=42;
    for (float v : {NAN, INFINITY, -INFINITY, 2147483648.0f, -2147483648.0f})
        assert(!roundStep(v,out) && out==42);
    assert(roundStep(2147483520.0f,out)&&out==2147483520);
    assert(roundStep(-2147483520.0f,out)&&out==-2147483520);
    assert(!delta(INT32_MIN,0,out));
    assert(!delta(INT32_MAX,-1,out));
    assert(delta(INT32_MIN,-1,out)&&out==INT32_MAX);
    assert(delta(INT32_MAX,0,out)&&out==-INT32_MAX);
    std::mt19937 rng(3201490);
    for(unsigned i=0;i<1000000;++i){
        uint32_t raw=rng(); float f; memcpy(&f,&raw,4);
        const bool ok=std::isfinite(f) && double(f)>-2147483648.0 && double(f)<2147483648.0;
        out=42; assert(roundStep(f,out)==ok);
        if(ok) assert(out==std::llround(double(f))); else assert(out==42);
        int32_t x,y; raw=rng();memcpy(&x,&raw,4);raw=rng();memcpy(&y,&raw,4);
        int64_t d=int64_t(y)-x;out=42;
        bool good=d>=-int64_t(INT32_MAX)&&d<=INT32_MAX;
        assert(delta(x,y,out)==good);
        assert(good?out==d:out==42);
    }
    assert(!acceleration(NAN,280));
    assert(!acceleration(-1,280));
    assert(!acceleration(INFINITY,280));
    assert(!acceleration(0,280));
    assert(acceleration(1000,280));
    assert(!acceleration(1024000000.0f,1));
    puts("1000000 conversion and 1000000 signed difference cases PASS");
}
