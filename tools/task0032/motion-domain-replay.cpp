#include "../../Repetier/MotionNumericDomain.h"
#include "../../Repetier/ExtrusionPlanner.h"
#include "../../Repetier/DirectPosition.h"
#include <cassert>
#include <cstring>
#include <cstdio>
#include <random>
#include <limits>
#include <algorithm>
using namespace MotionNumericDomain;
int main() {
    int32_t out=42;
    for (float v : {NAN, INFINITY, -INFINITY, 2147483648.0f, -2147483648.0f})
        assert(!roundStep(v,out) && out==42);
    assert(roundStep(2147483520.0f,out)&&out==2147483520);
    // Exact integer endpoints may not themselves be representable in float.
    for(float v:{-FLT_MAX,-2147483648.0f,-16777216.0f,-1.9f,0.0f,1.9f,16777216.0f,2147483648.0f,FLT_MAX}) {
        for(int32_t hi:{5,16777217,INT32_MAX}) {
            assert(clampTruncated(v,-hi,hi,out));
            const double n=std::trunc(double(v));
            assert(out==int32_t(std::max(-double(hi),std::min(double(hi),n))));
        }
    }
    out=42;assert(!clampTruncated(INFINITY,0,5,out)&&out==42);
    assert(!clampTruncated(NAN,0,5,out)&&out==42);
    assert(clampTruncated(2.9f,0,5,out)&&out==2);
    assert(!clampTruncated(0,5,0,out)&&out==2);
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
    // Independent wide arithmetic and binary32 conversion reference.
    std::mt19937 rampRng(3201544);
    for (unsigned i=0;i<1000000;++i) {
        uint32_t raw=rampRng(); float rate; memcpy(&rate,&raw,4);
        const uint16_t limit=rampRng();
        const uint16_t expected=!std::isfinite(rate)||rate<=0 ? 0
            : rate>=limit ? limit : uint16_t(rate);
        assert(profileRate(rate,limit)==expected);
        const uint32_t a=rampRng()>>1,d=rampRng()>>1,n=rampRng()>>1;
        uint32_t aa=a,dd=d; fitRamps(aa,dd,n);
        assert(aa<=a && dd<=d);
        assert(uint64_t(aa)+dd==std::min(uint64_t(a)+d,uint64_t(n)));
        const uint64_t excess=uint64_t(a)+d>n ? uint64_t(a)+d-n : 0;
        const uint64_t ra=std::max(excess>d ? excess-d : 0,
                                  std::min(uint64_t(a),(excess+1)/2));
        assert(aa==a-ra && dd==d-(excess-ra));
    }
    for (uint32_t a=0;a<40;++a) for (uint32_t d=0;d<40;++d)
        for (uint32_t n=0;n<80;++n) {
            uint32_t aa=a,dd=d;fitRamps(aa,dd,n);
            assert(aa<=a && dd<=d && aa+dd==std::min(a+d,n));
        }
    puts("1000000 bounded rates, 1000000 large and 128000 small ramp fits PASS");
    // Compare the simplified domain to the original integer conversion
    // and binary32 Q18 expression, especially both adjacent float ranges.
    const auto oldAcceleration=[](float a,float s) {
        if (!(a>=FLT_MIN && a<=FLT_MAX && s>=FLT_MIN && s<=FLT_MAX)) return false;
        const float steps=a*s;
        if (!(steps>=1.0f && steps<2147483648.0f)) return false;
        uint32_t q;
        return scaledAcceleration(uint32_t(steps),q);
    };
    for(float center:{62.0f,1024000000.0f}) {
        for(int32_t d=-4096;d<=4096;++d) {
            uint32_t raw=bits(center)+d;float x;memcpy(&x,&raw,4);
            assert(acceleration(x,1)==oldAcceleration(x,1));
        }
    }
    for(unsigned i=0;i<1000000;++i) {
        uint32_t ar=rng(),sr=rng();float a,s;memcpy(&a,&ar,4);memcpy(&s,&sr,4);
        assert(acceleration(a,s)==oldAcceleration(a,s));
    }
    assert(!acceleration(61,1) && acceleration(62,1));
    assert(!acceleration(1024000000.0f,1) && acceleration(1023999936.0f,1));
    assert(!normalPositive(std::numeric_limits<float>::denorm_min()));
    assert(axisResolution(152.38f,100,6000));
    assert(axisResolution(1280,5,100));
    assert(!axisResolution(2,5,100));
    assert(axisResolution(170666.0f,100,6000));
    assert(!axisResolution(170667.0f,100,6000));
    // Check the whole selectable range from the independent ingress
    // guarantee, including random actual binary32 acceleration values.
    for(unsigned i=0;i<1000000;++i) {
        const float steps=(rng()%20000000)*.01f;
        const bool z=i&1;
        const float lo=z?5:100, hi=z?100:6000;
        const bool expected=acceleration(lo,steps)&&acceleration(hi,steps);
        assert(axisResolution(steps,lo,hi)==expected);
        if(expected)assert(acceleration(lo+(hi-lo)*(rng()%10001)*.0001f,steps));
    }
    puts("1000000 independently selectable resolution/acceleration domains PASS");
    assert(cartesianGeometry(80,230,36,.1f,0));
    assert(cartesianGeometry(2560,200,0,0,1.3f));
    assert(!cartesianGeometry(4.99f,230,0,.1f,0)); // zero manual jog
    assert(!cartesianGeometry(80,0.001f,0,.1f,0)); // zero travel steps
    assert(!cartesianGeometry(80,230,NAN,.1f,0));
    assert(!cartesianGeometry(80,230,-1,.1f,0));
    assert(!cartesianGeometry(65536,200,0,0,1));
    assert(!cartesianGeometry(1,200,0,0,.5f)); // zero overtravel
    // Check near homing and overtravel boundaries using independently
    // widened arithmetic of the actual narrowed derived values.
    unsigned acceptedGeometry=0;
    for(unsigned i=0;i<1000000;++i) {
        const float steps=1+(rng()%655350);
        const float length=.01f+(rng()%10000000)*.01f;
        const float offset=(rng()%10000000)*.01f;
        const bool z=i&1;
        const float jog=steps*.1f,over=steps*1.3f;
        const float maximum=steps*(length+(z?0:offset));
        const float off=steps*offset;
        bool expected=maximum>=1 && double(maximum)<2147483648.0;
        if(z) {
            expected=expected && steps<65536 && over>=1 && over<65536;
            if(expected)expected=int64_t(maximum)+2*int64_t(over)<=INT32_MAX;
        } else {
            expected=expected && jog>=.5f && jog<65535.5f && double(off)<2147483648.0;
            if(expected)expected=2*(int64_t(maximum)+2*int64_t(off))<=INT32_MAX;
        }
        const bool actual=cartesianGeometry(steps,length,z?0:offset,.1f,z?1.3f:0);
        // All admitted values must satisfy the exact integer oracle.
        // A conservative rejection is legal only within half an ULP
        // of the positive power-of-two sum boundary.
        assert(!actual || expected);
        if(expected && !actual) {
            const double exact=double(maximum)+2*double(z?over:off);
            assert(exact>=(z?2147483648.0-64:1073741824.0-32));
        }
        if(actual)++acceptedGeometry;
    }
    assert(acceptedGeometry);
    // Exact neighbors and the half-ULP rounding boundary.
    assert(xyHomingFits(1,1073741760.0f,0));
    assert(!xyHomingFits(1,1073741824.0f,0));
    assert(!xyHomingFits(1,1073741760.0f,32));
    assert(cartesianGeometry(1,2147483392.0f,0,0,1.3f));
    assert(!cartesianGeometry(1,2147483648.0f,0,0,1.3f));
    puts("1000000 Cartesian geometry and homing-domain cases PASS");
    assert(!toolCalibration(1,1000,.25f,1));
    assert(toolCalibration(2,1000,.25f,1));
    assert(toolCalibration(9999,1000,.25f,1));
    assert(toolCalibration(262141.0f,1000,.25f,1));
    assert(!toolCalibration(262142.0f,1000,.25f,1));
    assert(!toolCalibration(262141.0f,10000,.25f,1));
    assert(!toolCalibration(1000,1e-10f,.25f,1));
    assert(!clampedAcceleration(NAN,5,100,100));
    assert(!clampedAcceleration(0,5,100,10));
    assert(clampedAcceleration(1000,5,100,10));
    assert(!clampedAcceleration(1000,5,100,10240000));
    puts("1000000 paired accelerations and 16386 exact boundary representations PASS");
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
