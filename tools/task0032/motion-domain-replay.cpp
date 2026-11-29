#include "../../Repetier/MotionNumericDomain.h"
#include "../../Repetier/ExtrusionPlanner.h"
#include "../../Repetier/DirectPosition.h"
#include <cassert>
#include <cstring>
#include <cstdio>
#include <random>
#include <limits>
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
        const int64_t endpoint=int64_t(x)+y;
        assert(DirectPosition::requestFits(x,y)==
               (y!=INT32_MIN && endpoint>=INT32_MIN && endpoint<=INT32_MAX));
    }
    assert(!acceleration(NAN,280));
    assert(!acceleration(-1,280));
    assert(!acceleration(INFINITY,280));
    assert(!acceleration(0,280));
    assert(acceleration(1000,280));
    assert(!acceleration(1024000000.0f,1));
    assert(!acceleration(-1,-280));
    assert(!acceleration(1,-280));
    assert(!timerTicks(INFINITY,out));
    assert(!timerTicks(-1,out));
    assert(timerTicks(0.9f,out) && out==0);
    assert(timerTicks(2147483520.0f,out) && out==2147483520);
    assert(!timerTicks(2147483648.0f,out));
    float rate=42;
    assert(!scaleFeedrate(INFINITY,100,10,rate)&&rate==42);
    assert(!scaleFeedrate(FLT_MAX,100,10,rate)&&rate==42);
    assert(!scaleFeedrate(std::numeric_limits<float>::denorm_min(),1,10,rate)&&rate==42);
    assert(scaleFeedrate(0,100,10,rate)&&rate==10);
    assert(scaleFeedrate(1200,100,10,rate)&&rate==1200.f*100.f*.00016666666f);
    ExtrusionPlanner old, staged;
    float logical=0;
    for(unsigned i=0;i<200000;++i) {
        logical+=(int32_t(rng()%20001)-10000)*0.00001f;
        const float carry=float(int32_t(rng()%2001)-1000)*1e-8f;
        const float flow=.1f+float(rng()%300)/100.f;
        ExtrusionPlanner::Prepared next{};
        assert(staged.prepareSteps({logical,carry},flow,282.7f,next));
        const int32_t expected=old.planSteps({logical,carry},flow,282.7f);
        assert(next.steps==expected && next.remainder==old.stepRemainder());
        const float previous=staged.stepRemainder();
        ExtrusionPlanner::Prepared invalid{{1,2},3,4};
        assert(!staged.prepareSteps({INFINITY,0},flow,282.7f,invalid));
        assert(invalid.target.mm==1 && invalid.target.remainderMM==2 && invalid.steps==3 && invalid.remainder==4);
        assert(staged.stepRemainder()==previous);
        staged.commitPrepared(next);
        assert(staged.stepRemainder()==old.stepRemainder());
    }
    puts("1000000 conversion and 1000000 signed difference/direct endpoint cases PASS");
    puts("200000 extrusion previews and unchanged-state rejection cases PASS");
}
