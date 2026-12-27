// Host arithmetic probe. paceShortMove and production defaults are prepended
// by solo_pacing.py. The optional neutral policies below are diagnostics.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include "MotionNumericDomain.h"
#include "PreparedQueuedProfile.h"
#include "ExtrusionPlanner.h"
#include "FastRoot98.h"
struct InterruptProtectedBlock { InterruptProtectedBlock() { } };
#include "DigitCompensation.h"

constexpr uint32_t cpu=16000000;
constexpr float xy=XYAXIS_STEPS_PER_MM;
static_assert(xy==152.38f && LOW_TICKS_PER_MOVE==250000 && MOVE_CACHE_LOW==10, "stock X");
static_assert(EXTRUDE_MAXLENGTH==100.f, "length policy");

// Pure X, or X-primary XY, at M220=100. No active refill estimate. For these
// cases the ordinary host floor and all non-X feed limits are inactive.
struct Sample {
    float request, paced, full, length;
    int rate, limit, unpaced, baseline, earlyUpper;
};
static Sample sample(int n,int y,int feed,int depth) {
    using namespace MotionNumericDomain;
    float speed;
    assert(scaleFeedrate(float(feed),100,1.f,speed));
    const float x=n*(1.f/xy), dy=y*(1.f/xy), square=x*x+dy*dy;
    const float exact=std::sqrt(square);
    const float upper=fastGeometryUpperRoot(square);
    const float length=depth<MOVE_CACHE_LOW ? exact : upper;
    assert(length>=exact && speed>length/n);
    const float request=cpu*length/speed;
    const float paced=paceShortMove(request,depth);
    assert(paced>=request);
    const auto ticks=[](float v) -> int {
        int32_t result;
        assert(timerTicks(v,result));
        return result;
    };
    const int axis=std::max(512,ticks(x*(float(cpu)/n)/MAX_FEEDRATE_X));
    const int limit=std::max(ticks(paced/n),axis);
    const int unpaced=std::max(ticks((cpu*exact/speed)/n),axis);
    assert(limit>=unpaced && limit<=int(cpu));
    const int rate=cpu/limit;
    const auto pacedRate=[&](float metric) {
        const auto period=paceShortMove(cpu*metric/speed,depth)/n;
        return int(cpu/std::max(ticks(period),axis));
    };
    return {request,paced,length*(float(rate)/n),length,rate,limit,int(cpu/unpaced),
            pacedRate(exact),pacedRate(upper)};
}

