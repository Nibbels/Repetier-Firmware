// Task0043 diagnostic: actual legacy arithmetic vs a synthetic fresh block.
// This does not execute PressureFeatures, a gauge, motion or a material plant.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <algorithm>
struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#include "SenseOffsetControl.h"

namespace {
constexpr int cap=30, P=1500, allowance=500;
struct Sample {
    uint16_t seq;
    uint32_t start,read;
    int16_t force,ref;
    bool eligible,supported;
};
// Test-only minimal block. Caller witnesses full aperture and context.
// Nonoverlapping equal/unequal contiguous apertures; no lag correction.
struct FreshBlock {
    uint32_t lastRead=0, weight=0;
    int64_t force=0,ref=0;
    uint16_t lastSeq=0;
    bool seen=false, supported=true;
    unsigned decisions=0,fallback=0;
    void reset() { weight=0;force=ref=0;supported=true; }
    void revoke() { reset();seen=false; }
    int visit(const Sample& s,bool adaptive) {
        if(seen && s.seq==lastSeq) {
            // Identical cached publication must never add evidence. This
            // fixture supplies immutable publications; conflicting same seq
            // belongs to the existing independently tested FreshCursor.
            assert(s.read==lastRead);return 0;
        }
        if(seen && (uint16_t(s.seq-lastSeq)!=1 || s.start!=lastRead))reset();
        seen=true;lastSeq=s.seq;lastRead=s.read;
        const uint32_t dt=s.read-s.start;
        if(!s.eligible || !dt || dt>200){reset();return 0;}
        weight+=dt;force+=int64_t(s.force)*dt;
        ref+=int64_t(s.ref)*dt;supported=supported&&s.supported;
        if(weight<500)return 0;
        assert(weight<700);
        ++decisions;
        // Compare scaled sums to avoid rounding the reference twice.
        int64_t threshold=int64_t(P)*weight;
        if(adaptive && supported)threshold=std::min(threshold,ref+int64_t(allowance)*weight);
        if(adaptive && !supported)++fallback;
        const int request=force>threshold?4:0;
        reset();return request;
    }
};
void controls() {
    FreshBlock a,b;
    const uint32_t origin=UINT32_MAX-249;
    for(unsigned i=0;i<4;++i){
        const Sample s{uint16_t(65534U+i),origin+i*125,origin+(i+1)*125,1400,600,true,true};
        const int x=a.visit(s,true),y=b.visit(s,true);
        assert(x==y && x==(i==3?4:0));
        for(unsigned j=0;j<20;++j)assert(!b.visit(s,true));
    }
    assert(a.decisions==1&&b.decisions==1);
    // Unsupported individual rate cannot be hidden by averaging.
    a.revoke();
    for(unsigned i=0;i<4;++i){const Sample s{uint16_t(i),125*i,125*(i+1),1400,600,true,i!=1};assert(!a.visit(s,true));}
    assert(a.fallback==1);
    a.revoke();
    for(unsigned i=0;i<2;++i)assert(!a.visit({uint16_t(i),125*i,125*(i+1),2500,600,true,true},true));
    assert(!a.visit({3,375,500,2500,600,true,true},true)); // missing seq
    assert(!a.visit({4,500,625,2500,600,false,true},true)); // interrupted
    a.revoke();assert(!a.visit({5,625,750,2500,600,true,true},true));
    assert(a.weight==125);
    // Independent weighted oracle: 100ms at 2000, 100 at 1000,
    // 150 at 2000, 150 at 1000 -> 1500 exactly, no request.
    a.revoke();uint32_t t=0;for(unsigned i=0;i<4;++i){const uint32_t dt=i<2?100:150;
        assert(!a.visit({uint16_t(i),t,t+dt,int16_t(i%2?1000:2000),600,true,true},false));t+=dt;}
    assert(a.weight==0);
    std::puts("fresh controls: duplicate/sequence+clock wrap/gap/interruption/revoke/unsupported/weighted equality PASS");
}
struct Result {unsigned requests=0,first=0;int lift=0;};
void apply(Result& r,int request,unsigned ms) {
    if(!request)return;
    if(!r.requests)r.first=ms;
    ++r.requests;r.lift=std::min(cap,r.lift+request);
}
// All policies see the same synthetic force history. Legacy uses actual
// takeSampleSlot()/observe(); only the external application is a cap stub.
void compare(unsigned scenario,unsigned phase) {
    SenseOffsetControl cached(cap),fresh(cap);
    cached.setThresholdDigits(P);fresh.setThresholdDigits(P);
    const auto limits=cached.limits();
    FreshBlock absolute,additive;
    Result results[4]{};Sample latest{};bool available=false;
    unsigned publications=0,polls=0;
    for(unsigned ms=0;ms<=3000;++ms){
        const bool due=ms>=phase+125 && (ms-phase)%125==0;
        if(due){
            ++publications;
            const bool deposition=scenario!=3 && !(scenario==4&&ms>=1250&&ms<=1750);
            const bool dropped=scenario==5&&publications==8;
            if(!dropped){
                const int16_t pressure=scenario==0?2000:scenario==1?1400:scenario==2?(publications==8?3000:1000):2000;
                latest={uint16_t(publications),ms-125,ms,pressure,600,deposition,!(scenario==6&&publications%4==2)};
                available=true;
                apply(results[1],fresh.observe(latest.force,results[1].lift,limits),ms);
                apply(results[2],absolute.visit(latest,false),ms);
                apply(results[3],additive.visit(latest,true),ms);
            }
        }
        // Model the old service as otherwise admissible first-layer state;
        // travel/retract are not separate legacy eligibility predicates.
        if(cached.takeSampleSlot(ms)&&available){
            ++polls;apply(results[0],cached.observe(latest.force,results[0].lift,limits),ms);
        }
    }
    if(scenario==0)assert(results[0].requests&&results[1].requests&&results[2].first==phase+500&&results[3].first==phase+500);
    if(scenario==1)assert(!results[0].requests&&!results[1].requests&&!results[2].requests&&results[3].first==phase+500);
    if(scenario==3)assert(results[0].requests&&!results[2].requests&&!results[3].requests);
    if(scenario==6)assert(additive.fallback==absolute.decisions&&results[2].requests==results[3].requests&&results[2].lift==results[3].lift);
    for(auto& r:results)assert(r.lift>=0&&r.lift<=cap);
    std::printf("case=%u phase=%u publications=%u cachedPolls=%u",scenario,phase,publications,polls);
    for(auto& r:results)std::printf(" requests/firstMs/lift=%u/%u/%d",r.requests,r.first,r.lift);
    std::printf(" fallback=%u PASS\n",additive.fallback);
}
} // namespace
int main(){controls();for(unsigned c=0;c<7;++c)for(unsigned phase=0;phase<125;++phase)compare(c,phase);}
