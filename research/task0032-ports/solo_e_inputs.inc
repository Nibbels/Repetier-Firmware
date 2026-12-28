// Host probe of the X44 numeric domain. Prepended production pacing and
// defaults are supplied by solo_e_inputs.py. No simulation of elapsed time.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include "MotionNumericDomain.h"
#include "ExtrusionPlanner.h"
#include "PreparedQueuedProfile.h"
#include "FastRoot98.h"
struct InterruptProtectedBlock { InterruptProtectedBlock() { } };
#include "DigitCompensation.h"

constexpr int cpu=16000000;
constexpr float xy=XYAXIS_STEPS_PER_MM;
static_assert(xy==152.38f && LOW_TICKS_PER_MOVE==250000 && MOVE_CACHE_LOW==10, "X44");
static_assert(EXTRUDE_MAXLENGTH==100.f, "length policy");

int main() {
    // All clamped settings, including the neutral and saturated factors.
    for (int a=30;a<=100;++a) for (int s=5;s<=100;++s) {
        DigitCompensation dc(1000,2000);
        dc.setFlowProfile({1000,2000,int8_t(a-100),int8_t(s-100)});
        const volatile char bed=1;
        assert(dc.extrusionFactor()==1);
        for (int k=0;k<110;++k) dc.observe(2500,bed,[]{return true;});
        assert(dc.extrusionFactor()==a/100.f);
        assert(dc.intervalScale()==0 || (dc.intervalScale()>=1024 && dc.intervalScale()<=20480));
    }

    // Check extremal Q10 values, the two join cases and both sides of
    // the reduced-energy clipping comparison with the production kernel.
    using namespace PreparedQueuedProfile;
    for (uint16_t limit : {3733,7469,14939,31250}) {
        const uint32_t high=uint32_t(limit)*limit;
        assert(targetEnergy(limit,0)==high);
        for (uint16_t scale=1024;scale<=20480;++scale)
            assert(targetEnergy(limit,scale)<=high);
        for (uint32_t v=0;v<=31250;++v) {
            assert(continuationRate(limit,limit,v)<=limit);
            assert(continuationRate(limit,v,limit)<=limit);
        }
        for (uint32_t before : {0u,1u,high-1,high})
            for (uint32_t goal : {0u,1u,high-1,high})
                for (uint32_t drop : {2u,high-1,high,high+1,2047999998u})
                    for (uint32_t cap : {0u,1u,high-1,high,UINT32_MAX}) {
                        const auto after=boundedReducedEnergy(before,drop,cap,goal);
                        assert(after==invalidEnergy || (after<=cap && after<=std::max(before,goal)));
                    }
    }
    int count=0;
    float start;
    while (std::scanf("%d%f",&count,&start)==2) {
        float xs[256],es[256];
        assert(count>=1 && count<=256);
        for (int i=0;i<count;++i) assert(std::scanf("%f%f",&xs[i],&es[i])==2);
        int vmax[501]={};
        for (int m=33;m<=300;++m) {
            ExtrusionPlanner planner;
            float prior=start;
            for (int i=0;i<count;++i) {
                const int n=std::abs(int(std::lround(xs[i]*xy)-std::lround(prior*xy)));
                const float raw=std::fabs(xs[i]-prior)*xy;
                prior=xs[i];
                const float factor=m/100.f;
                const float de=es[i]-(i?es[i-1]:0.f);
                assert(de>0 && de*factor<=EXTRUDE_MAXLENGTH);
                ExtrusionPlanner::Prepared p;
                assert(planner.prepareSteps({es[i],0},factor,280.f,p));
                planner.commitPrepared(p);
                const float w=p.requestedSteps;
                const int bound=int(std::ceil(w));
                for (float carry : {-.5f, std::nextafter(.5f,0.f)}) {
                    ExtrusionPlanner edge;
                    edge.setLogicalPosition({i?es[i-1]:0.f,0});
                    edge.restoreStepRemainder(carry);
                    ExtrusionPlanner::Prepared checked;
                    assert(edge.prepareSteps({es[i],0},factor,280.f,checked));
                    assert(checked.steps>=0 && checked.steps<=bound);
                }
                assert(0<=p.steps && p.steps<=bound && bound<n);
                const float distance=n*(1.f/xy), square=distance*distance;
                const float exact=std::sqrt(square), upper=fastGeometryUpperRoot(square);
                assert(upper>=exact && bound*(1.f/280.f)<exact);
                // The raw-X branch uses a different divisor only up to
                // one requested step. Include the maximum on both pieces.
                const float diff=std::fabs(raw-n);
                const bool adjust=raw>=1 && diff<1 && diff<=.125f*raw && diff>.01f*raw;
                const float scale=20.f*65.536f;
                const int gain=int((w/(adjust && w<=1?raw:float(n)))*scale);
                const int g=adjust && w>1 ? std::max(gain,int((1.f/raw)*scale)) : gain;
                std::printf("%d %d %d %d %d %d\n",n,bound,int(p.steps),gain,g,i+15);
                if (m!=33) continue;
                // Pace may be nonmonotone at low depth. Evaluate every
                // depth separately, ignoring only limits that tighten it.
                for (int speed=25;speed<=500;++speed) {
                    float f;
                    assert(MotionNumericDomain::scaleFeedrate(5880.f,speed,1.f,f));
                    for (int q=0;q<=MOVE_CACHE_LOW;++q) {
                        const float metric=q<MOVE_CACHE_LOW ? exact:upper;
                        const float request=cpu*metric/f;
                        const float paced=paceShortMove(request,q);
                        int32_t ticks;
                        assert(f>metric/n && paced>=request);
                        assert(MotionNumericDomain::timerTicks(paced/n,ticks));
                        vmax[speed]=std::max(vmax[speed],int(cpu/std::max<int32_t>(512,ticks)));
                    }
                }
            }
        }
        for (int speed=25;speed<=500;++speed) std::printf("%d\n",vmax[speed]);
    }
}
