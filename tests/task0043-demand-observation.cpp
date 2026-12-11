// Task0043 finite counterexamples for the conditional post-add observer.
// Independent abstract effect model, not an actual timer or motion planner.
#include "DemandObservation.h"
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <algorithm>
using namespace SenseOffsetResearch;

struct Model {
    int32_t pending, lead;
    int32_t base=0, physical=0;
    int32_t low, high;
    DemandObservation observer;
    Model(int16_t p,int16_t l):pending(p),lead(l),low(int32_t(p)-l),high(low) {
        assert(observer.begin(p,l));
    }
    void include() {
        const int32_t q=pending-lead;
        assert(q>=-32767&&q<=16384&&lead>=0&&lead<=16383);
        assert(pending>=-32768&&pending<=32767);
        low=std::min(low,q); high=std::max(high,q);
    }
    void addBase(int16_t n=1) {
        // Independent effect oracle: one admitted base step, positive
        // for the valid domain. Negative only in explicit counterexamples.
        pending+=n;base+=n;include();
        observer.noteAddition(n,int16_t(pending),int16_t(lead));
    }
    void newLead(int16_t n) {
        const int32_t d=int32_t(n)-lead;
        lead=n;pending+=d;include();
        if(d) observer.noteAddition(int16_t(d),int16_t(pending),n);
    }
    void pulse() {
        // Actual direction always follows current pending (or service
        // does nothing). Ignoring latency only enlarges the finite trace set.
        if(pending) {const int32_t dir=pending>0?1:-1;pending-=dir;physical+=dir;}
        include();
    }
    void validate(uint16_t bound=DemandObservation::maximumBaseSteps) const {
        auto o=observer;
        DemandInterval value{};
        assert(o.finish(int16_t(pending),int16_t(lead),bound,true,value));
        assert(value.baseSteps==base && value.signedPulses==physical);
        assert(value.maximumQ==high && value.minimumQ<=low && low-value.minimumQ<=1);
        // Destructive snapshot must not be used by a second reader.
        assert(!o.finish(int16_t(pending),int16_t(lead),bound,true,value));
    }
};

static uint64_t cases=0;
void explore(const Model& m,unsigned depth) {
    m.validate(8); ++cases;
    if(!depth)return;
    auto n=m;n.addBase();explore(n,depth-1);
    n=m;n.pulse();explore(n,depth-1);
    for(int16_t l:{0,1,3,7}) {n=m;n.newLead(l);explore(n,depth-1);}
}

static void extremes() {
    // Exact positive signed-modulo limit A=32767, not a physical rate.
    Model hi(0,0);
    hi.newLead(16383);
    for(unsigned i=0;i<16384;++i)hi.addBase();
    hi.validate();
    assert(hi.pending==32767&&hi.low==0&&hi.high==16384);
    while(hi.pending)hi.pulse();
    hi.validate();
    assert(hi.physical==32767);
    // Exact negative lead limit, encoded as unsigned 49153.
    Model lo(0,16383);lo.newLead(0);while(lo.pending)lo.pulse();
    lo.validate(0);assert(lo.physical==-16383);
    // Lower q-domain edge remains representable after sampling allowance.
    Model lower(-32767,0);lower.addBase();lower.validate(1);
    // Boundary case q=16384 with maximum lead fits pending signed16.
    Model upper(32767,16383);upper.pulse();upper.addBase();upper.validate(1);
}

static void failureControls() {
    DemandObservation o;DemandInterval sentinel{7,-123,-4,9};
    const auto rejected=[&](int16_t p,int16_t l,uint16_t bound,bool continuous) {
        assert(!o.finish(p,l,bound,continuous,sentinel));
        assert(sentinel.baseSteps==7 && sentinel.signedPulses==-123 && sentinel.minimumQ==-4 && sentinel.maximumQ==9);
    };
    rejected(0,0,0,true); // no begin
    assert(!o.begin(-32768,0));rejected(0,0,1,true);
    assert(!o.begin(0,-1));rejected(0,0,1,true);
    assert(!o.begin(0,16384));rejected(0,0,1,true);
    assert(!o.begin(16385,0));rejected(0,0,1,true);
    assert(o.begin(0,0));o.noteAddition(1,16385,0);rejected(0,0,1,true);
    assert(o.begin(0,0));o.noteAddition(1,1,0);rejected(1,0,0,true);
    assert(o.begin(0,0));o.noteAddition(1,1,0);
    assert(!o.begin(1,0));rejected(1,0,1,true); // overlapping start
    assert(o.begin(0,0));rejected(0,0,16385,true);
    assert(o.begin(0,0));o.invalidate();o.noteAddition(1,1,0);rejected(0,0,1,true);
    assert(o.begin(0,0));o.noteAddition(1,1,0);rejected(0,0,1,false);
    assert(o.begin(0,0));o.noteAddition(-1,-1,0);rejected(0,0,1,true);
    assert(o.begin(0,0));rejected(-32768,0,1,true);
    // Same endpoints cannot detect a lost physical pulse. The scoped
    // valid-tool/no-discard condition must be independently witnessed.
    assert(o.begin(0,0));o.noteAddition(1,1,0);
    rejected(0,0,1,false);
    // Deliberate out-of-contract modulo alias: endpoints and arithmetic
    // alone cannot establish that the real base-count bound held.
    assert(o.begin(0,0));
    for(uint32_t i=0;i<65537UL;++i)o.noteAddition(1,1,0);
    DemandInterval alias{};
    assert(o.finish(0,0,1,true,alias)&&alias.baseSteps==1&&alias.signedPulses==1);
    assert(o.begin(0,0));
    for(uint32_t i=0;i<65537UL;++i)o.noteAddition(1,1,0);
    rejected(0,0,1,false);
    // Negative-base precondition matters even when the NET admitted base
    // is positive. A reverse pulse reaches q=-5, then a negative base
    // lowers it before the post-add sample. The true maximum is missed.
    Model mixed(-5,5);
    for(int i=0;i<5;++i)mixed.pulse();
    mixed.addBase(-1);mixed.newLead(10);
    while(mixed.pending)mixed.pulse();
    mixed.addBase();mixed.addBase();
    assert(mixed.base==1 && mixed.high==-5);
    auto dishonest=mixed.observer;DemandInterval unsafe{};
    assert(dishonest.finish(int16_t(mixed.pending),int16_t(mixed.lead),3,true,unsafe));
    assert(unsafe.baseSteps==1 && unsafe.signedPulses==mixed.physical && unsafe.maximumQ<mixed.high);
    assert(!mixed.observer.finish(int16_t(mixed.pending),int16_t(mixed.lead),3,false,unsafe));
}
int main() {
    for(int16_t l=0;l<=7;++l)for(int16_t p=-3;p<=3;++p) explore(Model(p,l),6);
    extremes();failureControls();
    std::printf("Task0043 finite post-add observations: %llu prefixes, signed16 extremes, rejected/alias controls PASS\n",static_cast<unsigned long long>(cases));
}
