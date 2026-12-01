#!/usr/bin/env python3
"""Run actual ExtrusionOutput and HAL E-compare source on an absolute-clock host model.
No AVR timing, competing IRQ or final E ownership claim: Timer1 migration follows.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess, os
root=Path(__file__).resolve().parents[1]
source=root/'Repetier'
hal=(source/'HAL.cpp').read_text()
a=hal.index('namespace {\nconstexpr uint8_t advanceCompareGuard = 2;')
b=hal.index('// Inline the direction path',a)
cpp=r'''
#include <stdint.h>
#include <cassert>
#include <cstdio>
#include <algorithm>
#include <vector>
#include "PhysicalEClock.h"
#define INLINE inline
#define _BV(n) (1u<<(n))
#define EXTRUDER_OCIE 1
#define OCF0A 1
static uint8_t EXTRUDER_TIMSK=5;
static uint64_t now=0,due=0,lastEdge=0,lastDirection=0;
static uint32_t physicalPeriod=1;
static unsigned pulses=0,services=0;
static int signedPulses=0,dir=0;
static bool heaterLeaseFailed=false;
namespace Printer { bool blockAll=false; }
struct InterruptProtectedBlock { InterruptProtectedBlock(){} };
struct Counter { operator uint8_t() const { return uint8_t(now/64); } } TCNT0;
struct Compare {
    Compare& operator=(uint8_t target) {
        now+=12; // bounded register-commit latency in this model only
        const uint8_t delta=uint8_t(target-uint8_t(now/64));
        assert(delta); due=(now/64+delta)*64;
        return *this;
    }
} EXTRUDER_OCR;
struct Flag { Flag& operator=(uint8_t v){assert(v==_BV(OCF0A));now+=2;return *this;} } TIFR0;
class Extruder {
public:
    static void setDirection(bool forward) {dir=forward?1:-1;lastDirection=now;}
    static void timedStep(volatile int16_t& pending,int16_t remaining) {
        assert(!Printer::blockAll&&!heaterLeaseFailed&&dir);
        assert(now-lastDirection>=40*64);
        if(pulses)assert(now-lastEdge>=uint64_t(physicalPeriod)*64);
        lastEdge=now; ++pulses; signedPulses+=dir;
        now+=31; pending=remaining;
    }
};
#include "ExtrusionOutput.h"
''' + hal[a:b] + r'''
static bool armed(){return EXTRUDER_TIMSK&_BV(EXTRUDER_OCIE);}
static void service(ExtrusionOutput& output,unsigned late=0){
    assert(armed());now=std::max(now,due)+late;
    output.serviceTimerCompare();++services;
    assert((EXTRUDER_TIMSK&5)==5);
}
static void settle(ExtrusionOutput& output,uint32_t late=0){
    unsigned n=0;while(armed()){service(output,late);assert(++n<100000);}
}
int main(){
    for(uint32_t period:{1u,2u,36u,40u,254u,255u,256u,100000u}){
        ExtrusionOutput output;EXTRUDER_TIMSK=5;now=63;dir=0;pulses=0;signedPulses=0;
        physicalPeriod=period;output.setStepInterval(period);output.setAdvanceEnabled(true);
        output.addSteps(2);assert(armed());
        while(pulses<2)service(output,services%3==0?70000:0);
        assert(!output.pendingSteps()&&armed());
        // Insert work during the cooldown of the last pulse, not at idle.
        const auto oldDue=due;output.addSteps(1);assert(due==oldDue);
        settle(output,1234);assert(pulses==3&&signedPulses==3);
        // An idle reversal with one step waits for explicit drain.
        output.addSteps(-1);assert(!armed());assert(!output.drain());assert(armed());
        settle(output,70000);assert(pulses==4&&signedPulses==2&&!output.pendingSteps());
        // Restart after discard and after changed calibration must be cold.
        output.clearSteps();output.addSteps(-2);assert(armed());
        physicalPeriod=period+1;output.setStepInterval(physicalPeriod);settle(output);assert(signedPulses==0);
        output.resetDirection();output.addSteps(2);assert(armed());
        heaterLeaseFailed=true;unsigned old=pulses;service(output);assert(pulses==old&&!armed());
        heaterLeaseFailed=false;output.inhibit(ExtrusionOutput::Inhibit::Emergency);
        assert(!output.pendingSteps());output.allow(ExtrusionOutput::Inhibit::Emergency);
        output.addSteps(2);assert(armed());Printer::blockAll=true;service(output);assert(pulses==old&&!armed());
        Printer::blockAll=false;output.clearSteps();output.setStepInterval(0);output.addSteps(2);assert(!armed());
        output.clearSteps();
    }
    // The non-Advance owner admits one nominal slot only when its old
    // physical debt has settled; a same-slot ECMP pulse may add one.
    ExtrusionOutput normal;EXTRUDER_TIMSK=5;now=63;dir=0;pulses=0;signedPulses=0;
    physicalPeriod=36;normal.setStepInterval(physicalPeriod);
    assert(normal.canAcceptBaseSteps(true,2)&&!normal.nominalDebtLocked());
    normal.addSteps(1);normal.addSteps(1);
    assert(normal.nominalDebtLocked()&&!normal.canAcceptBaseSteps(false));
    while(normal.pendingSteps())service(normal,10000);
    assert(pulses==2&&signedPulses==2&&normal.canAcceptBaseSteps(false));
    assert(!normal.nominalDebtLocked()&&armed());
    normal.addSteps(-1);settle(normal);
    assert(pulses==3&&signedPulses==1);
    normal.setAdvanceEnabled(true);normal.setAdvanceEnabled(false);
    assert(normal.canAcceptBaseSteps(true));
    normal.addSteps(1);settle(normal);
    assert(pulses==4&&signedPulses==2);
    std::printf("Physical E owner source: %u services, calibrated cooldown, idle restart, reversal, changed period, heater/mechanical inhibit and non-Advance debt PASS\n",services);
}
'''
with TemporaryDirectory() as d:
    p=Path(d)/'e-owner.cpp';p.write_text(cpp);exe=Path(d)/'e-owner'
    subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all','-I',str(source),str(p),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True,timeout=20)
