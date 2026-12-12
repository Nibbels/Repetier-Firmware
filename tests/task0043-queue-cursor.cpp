// Task0043 private arithmetic experiment: use the existing queued E cursor.
// Segment retirement, context continuity, coherent snapshots and the ratio
// envelope are supplied here; no production accessor or ISR hook selected.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <algorithm>
#include <initializer_list>
#include "ExtrusionCompensation.h"
#include "PrintLayers.h"
#include "BedCompensation.h"
constexpr unsigned E_AXIS=3;
#include "step-errors.inc"

static bool prefix(uint32_t primary,uint32_t e,uint32_t remaining,uint32_t& result) {
    if(!primary||primary>INT32_MAX||e>primary||remaining>primary)return false;
    // E starts at error zero. At each completed slot subtract e, then
    // if negative add primary. ceil(k*e/primary) counts its crossings.
    result=uint32_t((uint64_t(primary-remaining)*e+primary-1)/primary);
    return true;
}
struct Interval {int32_t low,high;};
static bool demand(uint32_t n,int32_t minR,int32_t maxR,int32_t rem0,int32_t rem1,
                   int16_t p0,int16_t l0,int16_t p1,int16_t l1,bool continuous,Interval& out) {
    constexpr int64_t U=ExtrusionCompensation::unitsPerStep;
    if(!continuous||n>16384||minR<0||maxR<minR||maxR>U||rem0<0||rem0>=U||rem1<0||rem1>=U
       ||l0<0||l0>16383||l1<0||l1>16383)return false;
    const int32_t q0=int32_t(p0)-l0,q1=int32_t(p1)-l1;
    if(q0< -32767||q0>16384||q1< -32767||q1>16384)return false;
    // Actual extra E = (sum of ratios + rem0 - rem1)/U. Bounds on
    // every publication, not just endpoint ratios, enclose that sum.
    const int64_t lo=int64_t(n)*minR+rem0-rem1,hi=int64_t(n)*maxR+rem0-rem1;
    if(hi<0)return false;
    const int64_t extraLo=lo<=0?0:(lo+U-1)/U;
    const int64_t extraHi=std::min<int64_t>(n,hi/U);
    if(extraLo>extraHi)return false;
    out={int32_t(n+extraLo)-(q1-q0),int32_t(n+extraHi)-(q1-q0)};
    return true;
}
static uint64_t prefixes(){
    uint64_t cases=0;
    for(int32_t p=1;p<=128;++p)for(int32_t e=0;e<=p;++e){
        StepErrors actual;actual.start(p);uint32_t count=0;
        for(int32_t k=0;k<=p;++k){
            uint32_t got=UINT32_MAX;assert(prefix(p,e,p-k,got)&&got==count);
            ++cases;
            if(k!=p)count+=actual.advanceQueued(E_AXIS,e,p);
        }
        assert(count==uint32_t(e)&&actual.value[E_AXIS]==0);
    }
    for(uint32_t p:{1U,32767U,65535U,uint32_t(INT32_MAX)})
    for(uint32_t e:{0U,1U,p/2,p-1,p}){
        uint32_t a=0,b=0,c=0;
        assert(prefix(p,e,p,a)&&a==0&&prefix(p,e,0,b)&&b==e);
        assert(prefix(p,e,p-1,c)&&c==unsigned(e!=0));
        cases+=3;
    }
    uint32_t out=17;assert(!prefix(0,0,0,out)&&!prefix(1,2,0,out)&&!prefix(1,1,2,out)&&!prefix(UINT32_MAX,1,0,out)&&out==17);
    return cases;
}
static unsigned retirements(){
    // Directed partial prefixes across repeated 24- and 40-slot ring reuse and
    // uint32 wrap. A full normal retirement alone contributes total E.
    uint32_t retired=UINT32_MAX-19,origin=retired,expected=0;unsigned cases=0;
    for(unsigned segment=0;segment<120;++segment){
        const int32_t p=17+segment%11,e=1+segment%7;
        StepErrors actual;actual.start(p);const uint32_t prior=expected;
        for(int32_t k=0;k<=p;++k){
            uint32_t n=0;assert(prefix(p,e,p-k,n));
            assert(uint32_t(retired+n-origin)==expected);
            if(k!=p)expected+=actual.advanceQueued(E_AXIS,e,p);
            ++cases;
        }
        assert(expected-prior==uint32_t(e));retired+=e;
    }
    // A ring index by itself aliases after a full revolution; an independent
    // continuity/count bound cannot be replaced by the modulo arithmetic.
    assert(retired<origin&&120%24==0&&120%40==0&&expected>0);
    return cases;
}
static unsigned envelopes(){
    constexpr int32_t U=ExtrusionCompensation::unitsPerStep;
    const int32_t ratios[]={0,1,U/20,U/4,U/2,U-1,U};
    unsigned cases=0,exact=0;int32_t widest=0;
    for(int32_t rem0:{0,1,U/2,U-1})for(int32_t a:ratios)for(int32_t b:ratios)for(int32_t c:ratios)
    for(unsigned count=0;count<=12;++count)for(unsigned schedule=0;schedule<3;++schedule){
        ExtrusionCompensation actual;actual.restoreRemainderUnits(rem0);
        int32_t pending=3,lead=2,physical=0,extras=0;
        int32_t low=std::min(a,std::min(b,c)),high=std::max(a,std::max(b,c));
        for(unsigned j=0;j<count;++j){
            const int32_t r=j%3==0?a:j%3==1?b:c;
            actual.publishRatio(r);++pending;
            if(actual.addBaseStep(true)){actual.consumeExtraStep(true);++extras;++pending;}
            // Abstract signed E delivery and lead changes, not physical timing.
            const int32_t nextLead=(j+schedule)%5;
            pending+=nextLead-lead;lead=nextLead;
            for(unsigned k=0;k<schedule;++k)if(pending){const int dir=pending>0?1:-1;pending-=dir;physical+=dir;}
        }
        Interval got{};assert(demand(count,low,high,rem0,actual.remainderUnits(),3,2,pending,lead,true,got));
        assert(got.low<=physical&&physical<=got.high);
        assert(physical==int32_t(count)+extras-(pending-lead-1));
        if(low==high){assert(got.low==physical&&got.high==physical);++exact;}
        widest=std::max(widest,got.high-got.low);++cases;
    }
    std::printf("Task0043 cursor ECMP envelopes: %u cases constant-exact=%u widest=%ld PASS\n",cases,exact,long(widest));
    return cases;
}
// Source-backed prime premise: layer tracking is reset at entry, ordinary
// prime enqueue does not record model layers. Here the nominal Z/mesh
// inputs and actual recalculation event are supplied; no scheduling claim.
static unsigned primeZero(){
    unsigned cases=0;
    for(int32_t calibration:{400,800,1280,2560}){
        PrintLayers layers{float(calibration)};
        layers.recordPlannedMove({calibration/5,true,true,true},float(calibration));
        assert(layers.fadeStartSteps()==calibration/5);
        layers.resetTracking(calibration);
        assert(layers.fadeStartSteps()==calibration&&!layers.currentLayerSteps()&&!layers.previousLayerSteps());
        for(int16_t relief:{0,1,100,1000,32767})for(int32_t z:{-1,0,calibration*35/100,calibration-1,calibration})
        for(int32_t depth:{-int32_t(relief),-int32_t(relief)/2,0}){
            ExtrusionCompensation actual;
            actual.publishRatio(ExtrusionCompensation::unitsPerStep/20); // old ratio not reset by layer reset
            const BedCompensation::Geometry geometry{z,layers.fadeStartSteps(),layers.fadeEndSteps(0,-relief),
                layers.previousLayerSteps(),layers.currentLayerSteps(),0};
            const auto result=BedCompensation::calculate(geometry,[=]{return depth;});
            assert(result.extraExtrusionPerStep==0.0f&&actual.ratio()>0);
            actual.publishRatio(ExtrusionCompensation::prepareRatio(result.extraExtrusionPerStep));
            assert(!actual.ratio()&&!actual.addBaseStep(true));
            ++cases;
        }
    }
    return cases;
}
static void negatives(){
    constexpr int32_t U=ExtrusionCompensation::unitsPerStep;
    ExtrusionCompensation actual;actual.publishRatio(U);
    assert(actual.addBaseStep(true));actual.consumeExtraStep(true);actual.publishRatio(0);
    // Ratio and remainder return to their old endpoints; endpoint-only
    // inference misses a real extra step. Here all two steps are delivered.
    assert(actual.ratio()==0&&actual.remainderUnits()==0);
    Interval bad{},bounded{};
    assert(demand(1,0,0,0,0,0,0,0,0,true,bad)&&bad.high==1);
    assert(demand(1,0,U,0,0,0,0,0,0,true,bounded)&&bounded.low==1&&bounded.high==2);
    // A completed nominal slot may be suppressed by an E inhibit/limit.
    // Cursor alone counts it anyway. Independent sticky context is required.
    StepErrors actualPhase;actualPhase.start(1);assert(actualPhase.advanceQueued(E_AXIS,1,1));
    uint32_t n=0;assert(prefix(1,1,0,n)&&n==1);
    assert(demand(n,0,0,0,0,0,0,0,0,true,bad)&&bad.low==1); // actual delivery zero
    Interval sentinel{17,23};assert(!demand(n,0,0,0,0,0,0,0,0,false,sentinel));
    assert(!demand(16385,0,U,0,0,0,0,0,0,true,sentinel));
    assert(!demand(1,0,0,0,1,0,0,0,0,true,sentinel));
    assert(sentinel.low==17&&sentinel.high==23);
}
int main(){const auto p=prefixes();const auto r=retirements();const auto e=envelopes();const auto z=primeZero();negatives();
    std::printf("Task0043 cursor: %llu prefixes, %u retirement snapshots, %u ECMP envelopes, %u prime zero-ratio geometry cases; ratio ABA/suppression controls PASS\n",static_cast<unsigned long long>(p),r,e,z);
}
