#!/usr/bin/env python3
"""Exercise actual queue/guarded period publications with instrumented legacy lookup.
Host executes actual bounded ramp arithmetic and substitutes Advance output;
linked AVR tests cover their compiled implementation. Compare cached vs always-lookup ramp state and verify
activation, owner handoff and DigitFlow separation.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--source',type=Path,required=True)
a=p.parse_args(); fw=a.source.resolve()
e=(fw/'StepExecutor.cpp').read_text(); hal=(fw/'HAL.cpp').read_text()
def extract(start,end):
    begin=e.index(start)
    return e[begin:e.index(end,begin)]
period=hal[hal.index('// Task0025 period tables:'):hal.index('} // CPUDivU2')+len('} // CPUDivU2')]
anchor='int32_t HAL::CPUDivU2(unsigned int divisor) {'
assert period.count(anchor)==1
period=period.replace(anchor,anchor+'\n    ++lookups;')
activate=extract('        queuedRate = move->stepProfile.vStart;', '    }\n\n    if (directionOwner != DirectionOwner::Queued)')
resume=extract('    if (directionOwner != DirectionOwner::Queued) {', '    return performMove<FOR_QUEUE>(move);')
guard=extract('            const speed_t start = direct.stepProfile.vStart', '\n        }\n\n        if (!guardedStartup)')
ramp=extract('speed_t StepExecutor::nextStepSpeed', '// Isolate completion from step scheduling.')
publication=extract('    const uint32_t previousPeriod = forQueue ?', '    // Prepared cadence scheduling begins here.')
cpp=r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <algorithm>
#include <initializer_list>
#define F_CPU 16000000UL
#define PROGMEM
#define pgm_read_word(p) (*(p))
#define pgm_read_dword(p) (*(p))
using speed_t=uint16_t;
constexpr uint8_t FOR_DIRECT=0,FOR_QUEUE=1,Y_AXIS=1,FLAG_DECELERATING=4;
static unsigned lookups=0,advances=0,directions=0;
static uint16_t lastAdvance=0;
struct HAL {
    static int32_t CPUDivU2(unsigned int divisor);
    static uint16_t ComputeV(uint32_t ticks,uint32_t accel){return uint16_t((uint64_t(ticks>>8)*accel)>>10);}
    static void forbidInterrupts(){} static void allowInterrupts(){}
};
struct PrintLine {
    struct {uint16_t vStart=0,vMax=0,vEnd=0;uint32_t accelSteps=0,decelSteps=0,fAcceleration=0;} stepProfile;
    int32_t stepsRemaining=100000;
    uint8_t flags=0,primaryAxis=0;
    float fullSpeed=0;
};
#define private public
#include "StepExecutor.h"
#undef private
namespace Printer {struct {uint16_t scale=0;uint16_t intervalScale(){return scale;}}digitCompensation;}
uint32_t StepExecutor::guardedIntervalTicks=10000;
volatile uint32_t StepExecutor::stepIntervalTicks=10000;
uint16_t StepExecutor::queuedRate=0;
uint8_t StepExecutor::stepsPerTimerCall=1;
MotionAdmission::CadenceCursor StepExecutor::queuedCadence{};
uint16_t StepExecutor::queuedCadencePeriod=0;
volatile float StepExecutor::nominalFeedrate_=0;
StepExecutor::StepClock StepExecutor::stepClocks[2];
StepExecutor::DirectionOwner StepExecutor::directionOwner=DirectionOwner::None;
void StepExecutor::updateAdvanceSteps(const PrintLine&,uint16_t v){++advances;lastAdvance=v;}
void StepExecutor::adjustDirections(PrintLine&){++directions;}
''' + period + '\n' + ramp + r'''
struct Probe:StepExecutor {
    static long activate(PrintLine* move){
''' + activate + r'''
    }
    static void resume(PrintLine* move){
''' + resume + r'''
    }
    static void guardStart(PrintLine& direct){
''' + guard + r'''
    }
    static uint32_t update(PrintLine* move,uint8_t forQueue,uint8_t completed){
''' + publication + r'''
        return interval;
    }
    static uint32_t raw(uint16_t v){return std::max<uint32_t>(minimumStepIntervalTicks,HAL::CPUDivU2(v));}
};
// Independent wide arithmetic reference. Retain the same group/phase
// sequence and cache checks; no historical uint16 overflow is an oracle.
struct WideClock {
    uint64_t ticks=0;
    uint32_t steps=0;
    uint16_t peak=0;
    void start(uint16_t speed){ticks=0;steps=0;peak=speed;}
};
static uint16_t referenceRamp(PrintLine& m,WideClock& c,uint8_t count,uint32_t period){
    c.steps+=count;
    const auto& p=m.stepProfile;
    if(c.steps<=p.accelSteps){
        c.ticks+=uint64_t(period)*count;
        c.peak=std::min<uint64_t>(p.vMax,p.vStart+(((c.ticks>>8)*p.fAcceleration)>>10));
        return c.peak;
    }
    if(m.stepsRemaining>int32_t(p.decelSteps))return p.accelSteps?c.peak:p.vMax;
    if(!(m.flags&FLAG_DECELERATING)){
        c.ticks=0;m.flags|=FLAG_DECELERATING;
    }else c.ticks+=uint64_t(period)*count;
    const uint64_t loss=((c.ticks>>8)*p.fAcceleration)>>10;
    return loss>=c.peak?p.vEnd:std::max<uint16_t>(c.peak-loss,p.vEnd);
}
static void compareLiveClock(const PrintLine& m,const Probe::StepClock& c,const WideClock& ref){
    assert(c.steps==ref.steps&&c.peak==ref.peak);
    if(c.steps<=m.stepProfile.accelSteps||m.stepsRemaining<=int32_t(m.stepProfile.decelSteps))
        assert(c.ticks==uint32_t(ref.ticks)&&c.epochs==std::min<uint64_t>(4,ref.ticks>>32));
}
int main(){
    using P=Probe;
    PrintLine m,d;
    for(uint16_t v=0;v<512;++v)
        assert(uint32_t(HAL::CPUDivU2(v))==F_CPU/(v?v:1));
    for(uint32_t v=0;v<=65535;++v){
        m.stepProfile.vStart=m.stepProfile.vMax=uint16_t(v); m.stepProfile.vEnd=0;
        auto expected=P::raw(v); unsigned l=lookups,ad=advances;
        assert(P::activate(&m)==long(expected>>1));
        assert(lookups==l+1 && advances==ad+1 && lastAdvance==v);
        assert(P::queuedRate==v && P::stepIntervalTicks==expected && P::stepsPerTimerCall==1);
        P::stepClocks[FOR_QUEUE].start(v); l=lookups;ad=advances;
        assert(P::update(&m,FOR_QUEUE,1)==expected);
        assert(lookups==l+(v==0) && advances==ad+1 && lastAdvance==v);
        assert(P::stepClocks[FOR_QUEUE].steps==1);
    }
    // Real low-rate queue and guard periods, not a ten-step/s floor.
    // Full production Q10 interval bound: 16M * 20 = 320M cycles.
    for(uint16_t rate=1;rate<10;++rate){
        PrintLine slow;
        slow.stepProfile.vStart=slow.stepProfile.vMax=rate;
        P::activate(&slow);
        P::stepClocks[FOR_QUEUE].start(rate);
        Printer::digitCompensation.scale=20480;
        assert(P::update(&slow,FOR_QUEUE,1)==20UL*(F_CPU/rate));
        P::guardStart(slow);
        assert(P::guardedIntervalTicks==F_CPU/rate);
        Printer::digitCompensation.scale=0;
    }
    m.stepProfile.vStart=990;m.stepProfile.vEnd=990;m.stepProfile.vMax=15238;
    m.stepProfile.accelSteps=45;m.stepProfile.decelSteps=45;m.stepProfile.fAcceleration=228570;
    m.stepsRemaining=200;m.flags=0;P::activate(&m);P::stepClocks[FOR_QUEUE].start(990);
    PrintLine ref=m;WideClock refClock;refClock.start(m.stepProfile.vStart);uint16_t prev=P::queuedRate;
    uint32_t period=P::stepIntervalTicks;unsigned changed=0,reused=0;
    for(unsigned i=0;m.stepsRemaining>0;++i){
        uint8_t done=std::min<int32_t>(1+i%3,m.stepsRemaining);
        m.stepsRemaining-=done;ref.stepsRemaining-=done;
        uint16_t v=referenceRamp(ref,refClock,done,period);period=P::raw(v);
        unsigned l=lookups,ad=advances;Printer::digitCompensation.scale=i%2?768:1024;
        uint32_t expected=uint32_t(period*Printer::digitCompensation.scale)>>10;
        assert(P::update(&m,FOR_QUEUE,done)==expected);
        assert(P::stepIntervalTicks==period && P::queuedRate==v && lastAdvance==v && advances==ad+1);
        assert(lookups==l+(v!=prev||!v));changed+=v!=prev;reused+=v==prev&&v;prev=v;
        auto c=P::stepClocks[FOR_QUEUE];compareLiveClock(m,c,refClock);assert(m.flags==ref.flags);
        if(i==10){
            uint32_t q=P::stepIntervalTicks;uint16_t rate=P::queuedRate;P::stepsPerTimerCall=7;
            d.stepProfile.vStart=5000;d.stepProfile.vMax=10000;P::stepClocks[FOR_DIRECT].start(5000);
            P::guardStart(d);assert(P::guardedIntervalTicks==P::raw(5000));
            assert(P::update(&d,FOR_DIRECT,1)==P::raw(10000));
            assert(P::stepIntervalTicks==q&&P::queuedRate==rate&&P::stepsPerTimerCall==7);
            P::directionOwner=P::DirectionOwner::Direct;ad=advances;unsigned dir=directions;l=lookups;
            P::resume(&m);assert(P::directionOwner==P::DirectionOwner::Queued&&advances==ad+1&&lastAdvance==rate&&directions==dir+1&&lookups==l);
            P::resume(&m);assert(advances==ad+1&&directions==dir+1);
        }
    }
    assert(changed && reused && (m.flags&FLAG_DECELERATING));
    m.stepProfile.vStart=192;unsigned l=lookups;P::activate(&m);
    assert(lookups==l+1 && P::queuedRate==192 && P::stepIntervalTicks==P::raw(192));
    // Exhaust short/long, triangular/trapezoidal, zero-acceleration and
    // zero-deceleration profiles with every legal legacy group size.
    // Remaining distance decreases only by a physically completed group;
    // a final short group can cross either ramp boundary.
    unsigned profiles=0;uint64_t groups=0;
    for(uint32_t distance:{1U,2U,7U,20U,21U,65U,251U,4096U})
        for(uint32_t acc:{0U,1U,distance/3,distance/2,distance})
            for(uint32_t dec:{0U,1U,distance/3,distance/2,distance}){
                if(acc+dec>distance)continue;
                for(uint8_t n=1;n<=20;++n){
                    PrintLine a,b;
                    a.stepProfile.vStart=990;a.stepProfile.vEnd=790;a.stepProfile.vMax=15238;
                    a.stepProfile.accelSteps=acc;a.stepProfile.decelSteps=dec;
                    a.stepProfile.fAcceleration=228570;a.stepsRemaining=distance;b=a;
                    P::StepClock ac;WideClock bc;ac.start(a.stepProfile.vStart);bc.start(a.stepProfile.vStart);
                    uint32_t period=P::raw(a.stepProfile.vStart);
                    while(a.stepsRemaining){
                        uint8_t count=std::min<int32_t>(n,a.stepsRemaining);
                        a.stepsRemaining-=count;b.stepsRemaining-=count;
                        const uint16_t av=P::nextStepSpeed(a,ac,count,period);
                        const uint16_t bv=referenceRamp(b,bc,count,period);
                        assert(av==bv&&a.flags==b.flags);
                        compareLiveClock(a,ac,bc);
                        period=P::raw(av);++groups;
                    }
                    ++profiles;
                }
            }
    // Seed valid low/high elapsed boundary states and exercise the real
    // source-extracted ramp with maximum allowed publication increments.
    unsigned extremes=0;
    for(uint32_t a:{0U,1U,2U,3U,4U,65535U,65536U,228570U,0xffffffU})
        for(uint8_t epoch=0;epoch<=4;++epoch)
            for(uint32_t low:{0U,255U,256U,0x7fffffffU,0xffffff00U,0xffffffffU})
                for(bool braking:{false,true}) {
                    PrintLine m1,m2;
                    m1.stepProfile.vStart=10;m1.stepProfile.vEnd=10;m1.stepProfile.vMax=31250;
                    m1.stepProfile.fAcceleration=a;m1.stepProfile.accelSteps=braking?0:100;
                    m1.stepProfile.decelSteps=braking?100:0;m1.stepsRemaining=100;
                    if(braking)m1.flags|=FLAG_DECELERATING;
                    m2=m1;P::StepClock ac;WideClock bc;
                    ac.start(braking?31250:10);bc.start(ac.peak);
                    ac.ticks=low;ac.epochs=epoch;bc.ticks=(uint64_t(epoch)<<32)|low;
                    for(unsigned i=0;i<4;++i){
                        m1.stepsRemaining-=20;m2.stepsRemaining-=20;
                        assert(P::nextStepSpeed(m1,ac,20,16000000)==referenceRamp(m2,bc,20,16000000));
                        compareLiveClock(m1,ac,bc);++extremes;
                    }
                }
    printf("%u actual source adversarial ramp updates PASS\n",extremes);
    printf("65536 cold/warm period pairs, ramp changed=%u reused=%u, guarded suspension/resume, DigitFlow and Advance PASS\n",changed,reused);
    printf("%u independent wide-reference ramp profiles, %llu completed groups PASS\n",profiles,(unsigned long long)groups);
}
'''
with tempfile.TemporaryDirectory() as d:
    src=Path(d)/'replay.cpp';exe=Path(d)/'replay';src.write_text(cpp)
    subprocess.run(['c++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all','-I',str(fw),str(src),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
