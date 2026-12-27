#!/usr/bin/env python3
"""Actual-source Advance event potential and compare-distance replay.

This is an isolated host replay, not an AVR timing or GPIO proof. The
potential bound assumes atomic external publications and representable
signed additions; it counts timer services, not delivered physical steps.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

HARNESS = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include "PhysicalEClock.h"
struct InterruptProtectedBlock { InterruptProtectedBlock() {} ~InterruptProtectedBlock() {} };
static bool heaterLeaseFailed=false;
namespace Printer { struct {bool machineFaulted() const {return false;}} printJob; }
#define INLINE inline
#define _BV(n) (1U << (n))
static uint8_t EXTRUDER_TIMSK, EXTRUDER_OCR, TCNT0, TIFR0;
constexpr uint8_t EXTRUDER_OCIE=1, OCF0A=1;
#define private public
#include "ExtrusionOutput.h"
#undef private
struct Extruder {
    static void timedStep(volatile int16_t& pending, int16_t remaining) { pending=remaining; }
    static void setDirection(bool) {}
};
'''
TEST = r'''
static uint64_t chunks(uint32_t ticks) {
    return (uint64_t(ticks)+253)/254;
}
static uint64_t potential(const ExtrusionOutput& e) {
    const int32_t p=e.pendingSteps_;
    const bool armed=EXTRUDER_TIMSK & _BV(EXTRUDER_OCIE);
    return chunks(e.stepInterval_)*uint32_t(p<0?-p:p)
        + (p!=0 && e.direction_!=(p>0?1:-1))
        + (armed ? chunks(e.cooldownRemaining_)+1 : 0);
}
// Exhaust every short same-sign publication/service interleaving,
// including initially armed empty and mismatched singleton states.
// No control mutation occurs during this sign run.
static unsigned long runCases=0;
static void signRun(ExtrusionOutput e, uint8_t mask, int8_t sign,
                    unsigned remaining, unsigned absCarry, unsigned absAdded,
                    unsigned pulses, unsigned nonpulse) {
    ++runCases;
    assert(pulses<=absCarry+absAdded && pulses+nonpulse<=absCarry+3+4*absAdded);
    if (remaining) {
        for (int16_t count : {1,2}) {
            ExtrusionOutput next=e;
            EXTRUDER_TIMSK=mask;
            const uint64_t before=potential(next);
            next.addSteps(sign*count);
            assert(potential(next)<=before+uint64_t(count)+3);
            signRun(next,EXTRUDER_TIMSK,sign,remaining-1,absCarry,
                    absAdded+count,pulses,nonpulse);
        }
    }
    if (mask & _BV(EXTRUDER_OCIE)) {
        const int16_t old=e.pendingSteps_;
        EXTRUDER_TIMSK=mask;
        EXTRUDER_OCR=250;TCNT0=1;
        const uint64_t before=potential(e);
        e.serviceTimerCompare();
        assert(potential(e)<before);
        const bool pulse=old!=e.pendingSteps_;
        if (pulse) assert(e.pendingSteps_==old-(old>0?1:-1));
        signRun(e,EXTRUDER_TIMSK,sign,remaining,absCarry,absAdded,
                pulses+pulse,nonpulse+!pulse);
    }
}
// Replaying the same fractional lead is not idempotent when a base
// step arrives. Its IRQ may absorb that step before the next observation.
static void repeatedLead() {
    unsigned cases=0;
    for (uint32_t speed : {1493u,1523u}) {
        const uint32_t target=speed*163;
        assert(target/65536==3 && target%65536);
        for (bool serviced : {false,true}) {
            ExtrusionOutput e;
            e.direction_=1;
            e.stepInterval_=36;
            e.advanceEnabled_=true;
            e.leadSteps_=4;
            EXTRUDER_TIMSK=5;EXTRUDER_OCR=250;TCNT0=1;TIFR0=0;
            e.trackLead(target);
            assert(e.leadSteps_==4 && !e.pendingSteps() && EXTRUDER_TIMSK==5);
            e.addSteps(1);
            assert(e.pendingSteps()==1 && EXTRUDER_TIMSK==7);
            if (serviced) e.serviceTimerCompare();
            const auto deadline=EXTRUDER_OCR;
            e.trackLead(target);
            assert(e.leadSteps_==(serviced?4:3) && !e.pendingSteps());
            assert(EXTRUDER_TIMSK==7 && EXTRUDER_OCR==deadline);
            // An exact integral release cannot keep a fractional hold.
            e.trackLead(3u<<16);
            assert(e.leadSteps_==3 && e.pendingSteps()==(serviced?-1:0));
            ++cases;
        }
    }
    printf("%u repeated fractional lead interleavings PASS\n",cases);
}

int main() {
    repeatedLead();
    unsigned long count=0;
    for (int32_t pending=INT16_MIN; pending<=INT16_MAX; ++pending)
        for (int8_t direction=-1; direction<=1; ++direction)
            for (bool drain : {false,true}) {
                ExtrusionOutput e;
                e.pendingSteps_=pending;e.direction_=direction;e.draining_=drain;
                e.advanceEnabled_=true;e.stepInterval_=3;
                EXTRUDER_TIMSK=7;EXTRUDER_OCR=250;TCNT0=1;TIFR0=0;
                const uint64_t before=potential(e);
                e.serviceTimerCompare();
                assert(potential(e)<before);
                assert((EXTRUDER_TIMSK & ~_BV(EXTRUDER_OCIE))==5);
                ++count;
            }
    // Entire invariant interval, with lead endpoints and interior samples.
    // Exercise actual admission, two-step publication, lead transitions,
    // service and drain. Compare against a wide independent debt ledger.
    unsigned long debtCases=0;
    for (int32_t q=-32767; q<=16384; ++q)
        for (int16_t lead : {0, 1, 8191, 16383})
            for (int8_t dir : {-1, 1}) {
                ExtrusionOutput e;
                e.advanceEnabled_=true;
                e.leadSteps_=lead;
                e.pendingSteps_=q+lead;
                e.direction_=dir;
                e.stepInterval_=3;
                EXTRUDER_TIMSK=5;
                const bool admitted=e.canAcceptBaseSteps(dir>0);
                assert(admitted==(q+2*dir>=-32767 && q+2*dir<=16384));
                const int32_t debt=q+(admitted?2*dir:0);
                if (admitted) { e.addSteps(dir); e.addSteps(dir); }
                assert(int32_t(e.pendingSteps())==debt+lead);
                for (int16_t next : {0, 16383, 1, 8191, 0}) {
                    e.setLeadSteps(next);
                    assert(int32_t(e.pendingSteps())==debt+next);
                    assert(e.leadSteps_==next);
                }
                e.drain();
                assert(int32_t(e.pendingSteps())==debt);
                if (debt) {
                    const uint64_t before=potential(e);
                    e.serviceTimerCompare();
                    assert(potential(e)<before);
                }
                assert(int32_t(e.pendingSteps())>=-32767 && int32_t(e.pendingSteps())<=16384);
                ++debtCases;
            }
    printf("%lu bounded base/lead/debt cases PASS\\n",debtCases);
    // Group reservation: allow arbitrary service between same-direction
    // publications. For each lead and debt, check every legacy legal cap.
    // The extrema are either the initial q or the service fixed point -lead.
    unsigned long groupCases=0;
    for (int32_t q=-32767; q<=16384; ++q)
        for (int16_t lead : {0, 1, 8191, 16383})
            for (int8_t dir : {-1,1})
                for (uint8_t slots=1; slots<=20; ++slots) {
                    ExtrusionOutput e;
                    e.advanceEnabled_=true;
                    e.leadSteps_=lead;e.pendingSteps_=q+lead;
                    bool allowed=e.canAcceptBaseSteps(dir>0,2*slots);
                    assert(allowed==(q+2*slots*dir>=-32767 && q+2*slots*dir<=16384));
                    if (allowed) {
                        // Each service moves toward the fixed point, so all
                        // possible interleavings lie between these extrema.
                        int32_t worst=dir>0?(q > -lead?q:-lead):(q < -lead?q:-lead);
                        worst+=2*slots*dir;
                        assert(worst>=-32767 && worst<=16384);
                        assert(worst+lead>=INT16_MIN && worst+lead<=INT16_MAX);
                    }
                    ++groupCases;
                }
    printf("%lu bounded group reservations PASS\n",groupCases);
    for (int16_t p=-4;p<=4;++p)
        for (int8_t direction=-1;direction<=1;++direction)
            for (bool drain : {false,true})
                for (bool armed : {false,true})
                    for (int8_t sign : {-1,1}) {
                        ExtrusionOutput e;
                        e.pendingSteps_=p;e.direction_=direction;e.draining_=drain;
                        e.advanceEnabled_=true;e.stepInterval_=3;
                        signRun(e,armed?7:5,sign,4,p<0?-p:p,0,0,0);
                    }
    printf("%lu same-sign arrival/service interleavings PASS\n",runCases);
    // Each actual cooldown-only invocation must also consume potential.
    for (uint32_t interval : {1UL,36UL,254UL,255UL,100000UL,UINT32_MAX+0UL}) {
        for (uint32_t rem : {0UL,1UL,253UL,254UL,255UL,interval+0UL}) {
            if(rem>interval) continue;
            for (int16_t pending : {-2,-1,0,1,2}) {
                ExtrusionOutput e;
                e.stepInterval_=interval;e.cooldownRemaining_=rem;
                e.pendingSteps_=pending;e.direction_=1;e.draining_=true;
                EXTRUDER_TIMSK=7;EXTRUDER_OCR=250;TCNT0=1;
                const uint64_t before=potential(e);
                e.serviceTimerCompare();
                assert(potential(e)<before);
            }
        }
    }
    // Every old compare and counter phase; full-width chunks never
    // repay elapsed compare time. The old OCR value is irrelevant.
    unsigned long timing=0;
    for (unsigned due=0; due<256; ++due)
        for (unsigned now=0; now<256; ++now)
            for (uint32_t interval : {0UL,1UL,2UL,3UL,15UL,16UL,40UL,253UL,
                                     254UL,255UL,256UL,65535UL,65536UL,UINT32_MAX-1UL,UINT32_MAX+0UL}) {
                uint32_t remaining=interval;
                TCNT0=now;EXTRUDER_OCR=due;TIFR0=0;
                schedulePhysicalECompare(remaining);
                uint32_t chunk=interval>254?254:interval;
                assert(uint8_t(EXTRUDER_OCR-TCNT0)==(chunk?chunk+1:2));
                assert(remaining==interval-chunk && TIFR0==_BV(OCF0A));
                ++timing;
            }
    printf("%lu complete signed-pending/direction/drain service states; %lu phase/chunk cases PASS\n", count,timing);
}
'''

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True)
    a=p.parse_args()
    hal=(a.source/'HAL.cpp').read_text()
    start=hal.index('namespace {\nconstexpr uint8_t advanceCompareGuard = 2;')
    end=hal.index('// Inline the direction path',start)
    assert 'void ExtrusionOutput::serviceTimerCompare()' in hal[start:end]
    with tempfile.TemporaryDirectory() as d:
        f=Path(d)/'advance.cpp'
        f.write_text('#include <initializer_list>\n'+HARNESS+hal[start:end]+TEST)
        exe=Path(d)/'advance'
        subprocess.run(['c++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-I',str(a.source),str(f),'-o',str(exe)],check=True)
        subprocess.run([str(exe)],check=True)

if __name__=='__main__':main()