static void pacing() {
    // Exact integer-rate projection for every interval used by the short
    // divider. The second branch performs the full integer division.
    for (uint32_t interval=512;interval<=65535;++interval) {
        const auto d=uint16_t(interval);
        const auto q=uint16_t(PreparedDirectProfile::ceilEnergyPeriod(d));
        const int extra=!(q&1) && uint16_t(uint32_t(q)*d)!=uint16_t(2*cpu);
        assert(unsigned((q>>1)-extra)==cpu/d);
    }
    for (int q=0;q<=10;++q) {
        unsigned down=0,up=0,positive=0,negative=0,equal=0;
        double maxDelta=0,maxRatio=0;
        unsigned activeDown=0,hypUp=0,hypDown=0;
        int fastest=0,shorter=0,oldRate=0,newRate=0,hypN=0,hypF=0;
        double increase=0;
        const auto cruise=[](int r) { return int((cpu+r-1)/r); };
        int worstN=0,worstF=0;
        for (int n=2;n<=64;++n) {
            int previous=0;
            for (int f=1;f<=9000;++f) {
                const Sample s=sample(n,0,f,q);
                if (f>1) {
                    down+=s.rate<previous;
                    up+=s.rate>previous;
                }
                previous=s.rate;
                assert(s.rate<=s.unpaced && s.rate<=s.baseline);
                activeDown+=s.rate<s.baseline;
                const int delta=s.earlyUpper-s.baseline;
                hypUp+=delta>0;
                hypDown+=delta<0;
                fastest=std::max(fastest,delta);
                shorter=std::max(shorter,cruise(s.baseline)-cruise(s.earlyUpper));
                if (double(delta)/s.baseline>increase) {
                    increase=double(delta)/s.baseline;
                    oldRate=s.baseline; newRate=s.earlyUpper;
                    hypN=n; hypF=f;
                }
                // Compare against the binary32 duration *before* interval
                // truncation, using exact binary64 products for both signs.
                const double excess=s.rate*double(s.paced)-double(cpu)*n;
                positive+=excess>0;
                negative+=excess<0;
                equal+=excess==0;
                maxDelta=std::max(maxDelta,excess/s.paced);
                if (excess>maxRatio*cpu*n) {
                    maxRatio=excess/(double(cpu)*n);
                    worstN=n; worstF=f;
                }
            }
        }
        assert(positive+negative+equal==567000 && down+up<=566937);
        assert((q<2)==(down>0));
        std::printf("depth %d %u %u %u %u %u %.9f %.9f %d %d\n",
                    q,down,up,positive,negative,equal,maxDelta,100*maxRatio,worstN,worstF);
        assert((q<2)==(hypUp>0) && (q==10)==(activeDown>0));
        std::printf("metric %d %u %u %u %d %.9f %.9f %d %d %d %d %d\n",
                    q,activeDown,hypUp,hypDown,fastest,fastest/double(xy),100*increase,shorter,
                    hypN,hypF,oldRate,newRate);
    }
    assert(sample(30,0,5880,0).rate==700);
    assert(sample(38,0,600,0).rate==1523);
    const auto slow=sample(2,0,600,0);
    assert(slow.full<1.f);
    std::printf("slow 2 600 %d %.7f\n",slow.rate,slow.full);
    for (int q=0;q<=2;++q) {
        for (int f:{240,600,3600}) {
            const Sample s=sample(8,0,f,q);
            std::printf("startup %d %d %d %.7f\n",q,f,s.rate,s.full);
        }
    }
}

