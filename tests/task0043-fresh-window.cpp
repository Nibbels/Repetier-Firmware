// Task0043 diagnostic: retained gain under supplied cached/fresh delivery
// versus a synthetic fresh block. Cached scheduling is a historical input
// counterexample, not a second production controller or acquisition path.
// This does not execute PressureFeatures, a gauge, motion or a material plant.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <algorithm>
#include <cmath>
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
enum class Persistence { None, Two, Majority };
struct FreshBlock {
    uint32_t lastRead=0, weight=0, aboveWeight=0;
    unsigned aboveCount=0;
    int64_t force=0,ref=0;
    uint16_t lastSeq=0;
    bool seen=false, supported=true;
    unsigned decisions=0,fallback=0;
    void reset() { weight=aboveWeight=0;aboveCount=0;force=ref=0;supported=true; }
    void revoke() { reset();seen=false; }
    int visit(const Sample& s,bool adaptive,Persistence persistence=Persistence::None) {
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
        // Only extra reference-conditioned requests need persistence.
        // Never delay an absolute-mean request, even with no reference.
        if(s.supported && int32_t(s.force)>int32_t(s.ref)+allowance) {
            aboveWeight+=dt;++aboveCount;
        }
        if(weight<500)return 0;
        assert(weight<700);
        ++decisions;
        // Compare scaled sums to avoid rounding the reference twice.
        int64_t threshold=int64_t(P)*weight;
        if(adaptive && supported)threshold=std::min(threshold,ref+int64_t(allowance)*weight);
        if(adaptive && !supported)++fallback;
        const bool sustained=persistence==Persistence::None ||
            (persistence==Persistence::Two?aboveCount>=2:aboveWeight>weight/2);
        const bool absolute=force>int64_t(P)*weight;
        const int request=absolute || (force>threshold && sustained)?4:0;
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
// All policies see the same synthetic force history and actual observe gain.
// The explicitly supplied 51ms cached schedule reproduces the former >50ms
// visits (79e4a98a); the shipping driver now supplies unique conversions.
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
                apply(results[1],fresh.observe(latest.force,results[1].lift,limits).increment,ms);
                apply(results[2],absolute.visit(latest,false),ms);
                apply(results[3],additive.visit(latest,true),ms);
            }
        }
        // Model the old service as otherwise admissible first-layer state;
        // travel/retract are not separate legacy eligibility predicates.
        if(ms&&ms%51==0&&available){
            ++polls;apply(results[0],cached.observe(latest.force,results[0].lift,limits).increment,ms);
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

// Independent exact four-sample oracle, including deliberately unequal
// aperture weights and per-sample support loss. Each block closes only
// after its fourth sample. Existing 875 comparisons are unchanged.
void persistenceDomain() {
    const int16_t levels[]={1000,1100,1101,1400,1500,3000};
    const int16_t refs[]={600,900,1400};
    const uint16_t times[][4]={{125,125,125,125},{100,150,100,150},
                              {200,100,100,100},{150,150,150,150}};
    unsigned long cases=0,absolute=0,adaptive=0,two=0,majority=0,different=0;
    unsigned long onePeakBlocked=0;
    for(const auto& dt:times)for(unsigned code=0;code<18U*18*18*18;++code)
        for(unsigned missing=0;missing<5;++missing) {
            Sample samples[4]{};unsigned c=code;uint32_t t=UINT32_MAX-249;
            int64_t f=0,r=0;unsigned time=0,count=0,above=0;
            for(unsigned i=0;i<4;++i) {
                const int16_t value=levels[c%6];c/=6;
                const int16_t reference=refs[c%3];c/=3;
                const bool valid=missing!=i+1;
                samples[i]={uint16_t(65534U+i),t,t+dt[i],value,reference,true,valid};t+=dt[i];
                f+=int64_t(value)*dt[i];r+=int64_t(reference)*dt[i];time+=dt[i];
                if(value>reference+500){++count;above+=dt[i];}
            }
            const bool abs=f>int64_t(P)*time;
            const bool add=!missing && f-r>int64_t(allowance)*time;
            const bool expected[]={abs,abs||add,abs||(add&&count>=2),abs||(add&&2*above>time)};
            FreshBlock a,b,c1,d;int actual[4]{};
            for(unsigned i=0;i<4;++i) {
                actual[0]=a.visit(samples[i],false);
                actual[1]=b.visit(samples[i],true);
                actual[2]=c1.visit(samples[i],true,Persistence::Two);
                actual[3]=d.visit(samples[i],true,Persistence::Majority);
                if(i!=3)for(int n:actual)assert(!n);
                // A cached duplicate cannot manufacture a second high aperture.
                assert(!c1.visit(samples[i],true,Persistence::Two));
                assert(!d.visit(samples[i],true,Persistence::Majority));
            }
            for(unsigned i=0;i<4;++i)assert(actual[i]==(expected[i]?4:0));
            assert(a.decisions==1&&b.decisions==1&&c1.decisions==1&&d.decisions==1);
            assert(b.fallback==unsigned(missing!=0)&&c1.fallback==b.fallback&&d.fallback==b.fallback);
            assert(!actual[0]||(actual[1]&&actual[2]&&actual[3]));
            assert(!actual[3]||actual[2]); // <=200ms per sample in >=500ms block
            if(!abs&&add&&count==1) {
                assert(!actual[2]&&!actual[3]);++onePeakBlocked;
            }
            ++cases;absolute+=expected[0];adaptive+=expected[1];two+=expected[2];majority+=expected[3];
            different+=expected[2]!=expected[3];
        }
    assert(onePeakBlocked&&different);
    std::printf("persistence domain: cases=%lu absolute=%lu additive=%lu two=%lu majority=%lu differing=%lu singlePeakBlocked=%lu PASS\n",
                cases,absolute,adaptive,two,majority,different,onePeakBlocked);
}

// Pulse length relative to nonoverlapping blocks matters. Sweep start
// phase at 1ms resolution through a 500ms block, with actual 125ms
// boxcar samples; preserve the absolute-only branch in every comparison.
void persistencePhase() {
    const unsigned durations[]={125,250,375,500,750,1000,2000};
    for(unsigned duration:durations) {
        unsigned accepted[4]{},maxFirst[4]{};
        for(unsigned phase=0;phase<500;++phase) {
            FreshBlock blocks[4];Result out[4]{};
            // Baseline 1000; high 1400 exceeds adaptive1100, not absolute1500.
            // Integral over each aperture is an exact piecewise constant mean.
            for(unsigned i=0;i<24;++i) {
                const uint32_t start=125*i,end=start+125;
                const unsigned hi=std::min(end,phase+500+duration),lo=std::max(start,phase+500);
                const unsigned high=hi>lo?hi-lo:0;
                const int16_t value=1000+int16_t(400*high/125);
                const Sample s{uint16_t(i),start,end,value,600,true,true};
                apply(out[0],blocks[0].visit(s,false),end);
                apply(out[1],blocks[1].visit(s,true),end);
                apply(out[2],blocks[2].visit(s,true,Persistence::Two),end);
                apply(out[3],blocks[3].visit(s,true,Persistence::Majority),end);
            }
            assert(!out[0].requests);
            assert(!out[3].requests||out[2].requests);
            assert(!out[2].requests||out[1].requests);
            if(duration>=1000)assert(out[1].requests&&out[2].requests&&out[3].requests);
            for(unsigned i=0;i<4;++i)if(out[i].requests){
                ++accepted[i];assert(out[i].first>=phase+500);
                maxFirst[i]=std::max(maxFirst[i],out[i].first-(phase+500));
            }
        }
        std::printf("persistence pulse: highMs=%u phases=500 hits=%u/%u/%u/%u maxDelayMs=%u/%u/%u/%u PASS\n",
                    duration,accepted[0],accepted[1],accepted[2],accepted[3],maxFirst[0],maxFirst[1],maxFirst[2],maxFirst[3]);
    }
}

// The gate alone cannot distinguish a real gap restriction from a delayed
// melt response. Identical constant extra force and a falling reference
// can produce apparent persistent residual without any gap change.
void persistenceLag() {
    for(unsigned tau:{200U,800U}) {
        unsigned counts[2][4]{};
        for(unsigned phase=0;phase<500;++phase) {
            // First-order force response to 1000->600 reference step;
            // constant extra load 300, below allowance500. Actual force
            // remains below P, so only adaptive increments can result.
            double observedRef=1000.0;double sum=0,matched=0,raw=0;
            FreshBlock blocks[2][4];Result out[2][4]{};
            const unsigned change=500+phase;
            const double alpha=1-std::exp(-1.0/tau);
            for(unsigned t=0;t<3000;++t){
                const int instantaneous=t<change?1000:600;
                observedRef+=(instantaneous-observedRef)*alpha;
                sum+=observedRef+300;matched+=observedRef;raw+=instantaneous;
                if((t+1)%125)continue;
                const unsigned end=t+1;
                for(unsigned j=0;j<2;++j){
                    const Sample s{uint16_t(end/125),end-125,end,int16_t(std::lround(sum/125)),
                        int16_t(std::lround((j?matched:raw)/125)),true,true};
                    apply(out[j][0],blocks[j][0].visit(s,false),end);
                    apply(out[j][1],blocks[j][1].visit(s,true),end);
                    apply(out[j][2],blocks[j][2].visit(s,true,Persistence::Two),end);
                    apply(out[j][3],blocks[j][3].visit(s,true,Persistence::Majority),end);
                }
                sum=matched=raw=0;
            }
            for(unsigned j=0;j<2;++j)for(unsigned i=0;i<4;++i){
                counts[j][i]+=bool(out[j][i].requests);
                if(j||i==0)assert(!out[j][i].requests);
            }
        }
        std::printf("persistence lag: tauMs=%u phases=500 raw=%u/%u/%u/%u exactMatched=%u/%u/%u/%u PASS\n",
                    tau,counts[0][0],counts[0][1],counts[0][2],counts[0][3],
                    counts[1][0],counts[1][1],counts[1][2],counts[1][3]);
    }
}
} // namespace
int main(){controls();for(unsigned c=0;c<7;++c)for(unsigned phase=0;phase<125;++phase)compare(c,phase);persistenceDomain();persistencePhase();persistenceLag();}

