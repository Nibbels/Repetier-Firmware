#!/usr/bin/env python3
"""Exercise actual publication owners and exact legacy pack arithmetic.

The seven-slot fixed fallback bound is a termination/range invariant, not a selection rule,
CPU capacity or electrical timing certificate.
"""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--source',type=Path,required=True)
a=p.parse_args();source=a.source.resolve()
e=(source/'StepExecutor.cpp').read_text()
pack=e[e.index('    // Packing keeps the legacy threshold'):e.index('    // A guarded switch or scan move gets one final settled validation')]
header=(source/'StepExecutor.h').read_text()
assert re.search(r'legacyPackingIntervalTicks\s*=\s*3300\b',header)
assert 'packingInterval_' not in header+e and 'setPackingInterval' not in header+e
harness=r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
struct InterruptProtectedBlock { InterruptProtectedBlock(){} ~InterruptProtectedBlock(){} };
#define private public
#include "StepExecutor.h"
#include "DigitCompensation.h"
#undef private
uint8_t StepExecutor::stepsPerTimerCall=1;
struct Probe:StepExecutor {
    static uint32_t select(uint32_t interval,bool forQueue=true,bool guarded=false,bool zPrimary=false) {
''' + pack + r'''
        return interval;
    }
};
int main() {
    DigitCompensation regulator(0,32767);
    // Test the sole publication path across its entire uint16_t interface.
    for (uint32_t scale=0;scale<=65535;++scale) {
        regulator.publishIntervalScale(uint16_t(scale));
        assert(regulator.intervalScale()==(scale && scale<1024?1024:scale>20480?20480:scale));
    }
    // All interpolated goals for the widest legal threshold interval,
    // all speed percentages, both saturation endpoints, binary32 math.
    unsigned long goals=0;
    for (int16_t e=-128;e<=127;++e) for(int16_t f=-128;f<=127;++f) {
        regulator.setFlowProfile({0,32767,int8_t(e),int8_t(f)});
        const auto p=regulator.flowProfile();
        assert(p.extrusionPercent>=-70 && p.extrusionPercent<=0);
        assert(p.speedPercent>=-95 && p.speedPercent<=0);
        assert((100+p.extrusionPercent)*(100+p.speedPercent)>=500);
        const int eExpected=e<-70?-70:e>0?0:e;
        assert(p.extrusionPercent==eExpected);
        const int speed=100+p.speedPercent;
        const int requested=f<-95?5:f>0?100:100+f;
        assert(speed>=requested);
        assert(speed==requested || (100+eExpected)*(speed-1)<500);
    }
    for (int16_t percent=-95;percent<=0;++percent) {
        for (int32_t magnitude=0;magnitude<=32767;++magnitude) {
            float goal=regulator.factorAt(int16_t(magnitude),int8_t(percent),true);
            assert(goal>=(100+percent)/100.0f && goal<=1.0f);
            ++goals;
        }
    }
    // Every integer period in the actual reachable packing interval.
    // The retired adjustable threshold has no publication path.
    constexpr unsigned threshold=Probe::legacyPackingIntervalTicks;
    unsigned long pairs=0;unsigned maxGroup=0;
    for (unsigned period=512;period<=5000;++period) {
        unsigned expected=(threshold+period-1)/period;
        if(!expected)expected=1;
        assert(Probe::select(period)==period*expected);
        assert(Probe::stepsPerTimerCall==expected && expected<=7);
        if (maxGroup<expected)maxGroup=expected;
        ++pairs;
    }
    assert(maxGroup==7);
    for (uint32_t period:{512U,5000U,65535U,1600000U,32000000U}) {
        assert(Probe::select(period,true,false,true)==period && Probe::stepsPerTimerCall==1);
        assert(Probe::select(period,true,true,false)==period && Probe::stepsPerTimerCall==1);
        assert(Probe::select(period,false,false,false)==period && Probe::stepsPerTimerCall==1);
    }
    printf("65536 scale publications, %lu goal cases, %lu fixed fallback pack pairs; maximum group %u PASS\n",goals,pairs,maxGroup);
}
'''
with tempfile.TemporaryDirectory() as d:
    f=Path(d)/'packing.cpp';f.write_text(harness);exe=Path(d)/'packing'
    subprocess.run(['c++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-I',str(source),str(f),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