static void neutral() {
    // Actual admitted flow pairs at saturation. This is the nominal
    // configuration rule, not a bound on pulses during a ramp or pressure trip.
    int trials=0,clipped=0;
    for (int a=30;a<=100;++a) for (int requested=5;requested<=100;++requested) {
        DigitCompensation dc(1200,2000);
        const volatile char bed=1;
        dc.setFlowProfile({1200,2000,int8_t(a-100),int8_t(requested-100)});
        const int speed=std::max(requested,(500+a-1)/a);
        assert(dc.flowProfile().speedPercent==speed-100 && a*speed>=500);
        for (int i=0;i<110;++i) {
            const auto prior=dc.feedrateFactor();
            dc.observe(3000,bed,[]{return true;});
            assert(std::fabs(dc.feedrateFactor()-prior)<=.010001f);
        }
        assert(dc.extrusionFactor()==a/100.f && dc.feedrateFactor()==speed/100.f);
        assert(dc.intervalScale()==(speed==100?0:uint16_t(1024.f/(speed/100.f))));
        if (a==30 && requested==5) {
            assert(speed==17 && dc.intervalScale()==6023);
            // Counterexample to changing the E factor AFTER the length
            // check. Nothing resembling this change runs in the firmware.
            const float m221=3.f, delta=34.f;
            assert(delta*m221*dc.extrusionFactor()<=EXTRUDE_MAXLENGTH);
            assert(delta*m221>EXTRUDE_MAXLENGTH);
            ExtrusionPlanner planner;
            ExtrusionPlanner::Prepared before, after;
            assert(planner.prepareSteps({delta,0},m221*dc.extrusionFactor(),280,before));
            assert(planner.prepareSteps({delta,0},m221,280,after));
            assert(before.steps==8568 && after.steps==28560);
            assert(int(200*xy+.5f)==30476 && 30476>after.steps);
            std::printf("length %d %d\n",before.steps,after.steps);
        }
        clipped+=requested<speed;
        ++trials;
    }
    std::printf("profiles %d %d\n",trials,clipped);
    assert(trials==6816 && clipped==294);
    using namespace PreparedQueuedProfile;
    assert(targetEnergy(1,20480)==0 && targetEnergy(1,0)==1);
    assert(reductionRestFloor(1,20480)==640000000 && reductionRestFloor(1,0)==32000000);
    // h=floor(N/L). Project the continuous 1 mm/s plateau onto the
    // integer rate directly, separately from any braking or rest timing.
    const auto goal=[](int m,int h,int scale) {
        const int reduced=scale?int(uint32_t(m)*1024/scale):m;
        assert(targetEnergy(m,scale)==uint32_t(reduced)*reduced);
        return std::min(m,std::max(h,reduced));
    };
    for (int scale:{0,1024,1064,2048,6023,20480}) {
        int prior=0;
        for (int m=1;m<=31250;++m) {
            const int candidate=goal(m,152,scale);
            assert(candidate>=prior && candidate<=m);
            if (m<=152 || !scale) assert(candidate==m);
            prior=candidate;
        }
    }
    // A rounded reciprocal cap derived from the nominal full speed
    // can oscillate even under fixed pressure. Every path has a valid
    // XY distance and an unpaced request at the two adjacent F values.
    for (int mode=0;mode<3;++mode) {
        const int n=mode==2?6:5,y=n-1,feed=mode==0?71:mode==1?64:62;
        int previous=0;
        for (int f=feed;f<=feed+1;++f) {
            const auto s=sample(n,y,f,0);
            assert(s.paced==s.request && s.full>1.f);
            const int h=int(n/s.length);
            const float k=s.full*1024.f;
            const int cap=mode==0?int(k):mode==1?int(std::round(k)):int(std::ceil(k));
            const int rounded=s.rate*1024/std::min(20480,cap);
            assert(goal(s.rate,h,20480)==h);
            if (previous) assert(rounded+1==previous);
            previous=rounded;
            std::printf("cap %d %d %d %d %d %d %d %d\n",mode,n,y,f,s.rate,cap,rounded,h);
        }
    }
    // A counterexample if a draft's corrected E geometry is fed back
    // into the linear 1..2 blend. Preview only, never commit this draft.
    ExtrusionPlanner e;
    e.restoreStepRemainder(-.4f);
    float amount=1.f,v;
    assert(MotionNumericDomain::scaleFeedrate(640,100,1.f,v));
    for (int i=0;i<4;++i) {
        ExtrusionPlanner::Prepared r{};
        assert(e.prepareSteps({19.f/280,0.f},amount,280,r));
        assert(r.steps==(i%2 ? 5 : 19));
        const int n=std::max(6,int(r.steps));
        const float x=6*(1.f/xy),de=r.steps*(1.f/280);
        const float length=std::max(std::sqrt(x*x),de);
        const float period=paceShortMove(cpu*length/v,0)/n;
        assert(period>=512 && period>x*(float(cpu)/n)/150 && period>de*(float(cpu)/n)/25);
        int32_t ticks;
        assert(MotionNumericDomain::timerTicks(period,ticks));
        const float full=length*(float(cpu/ticks)/n);
        const float blend=std::max(0.f,std::min(1.f,full-1.f));
        const float next=1.f-.7f*blend;
        assert(i%2 ? next==1 : next<.31f);
        std::printf("feedback %d %.7f %d %.7f %.7f\n",i,amount,int(r.steps),full,next);
        amount=next;
    }
    // 1..2 mm/s E transition, using the uncorrected segment speed at
    // frozen X geometry. Only a proposed shape, never applied to a move.
    for (int f:{240,600,3600}) {
        const auto s=sample(8,0,f,0);
        const float blend=std::max(0.f,std::min(1.f,s.full-1.f));
        const float amount=1.f-.7f*blend;
        const float speed=std::min(s.full,std::max(1.f,.17f*s.full));
        assert(amount>=.3f && speed==1.f);
        std::printf("blend %d %.7f %.7f %.7f\n",f,s.full,amount,speed);
    }
}

int main() {
    pacing();
    neutral();
}
