#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <vector>
#include "strain-gauge-device.h"
#include "../research/task0043/PrimeReference.h"
#include "../research/task0043/PrimePreset.h"
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#include "SenseOffsetControl.h"
#include "task0043-staged-exit.h"

using namespace SenseOffsetResearch;
using State = PrimeReference::State;
namespace {
StrainGauge gauge;
uint32_t now = UINT32_MAX-900;
constexpr uint16_t context = 11;
constexpr PrimeReference::Settings settings{2500,350,250,3000,20000,30,40,1000};
void tick(int16_t value) {
    ++now;
    const auto triggers=adc.triggers.size();
    gauge.service(now);
    if(adc.triggers.size()!=triggers)adc.nextResult=value;
}
void stable(int16_t value) {
    for(unsigned i=0;i<500;++i)tick(value);
    StrainGauge::Sample s{};
    assert(gauge.latest(now,s)==StrainGauge::Availability::Ready && s.rawDigits==value);
}
void plateau(PrimeReference& ref,uint16_t rate,int16_t value,State target) {
    assert(ref.startPlateau(now,rate));
    for(unsigned i=0;i<3100 && ref.state()==State::Measuring;++i) {
        tick(value);ref.poll(gauge,now,context,true,true);
    }
    assert(ref.state()==target);
}
void numeric() {
    unsigned long cases=0,accepted=0,clipped=0;
    for(int32_t f=INT16_MIN;f<=INT16_MAX;++f)
    for(uint16_t cap:{uint16_t(0),uint16_t(1),uint16_t(1500),uint16_t(5000),uint16_t(10999),uint16_t(11000),uint16_t(32767),uint16_t(32768),uint16_t(65535)})
    for(uint16_t amount:{uint16_t(0),uint16_t(99),uint16_t(100),uint16_t(150),uint16_t(200),uint16_t(500),uint16_t(65535)})
    for(auto mode:{Allowance::AddDigits,Allowance::Percent}) {
        const int64_t mag=f<0?-int64_t(f):int64_t(f);
        const bool valid=mag>0 && mag<cap && cap<=INT16_MAX && (mode==Allowance::AddDigits || amount>=100);
        const int64_t raw=mode==Allowance::AddDigits?mag+amount:(mag*amount)/100;
        PresetProposal p{-17,true};
        assert(proposePreset(int16_t(f),mode,amount,cap,p)==valid);
        if(valid){assert(p.digits==(raw>cap?cap:raw) && p.clipped==(raw>cap));++accepted;clipped+=p.clipped;}
        else assert(p.digits==-17 && p.clipped);
        ++cases;
    }
    PresetProposal p{-17,true};
    assert(!proposePreset(1000,static_cast<Allowance>(255),500,10999,p) && p.digits==-17 && p.clipped);
    std::printf("Task0043 scalar preset domain: %lu cases, %lu accepted, %lu clipped PASS\n",cases,accepted,clipped);
}
// Independent directed exit-mask oracle; use the actual sealed collector
// and actual controller, not a readiness stub. The capture chronology is
// supplied here; the staged motion replay supplies actual exit records.
void exitControls(const PrimeReference& ref) {
    PrimeTraceExit good{};
    good.captured=good.settled=good.printing=good.homed=good.compensating=true;
    good.owner=31;good.published=803;good.ticks=160000;
    const uint32_t origin=now-10;
    assert(traceExitFresh(gauge,good,0,good.ticks,origin,350,2500));
    const auto attempt=[&](const PrimeTraceExit& e,bool fresh,bool enabled,uint16_t rate,
                           uint16_t cap,bool expected) {
        SenseOffsetControl target{180};target.publishStoredLimits(1000,180);
        target.setThresholdDigits(1200);target.setMaxMicrometers(90);
        PresetProposal proposal{-17,true};
        const bool admitted=proposeTracePreset(ref,e,803,31,fresh,enabled,rate,cap,proposal);
        assert(admitted==expected);
        // Keep the independent scalar and captured-exit oracle. The staged
        // motion replay separately exercises the session-owned writer fence.
        assert(target.limits().thresholdDigits==1200);
        if(admitted) {
            assert(proposal.digits==1500&&!proposal.clipped);
            target.setThresholdDigits(proposal.digits);
        } else assert(proposal.digits==-17&&proposal.clipped);
        const auto active=target.limits(),saved=target.storedLimits();
        assert(active.thresholdDigits==(expected?1500:1200)&&active.maxMicrometers==90);
        assert(saved.thresholdDigits==1000&&saved.maxMicrometers==180);
    };
    unsigned cases=0;
    for(unsigned mask=0;mask<128;++mask)
    for(bool owner:{false,true})for(bool count:{false,true})
    for(bool fresh:{false,true})for(bool enabled:{false,true}) {
        auto e=good;e.captured=mask&1;e.settled=mask&2;e.skipped=mask&4;
        e.printing=mask&8;e.blocked=mask&16;e.homed=mask&32;e.compensating=mask&64;
        e.owner=owner?31:32;e.published=count?803:802;
        attempt(e,fresh,enabled,1000,10999,mask==107&&owner&&count&&fresh&&enabled);
        ++cases;
    }
    attempt(good,true,true,1001,10999,false);attempt(good,true,true,1000,1000,false);
    auto e=good;e.ticks-=1;uint32_t stamp=77;
    assert(!traceExitTime(e,0,good.ticks,origin,stamp)&&stamp==77);
    e=good;e.ticks=uint64_t(0x80000000UL)*16000;
    assert(!traceExitTime(e,0,good.ticks,origin,stamp)&&stamp==77);
    assert(!traceExitTime(good,good.ticks+1,good.ticks,origin,stamp)&&stamp==77);
    e=good;e.ticks+=1000ULL*16000;
    assert(!traceExitFresh(gauge,e,0,good.ticks,origin,350,2500));
    assert(!traceExitFresh(gauge,good,0,good.ticks,origin,350,500));
    // A cached sample can still pass the driver's broader age check but
    // exceed the collector's own allowed publication gap.
    e=good;e.ticks+=16000;
    StrainGauge::Sample sample{};
    assert(gauge.latest(now+1,sample)==StrainGauge::Availability::Ready && now+1-sample.readAtMs>0);
    assert(!traceExitFresh(gauge,e,0,good.ticks,origin,0,2500));
    assert(traceExitTime(good,0,good.ticks,UINT32_MAX-5,stamp)&&stamp==4);
    std::printf("Task0043 trace exit controls: %u gate cases plus unsupported, headroom, time/freshness and wrap PASS\n",cases);
}
void collector() {
    unsigned cases=0;
    for(int sign:{1,-1}) {
        PrimeReference ref;
        PresetProposal p{-17,true};
        assert(!proposePresetAtRate(ref,750,Allowance::AddDigits,500,10999,p));
        stable(int16_t(sign*600));assert(ref.begin(gauge,now,context,settings));
        plateau(ref,500,int16_t(sign*600),State::Between);
        plateau(ref,1000,int16_t(sign*1000),State::Between);
        assert(!proposePresetAtRate(ref,750,Allowance::AddDigits,500,10999,p));
        plateau(ref,500,int16_t(sign*600),State::Ready);
        for(uint16_t rate=499;rate<=1001;++rate) {
            for(auto mode:{Allowance::AddDigits,Allowance::Percent}) {
                p={-17,true};const bool supported=rate>=500 && rate<=1000;
                const uint16_t amount=mode==Allowance::AddDigits?500:150;
                assert(proposePresetAtRate(ref,rate,mode,amount,10999,p)==supported);
                if(supported){const int32_t base=600+(int32_t(rate)-500)*400/500;assert(p.digits==(mode==Allowance::AddDigits?base+500:base*150/100)&&!p.clipped);}
                else assert(p.digits==-17&&p.clipped);
                ++cases;
            }
        }
        exitControls(ref);
        // A ready numerical result must still have headroom; no extrapolation.
        p={-17,true};assert(!proposePresetAtRate(ref,1000,Allowance::AddDigits,500,1000,p));
        assert(proposePresetAtRate(ref,1000,Allowance::AddDigits,500,1200,p)&&p.digits==1200&&p.clipped);
        ref.invalidate();p={-17,true};
        assert(!proposePresetAtRate(ref,750,Allowance::AddDigits,500,10999,p)&&p.digits==-17);
    }
    std::printf("Task0043 actual collector scalar preset: %u supported/outside rate-policy cases; signed reference, incomplete/revoked/zero headroom PASS\n",cases);
}
}
int main(){numeric();adc.readyAt=now;gauge.begin(now);adc.conversionMs=125;collector();}
