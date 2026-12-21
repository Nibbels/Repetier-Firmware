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
#include "e-clock-timer.h"
using TestTimer::now;
static uint64_t lastEdge=0,lastDirection=0;
static uint32_t physicalPeriod=1;
static unsigned pulses=0,services=0;
static int signedPulses=0,dir=0;
static bool heaterLeaseFailed=false;
namespace Printer { bool injectedFault=false;struct {bool machineFaulted()const{return injectedFault;}} printJob; }
struct InterruptProtectedBlock { InterruptProtectedBlock(){} };
class Extruder {
public:
    static void setDirection(bool forward) {dir=forward?1:-1;lastDirection=now;}
    static void timedStep(volatile int16_t& pending,int16_t remaining) {
        assert(!Printer::injectedFault&&!heaterLeaseFailed&&dir);
        assert(now-lastDirection>=40*64);
        if(pulses)assert(now-lastEdge>=uint64_t(physicalPeriod)*64);
        lastEdge=now; ++pulses; signedPulses+=dir;
        TestTimer::advance(now+31); pending=remaining;
    }
};
#include "ExtrusionOutput.h"
''' + hal[a:b] + r'''
static bool armed(){return EXTRUDER_TIMSK&_BV(EXTRUDER_OCIE);}
static void service(ExtrusionOutput& output,unsigned late=0){
    assert(armed());
    if(TestTimer::pendingSince==TestTimer::never)
        TestTimer::advance(TestTimer::nextFlag());
    TestTimer::advance(now+late);
    TestTimer::seenWake=TestTimer::pendingSince;
    TestTimer::pendingSince=TestTimer::never;  // vector acknowledgement
    TestTimer::advance(now+10);
    output.serviceTimerCompare();++services;
    assert((EXTRUDER_TIMSK&5)==5);
}
static void settle(ExtrusionOutput& output,uint32_t late=0){
    unsigned n=0;while(armed()){service(output,late);assert(++n<100000);}
}
// Exhaust the relative old OCR / prescaler phase, both possible event/clear
// orders, both old-match hypotheses and both initial OCF states. Rotate
// the counter through the wrap independently. This is an admitted register
// state control, with declared instruction delays, not a silicon latency.
static void checkStarts() {
    using namespace TestTimer;
    const uint32_t intervals[] = {1,40,254,255,509};
    unsigned cases=0,nearArms=0,ties=0,flagBeforeEnable=0;
    uint64_t minNear=never,maxNear=0;
    for (uint32_t interval : intervals) {
        ExtrusionOutput warm;
        init(4096,0);physicalPeriod=interval;
        dir=0;pulses=0;retainOld=false;eventWinsClear=false;
        warm.setStepInterval(interval);warm.addSteps(2);settle(warm);
        assert(dir==1 && !armed() && warm.pendingSteps()==0);
        for (unsigned phase=0;phase<64;++phase) for (unsigned distance=0;distance<256;++distance) {
            const uint8_t start=uint8_t(phase*17+distance*13);
            // W1C at t+2 and counter read at t+3 in these test adapters.
            // Derive the physical next flag from the register at entry.
            const uint64_t begin=(uint64_t(1024)+start)*64+phase;
            const uint8_t old=uint8_t(counter(begin+3)+distance);
            for(bool reset:{false,true}) for(bool sticky:{false,true})
            for(bool retains:{false,true}) for(bool setWins:{false,true}) {
                ExtrusionOutput output=warm;
                init(begin,old,sticky);
                pulses=0;dir=1;lastDirection=0;physicalPeriod=interval;
                // Use the actual recoverable inhibit and release to create the
                // reset state. It only writes TIMSK; seed the declared entry
                // register phase again after that operation finishes.
                if(reset) {
                    output.inhibit(ExtrusionOutput::Inhibit::Pressure);
                    output.allow(ExtrusionOutput::Inhibit::Pressure);
                    init(begin,old,sticky);
                }
                retainOld=retains;eventWinsClear=setWins;
                accessDelay=1+(phase+distance)%59;
                const uint64_t natural=nextNatural();
                output.addSteps(1);
                assert(armed() && output.pendingSteps()==1 && retargets==0);
                const uint64_t armSample=sample;
                const bool near=distance<=1;
                const uint64_t first=pendingSince==never?nextFlag():pendingSince;
                const uint8_t offset=reset?uint8_t(std::min<uint32_t>(interval,254)+1):2;
                if(near) {
                    assert(first==natural && first>armSample && first-armSample<=128);
                    minNear=std::min(minNear,first-armSample);
                    maxNear=std::max(maxNear,first-armSample);
                    flagBeforeEnable+=first<=enableTime;
                    ++nearArms;
                } else {
                    const uint64_t expected=(armSample/64+offset+1)*64;
                    assert(first==expected);
                }
                ties+=clearTies;
                service(output);
                assert(seenWake==first);
                if(near && reset) assert(pulses==0 && output.pendingSteps()==1);
                // Assert the full calibrated wait even at an interrupted cold
                // start. No arbitrary period-dependent delay is injected.
                unsigned further=0;
                while(!pulses) {service(output); assert(++further<8);}
                assert(pulses==1 && !output.pendingSteps() && retargets==0);
                if(reset) assert(lastEdge>=armSample+uint64_t(interval)*64+1);
                ++cases;
            }
        }
    }
    assert(minNear==1 && maxNear==128 && ties && flagBeforeEnable);
    std::printf("E start controls: %u cases, %u natural wakes, %u clear ties, "
                "%u flags at/before enable, natural wake %llu..%llu cycles PASS\n",
                cases,nearArms,ties,flagBeforeEnable,
                (unsigned long long)minNear,(unsigned long long)maxNear);
}
// AllOutputs drains signed debt, not the physical direction wait. Release
// lead while a newly published direction is still settling, then exercise
// the existing reset/allow/calibration owners before the first rising edge.
static void checkDirectionResets() {
    using namespace TestTimer;
    unsigned cases=0;
    for (uint32_t interval : {1u,5u,36u,40u,255u})
    for (unsigned phase=0;phase<64;++phase)
    for (bool retains : {false,true})
    for (bool setWins : {false,true})
    for (bool reverse : {false,true})
    for (unsigned action=0;action<6;++action) {
        ExtrusionOutput output;
        init(4096+phase, 0); accessDelay=12;
        retainOld=retains; eventWinsClear=setWins;
        pulses=0; signedPulses=0; dir=0; lastDirection=lastEdge=0;
        physicalPeriod=interval;
        output.setStepInterval(interval);
        output.setAdvanceEnabled(true);
        if (reverse) output.addSteps(-2); else output.setLeadSteps(2);
        while (!dir) { assert(armed()); service(output); }
        const int sign=reverse?-1:1;
        assert(dir==sign && !pulses && armed());
        const uint64_t directionTime=lastDirection;
        if (reverse) output.addSteps(2); else output.setLeadSteps(0);
        assert(output.drain() && !output.pendingSteps() && armed());
        output.cancelDrain();
        TestTimer::advance(now+phase); // vary the reset phase after DIR publication
        if (action==0) {
            // Changed calibration after an apparently settled drain.
            physicalPeriod=interval==1?5:1;
            output.setStepInterval(physicalPeriod);
        } else if (action==1) {
            output.inhibit(ExtrusionOutput::Inhibit::Pressure);
            output.allow(ExtrusionOutput::Inhibit::Pressure);
        } else if (action==2) {
            output.clearSteps();
        } else if (action==3) {
            // A second masked reset must not forget the outstanding DIR wait.
            output.clearSteps();
            physicalPeriod=interval==1?5:1;
            output.setStepInterval(physicalPeriod);
        } else if (action==4) {
            // Unknown direction on tool handoff requires a fresh alignment.
            output.resetDirection();
            physicalPeriod=interval==1?5:1;
            output.setStepInterval(physicalPeriod);
        } else {
            // No-op calibration retains the original armed direction wait.
            output.setStepInterval(interval);
        }
        output.addSteps(2*sign);
        assert(armed());
        settle(output);
        assert(pulses==2 && signedPulses==2*sign && !output.pendingSteps());
        assert(lastEdge>=directionTime+40*64);
        ++cases;
    }
    std::printf("E direction reset controls: %u actual-owner cases PASS\n", cases);
}

