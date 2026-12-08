#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <vector>
#include "strain-gauge-device.h"
#include "../research/task0043/PrimeReference.h"
#include "../research/task0043/PrimePreset.h"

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
