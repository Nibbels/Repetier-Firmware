#include "../../Repetier/MotionNumericDomain.h"
#include "junction-reference.h"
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
    // Compare the exact predecessor of the first rejected binary32
    // speed with a wide independent energy oracle over the full domain.
    unsigned limited=0;
    for(unsigned i=0;i<200000;++i) {
        const uint16_t maximum=1+rng()%39900;
        const float full=std::ldexp(0.5f+(rng()%1000000)*.0000005f,int(rng()%36)-19);
        const float anchor=full*(1+rng()%10000)*.0001f;
        const float requested=full*(1+rng()%10000)*.0001f;
        // Logarithmic acceleration mix plus short segments ensures a
        // meaningful fraction of actual clipping, not just trivial caps.
        const uint32_t accel=62+rng()%((1UL<<(7+rng()%23))-61);
        const uint32_t steps=i&1?1+rng()%16:1+(rng()>>1);
        const float inv=1.0f/full;
        const auto energy=[&](float v) {
            const float factor=v*inv;
            const uint32_t rate=std::min<float>(maximum,maximum*factor);
            return uint64_t(rate)*rate;
        };
        const uint64_t allowed=energy(anchor)+2ULL*accel*steps;
        const float cap=Task0032Reference::referenceProfileSpeed(anchor,requested,inv,maximum,accel,steps);
        assert(cap<=requested && energy(cap)<=allowed);
        if(energy(requested)<=allowed)assert(cap==requested);
        else {
            ++limited;
            assert(cap>=anchor && cap<requested);
            assert(energy(nextafterf(cap,INFINITY))>allowed);
        }
    }
    assert(limited>20000);
    printf("200000 exact quantized profile reachability bounds PASS (%u clipped)\n",limited);
    // The production rest-only helper must preserve the exact old cap
    // and returned rate, including zero, broad operands and short ramps.
    std::mt19937 restRng(0x00321206);
    unsigned restLimited=0,restUnchanged=0;
    for(unsigned i=0;i<350000;++i) {
        const uint16_t maximum=uint16_t(1+restRng()%31250);
        const uint32_t accel=i<250000 ? 62+restRng()%1023999938UL : 62+restRng()%250000;
        const uint32_t steps=i<250000 && i%3!=0 ? 1+restRng()%2147483647UL : 1+restRng()%64;
        const float inv=i<250000 ?
            floatFromBits(((1+restRng()%245)<<23)|(restRng()&0x7fffffUL)) :
            1.f/(0.01f+float(restRng()%1000000)*0.001f);
        const float full=1.f/inv;
        if(!positive(full)||!positive(inv*maximum))continue;
        float requested=full*(float(restRng()%65537)/65536.f);
        if(i%5==0)requested=full;
        if(i%5==1)requested=nextafterf(full,0.f);
        if(i%17==0)requested=0.f;
        if(!finite(requested)||requested<0||requested>full)continue;
        const float factor=requested*inv;
        if(!finite(factor)||!finite(factor*maximum))continue;
        const float old=Task0032Reference::referenceProfileSpeed(0.f,requested,inv,maximum,accel,steps);
        uint16_t rate=UINT16_MAX;
        const float cap=limitRestProfileSpeed(requested,inv,maximum,accel,steps,rate);
        assert(bits(cap)==bits(old) && rate==quantizedProfileRate(old,inv,maximum));
        const uint64_t energy=2ULL*accel*steps;
        assert(uint64_t(rate)*rate<=energy);
        if(cap==requested)++restUnchanged;
        else {
            ++restLimited;
            const uint16_t neighbor=quantizedProfileRate(nextafterf(cap,INFINITY),inv,maximum);
            assert(uint64_t(neighbor)*neighbor>energy);
        }
    }
    assert(restLimited>20000 && restUnchanged>100000);
    printf("%u exact rest caps/rates PASS (%u clipped, %u unchanged)\n",
           restLimited+restUnchanged,restLimited,restUnchanged);
    // Compare the simplified domain to the original integer conversion
    // and binary32 Q18 expression, especially both adjacent float ranges.
    // Independent retired predicate (not a call to the new integer guard).
    const auto oldPrimary=[](uint32_t steps) {
        if (!steps || steps > uint32_t(INT32_MAX)) return false;
        const float scaled = 262144.0f * float(steps) / 16000000.0f;
        return scaled >= 1.0f && scaled < 16777216.0f;
    };
    for (uint32_t x=0;x<1000000;++x) assert(primaryAccelerationFits(x)==oldPrimary(x));
    for (uint32_t x=1022999968u;x<1024999968u;++x) assert(primaryAccelerationFits(x)==oldPrimary(x));
    std::mt19937 q18Rng(0x513138u);
    for (unsigned i=0;i<2000000;++i) {
        const uint32_t x=q18Rng();
        assert(primaryAccelerationFits(x)==oldPrimary(x));
    }
    for (uint32_t x:{uint32_t(INT32_MAX),uint32_t(INT32_MAX)+1u,UINT32_MAX})
        assert(primaryAccelerationFits(x)==oldPrimary(x));
    assert(!primaryAccelerationFits(61) && primaryAccelerationFits(62));
    assert(primaryAccelerationFits(1023999967u) && !primaryAccelerationFits(1023999968u));
    puts("5000003 exact retired Q18 admission comparisons PASS");
    const auto oldAcceleration=[&](float a,float s) {
        if (!(a>=FLT_MIN && a<=FLT_MAX && s>=FLT_MIN && s<=FLT_MAX)) return false;
        const float steps=a*s;
        if (!(steps>=1.0f && steps<2147483648.0f)) return false;
        return oldPrimary(uint32_t(steps));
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
    assert(cartesianGeometry(80,230,0));
    assert(cartesianGeometry(2560,200,1.3f));
    assert(!cartesianGeometry(4.99f,230,0)); // below the qualified XY calibration interval
    assert(!cartesianGeometry(80,0.001f,0)); // zero travel steps
    assert(!cartesianGeometry(80,NAN,0));
    assert(!cartesianGeometry(80,-1,0));
    assert(!cartesianGeometry(65536,200,1));
    assert(!cartesianGeometry(1,200,.5f)); // zero overtravel
    assert(xyToolOffset(36,6000) && xyToolOffset(-2,6000));
    assert(!xyToolOffset(INFINITY,6000) && !xyToolOffset(NAN,6000));
    assert(!xyToolOffset(1e9f,6000));
    assert(cartesianGeometry(1,2147483392.0f,1.3f));
    assert(!cartesianGeometry(1,2147483648.0f,1.3f));
    // Prove the independent domains compose, including the actual
    // float expression and signed integer narrowing in Homing.cpp.
    // Exercise both signs of both tool offsets, tool switch and home
    // delta, with a widened oracle (never convert an invalid product).
    unsigned acceptedGeometry=0;
    const auto checkComposition=[&](float steps,float length,float offset0,float offset1) {
        if(!axisResolution(steps,100,6000) || !cartesianGeometry(steps,length,0) ||
           !xyToolOffset(offset0,6000) || !xyToolOffset(offset1,6000)) return;
        ++acceptedGeometry;
        const float maximumOffset=std::max(fabsf(offset0),fabsf(offset1));
        const float maximum=steps*(length+maximumOffset);
        const float tool0=steps*offset0,tool1=steps*offset1;
        assert(maximum>=1 && double(maximum)<2147483648.0);
        assert(double(fabsf(tool0))<2147483648.0 && double(fabsf(tool1))<2147483648.0);
        const int64_t maxSteps=int64_t(maximum);
        const int64_t off=std::max(std::abs(int64_t(tool0)),std::abs(int64_t(tool1)));
        assert(2*(maxSteps+2*off)<=INT32_MAX);
        assert(double(fabsf((offset1-offset0)*steps))<2147483648.0);
        const float mmPerStep=1.0f/steps;
        for(float tool:{offset0,offset1}) {
            const float delta=(float(off)*mmPerStep-tool)*steps;
            assert(double(fabsf(delta))<2147483648.0);
            assert(maxSteps+std::abs(int64_t(delta))<=INT32_MAX);
        }
    };
    for(unsigned i=0;i<1000000;++i) {
        const float steps=1+(rng()%200000);
        const float length=.01f+(rng()%2000000)*.01f;
        const float offset0=(int32_t(rng()%200001)-100000)*.01f;
        const float offset1=(int32_t(rng()%200001)-100000)*.01f;
        checkComposition(steps,length,offset0,offset1);
    }
    // Adjacent floats at the resolution, offset and travel boundaries.
    const float offsetLimit=xyOffsetMmLimit(6000);
    for(float steps:{170666.0f,nextafterf(1024000000.0f/6000.0f,0),152.38f,5.0f}) {
        for(float length:{xyTravelStepsLimit/steps,nextafterf(xyTravelStepsLimit/steps,0),245.0f}) {
            checkComposition(steps,length,offsetLimit,-offsetLimit);
            checkComposition(steps,length,-offsetLimit,offsetLimit);
        }
    }
    assert(acceptedGeometry>1000);
    puts("1000000 independent Cartesian geometry/tool composition cases PASS");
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
    ExtrusionPlanner staged;
    // Freeze the original pre-CU052 RNG position and old planSteps results
    // (ad3f7b4002b6, old header f7b284ef6). Each 10k-step block hashes
    // ordered uint32 step counts and binary32 remainder bits.
    std::mt19937 extrusionRng(3201490);
    extrusionRng.discard(12526734);
    constexpr uint64_t expectedDigests[] = {
        UINT64_C(0xdcb2b3bfb1db46d6), UINT64_C(0xb512277f659318bc), UINT64_C(0x1115ca55cb6e99e7), UINT64_C(0xefd75d4530a85c89),
        UINT64_C(0x4cb75658bd0c4bc2), UINT64_C(0x651b0c302e54d3ca), UINT64_C(0xcb3c8c5a3f162c5e), UINT64_C(0xc28e6c92c126608a),
        UINT64_C(0x72f7a4b038b5a19d), UINT64_C(0x111985178badb84c), UINT64_C(0x51c9db541870b466), UINT64_C(0x81b84d8493e7377a),
        UINT64_C(0xd2062d6088e8403b), UINT64_C(0xad8490c099322e36), UINT64_C(0x877dd51b08f4b3fb), UINT64_C(0x42a2b8560f75905a),
        UINT64_C(0x25432a2f25eb5f78), UINT64_C(0xbd7119db8d1af9ce), UINT64_C(0x9fc19505401040fb), UINT64_C(0xfe271eaec421033b)
    };
    uint64_t digest=UINT64_C(14695981039346656037);
    float logical=0;
    ExtrusionPlanner::LogicalPosition previousTarget{0,0};
    for(unsigned i=0;i<200000;++i) {
        logical+=(int32_t(extrusionRng()%20001)-10000)*0.00001f;
        const float carry=float(int32_t(extrusionRng()%2001)-1000)*1e-8f;
        const float flow=.1f+float(extrusionRng()%300)/100.f;
        ExtrusionPlanner::Prepared next{};
        assert(staged.prepareSteps({logical,carry},flow,282.7f,next));
        const float requestedMM=(logical-previousTarget.mm)+(carry-previousTarget.remainderMM);
        assert(next.requestedSteps==requestedMM*flow*282.7f);
        uint32_t rawRemainder;
        memcpy(&rawRemainder,&next.remainder,sizeof(rawRemainder));
        digest=(digest^uint32_t(next.steps))*UINT64_C(1099511628211);
        digest=(digest^rawRemainder)*UINT64_C(1099511628211);
        if((i+1)%10000==0) {
            assert(digest==expectedDigests[i/10000]);
            digest=UINT64_C(14695981039346656037);
        }
        const float previous=staged.stepRemainder();
        ExtrusionPlanner::Prepared invalid{{1,2},3,4,5};
        assert(!staged.prepareSteps({INFINITY,0},flow,282.7f,invalid));
        assert(invalid.target.mm==1 && invalid.target.remainderMM==2 && invalid.steps==3 && invalid.remainder==4);
        assert(invalid.requestedSteps==5 && staged.stepRemainder()==previous);
        staged.commitPrepared(next);
        previousTarget=next.target;
        assert(staged.stepRemainder()==next.remainder);
    }
    puts("1000000 conversion and 1000000 signed difference/direct endpoint cases PASS");
    puts("200000 extrusion previews and unchanged-state rejection cases PASS");
}
