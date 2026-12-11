// Task0043: preserve the qualified arithmetic and move its cold decode
// outside the coherent observation transaction. Abstract host proof only.
#include "DemandObservation.h"
#include <cassert>
#include <cstdio>
#include <cstdint>
#include <initializer_list>
using namespace SenseOffsetResearch;

// Snapshot the existing research observer, not a second accounting path.
// A real caller must hold the same lock as the pending/lead owner and
// capture the actual context witness there. No IRQ operations modeled.
struct Closed {
    DemandObservation evidence;
    int16_t pending, lead;
    bool continuous;
};
static Closed close(DemandObservation& live,int16_t pending,int16_t lead,bool continuous) {
    const Closed old{live,pending,lead,continuous};
    live.invalidate();
    return old;
}
static bool decode(Closed& old,uint16_t bound,DemandInterval& result) {
    return old.evidence.finish(old.pending,old.lead,bound,old.continuous,result);
}
struct Fixture {
    DemandObservation live;
    int16_t pending=0,lead=0;
    int32_t base=0,pulses=0;
    void begin() { assert(live.begin(pending,lead));base=pulses=0; }
    void add() { ++pending;++base;live.noteAddition(1,pending,lead); }
    void setLead(int16_t l) {
        const int16_t d=l-lead;pending+=d;lead=l;
        if(d)live.noteAddition(d,pending,lead);
    }
    void pulse() { if(pending){const int16_t d=pending>0?1:-1;pending-=d;pulses+=d;} }
};
static void mutate(Fixture& f,unsigned n) {
    switch(n%6) {
    case 0:f.add();break;
    case 1:f.pulse();break;
    case 2:f.setLead(0);break;
    case 3:f.setLead(3);break;
    case 4:f.setLead(9);break;
    case 5:f.live.invalidate();break;
    }
}
static bool equal(const DemandInterval& a,const DemandInterval& b) {
    return a.baseSteps==b.baseSteps&&a.signedPulses==b.signedPulses&&a.minimumQ==b.minimumQ&&a.maximumQ==b.maximumQ;
}
int main() {
    uint32_t cases=0,qualified=0,rejected=0;
    for(int16_t p=-4;p<=4;++p)for(int16_t l=0;l<=9;++l) {
        for(unsigned seq=0;seq<216;++seq)for(bool context:{false,true}) {
            Fixture f;f.pending=p;f.lead=l;f.begin();
            unsigned v=seq;
            for(unsigned i=0;i<3;++i){mutate(f,v);v/=6;}
            // The old immediate API is the comparator, not a replacement
            // formula. Existing tests independently compare it to pins.
            auto reference=f.live;
            DemandInterval expected{11,-99,-7,8},actual=expected;
            const bool want=reference.finish(f.pending,f.lead,3,context,expected);
            auto saved=close(f.live,f.pending,f.lead,context);
            // Combined publish/start: begin new aperture at same snapshot.
            f.begin();mutate(f,seq+1);mutate(f,seq+3);
            const bool got=decode(saved,3,actual);
            assert(got==want&&equal(actual,expected));
            assert(!decode(saved,3,actual)&&equal(actual,expected));
            // Old decode must not consume or modify the new observation.
            auto next=f.live;DemandInterval x{},y{};
            const bool nextWant=next.finish(f.pending,f.lead,2,true,x);
            auto later=close(f.live,f.pending,f.lead,true);
            assert(decode(later,2,y)==nextWant&&equal(x,y));
            if(nextWant)assert(y.baseSteps==f.base&&y.signedPulses==f.pulses);
            ++cases;qualified+=got;rejected+=!got;
        }
    }
    assert(cases==38880&&qualified&&rejected);
    std::printf("Task0043 deferred snapshot: %lu cases, %lu accepted, %lu rejected; combined close/open, owner changes, duplicate decode PASS; state bytes(host)=%zu captured bytes(host)=%zu\n",(unsigned long)cases,(unsigned long)qualified,(unsigned long)rejected,sizeof(DemandObservation),sizeof(Closed));
}