// Exercise the real direction gate at arm and at compare. A brief
// excursion to two steps can disappear before DIR is written. After
// alignment a remaining single step is already eligible.
static void checkHeldStep() {
    unsigned cases = 0;
    for (unsigned phase=0; phase<64; ++phase)
    for (uint32_t interval : {36u,40u,255u})
    for (int sign : {-1,1})
    for (int known : {0,1})
    for (int action=0; action<7; ++action) {
        ExtrusionOutput out;
        TestTimer::init(phase,0);
        dir=0; pulses=0; signedPulses=0; lastEdge=lastDirection=0;
        physicalPeriod=interval;
        out.setStepInterval(interval);
        out.setAdvanceEnabled(action!=6);
        if (known) {
            out.addSteps(-2*sign);
            settle(out);
        }
        const int oldDir=dir, oldNet=signedPulses;
        const unsigned oldCount=pulses;
        assert(oldDir==(known ? -sign : 0));
        out.addSteps(sign);
        if (action==6) { // Advance off
            assert(armed()); settle(out);
            assert(dir==sign && signedPulses==oldNet+sign && !out.pendingSteps());
        } else {
            assert(!armed());
            out.postponeRelaxation();
            for(unsigned tick=0;tick<256;++tick) {
                TestTimer::advance(now+16384);
                out.onIdleTick();
                assert(!armed() && out.pendingSteps()==sign && dir==oldDir);
            }
            assert(out.relaxDelayElapsed() && out.nominalBalanceLocked()==sign);
            if(action==0) { // opposite input cancels without a pulse
                out.addSteps(-sign);
                assert(!armed() && !out.pendingSteps() && pulses==oldCount);
            } else if(action==1) { // sustained same-sign addition
                out.addSteps(sign); assert(armed()); settle(out);
                assert(!out.pendingSteps() && signedPulses==oldNet+2*sign);
            } else if(action==2) { // explicit drain
                assert(!out.drain() && armed()); settle(out);
                assert(out.drain() && !out.pendingSteps() && signedPulses==oldNet+sign);
            } else if(action==3) { // brief crossings do not force alignment
                for(unsigned j=0;j<16;++j) {
                    out.addSteps(sign); assert(armed() && out.pendingSteps()==2*sign);
                    out.addSteps(-sign); settle(out);
                    assert(out.pendingSteps()==sign && dir==oldDir && pulses==oldCount);
                }
            } else if(action==4) { // once aligned, a singleton can be served
                out.addSteps(sign);
                for(unsigned n=0;dir!=sign;++n) {assert(n<8);service(out);}
                assert(pulses==oldCount && out.pendingSteps()==2*sign);
                out.addSteps(-sign); settle(out);
                assert(!out.pendingSteps() && signedPulses==oldNet+sign);
            } else { // inhibition explicitly discards, not settlement
                assert(out.inhibit(ExtrusionOutput::Inhibit::MotorsDisabled)==sign);
                assert(!out.pendingSteps() && !armed() && pulses==oldCount);
            }
        }
        ++cases;
    }
    std::printf("E singleton direction controls %u PASS\n",cases);
}

int main(){
    checkHeldStep();
    checkStarts();
    checkDirectionResets();
    services=0;TestTimer::accessDelay=12;TestTimer::retainOld=false;TestTimer::eventWinsClear=false;
    for(uint32_t period:{1u,2u,36u,40u,254u,255u,256u,100000u}){
        ExtrusionOutput output;TestTimer::init(63,0);dir=0;pulses=0;signedPulses=0;
        physicalPeriod=period;output.setStepInterval(period);output.setAdvanceEnabled(true);
        output.addSteps(2);assert(armed());
        while(pulses<2)service(output,services%3==0?70000:0);
        assert(!output.pendingSteps()&&armed());
        // Insert work during the cooldown of the last pulse, not at idle.
        const auto oldDue=TestTimer::nextFlag();output.addSteps(1);assert(TestTimer::nextFlag()==oldDue);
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
        output.addSteps(2);assert(armed());Printer::injectedFault=true;service(output);assert(pulses==old&&!armed());
        Printer::injectedFault=false;output.clearSteps();output.setStepInterval(0);output.addSteps(2);assert(!armed());
        output.clearSteps();
    }
    // The non-Advance owner admits one nominal slot only when its old
    // physical debt has settled; a same-slot ECMP pulse may add one.
    ExtrusionOutput normal;TestTimer::init(63,0);dir=0;pulses=0;signedPulses=0;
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
    subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all','-I',str(source),'-I',str(root/'tests'),str(p),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True,timeout=20)
