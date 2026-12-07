"""Task0043: conditional zero-gain prime with unchanged E-owner mode.
Reuse actual physical E owner and timedStep. No Timer1, ADC or material plant.
Arguments: pinned Repetier source directory, scratch output directory.
"""
from pathlib import Path
import hashlib
import subprocess
import sys

fw = Path(sys.argv[1])
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
pins = {
    'HAL.cpp': '567920473290235fcf4aea2cbc92f12cb91b47a8',
    'Extruder.h': '99964105da71738345471e34d2c5e42058ad0b3b',
    'ExtrusionOutput.h': '5cba82402763782639e5650346aacc4126f6c80e',
    'PhysicalEClock.h': '019e23630b036222c94c7871bf7ef2d587018693',
}
for name, digest in pins.items():
    raw = (fw / name).read_bytes()
    assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest() == digest


def between(source, first, last):
    i = source.index(first)
    return source[i:source.index(last, i+len(first))]


step = between((fw / 'Extruder.h').read_text(), '    static INLINE void timedStep(', '\n    }\n')+'\n    }\n'
owner = between((fw / 'HAL.cpp').read_text(), 'namespace {\nconstexpr uint8_t advanceCompareGuard', '\n// Inline the direction path')
owner = owner.replace('Printer::blockAll', 'EFixture::Printer::blockAll').replace('Extruder::', 'EFixture::Extruder::')
code = r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <vector>
#define INLINE inline
#define _BV(bit) (1U << (bit))
constexpr uint8_t EXTRUDER_OCIE=1, OCF0A=1;
#define EXT0_STEP_PIN 0
#define EXT1_STEP_PIN 1
#define NUM_EXTRUDER 2
uint8_t EXTRUDER_TIMSK=0, EXTRUDER_OCR=0, TCNT0=0;
struct Timer0Flags { void operator=(uint8_t) {} } TIFR0;
struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };
#define private public
#include "ExtrusionOutput.h"
#undef private
#include "PhysicalEClock.h"
namespace EFixture {
struct Printer { static constexpr bool blockAll=false; };
bool heaterLeaseFailed=false;
uint64_t tick=0;
uint32_t forward=0,reverse=0;
bool direction=true;
std::vector<uint64_t> forwardAt;
struct HAL {
    template<int Pin> static void stepWithCount(volatile int16_t& pending,int16_t remaining) {
        assert(Pin==1);
        assert(int(pending)-remaining==(direction?1:-1));
        if(direction) {++forward;forwardAt.push_back(tick);} else ++reverse;
        pending=remaining;
    }
};
struct Extruder { static Extruder* current; uint8_t id=1;
    static void setDirection(uint8_t dir) { direction=dir!=0; }
'''+step+r'''
};
Extruder tool;
Extruder* Extruder::current=&tool;
}
using EFixture::heaterLeaseFailed;
'''+owner+r'''

struct Fixture {
    ExtrusionOutput output;
    int64_t admitted=0;
    explicit Fixture(bool enabled) {
        EFixture::tick=0;EFixture::forward=EFixture::reverse=0;
        EFixture::direction=true;EFixture::forwardAt.clear();
        EXTRUDER_TIMSK=EXTRUDER_OCR=TCNT0=0;
        output.setStepInterval(PhysicalEClock::prepareInterval(25,280));
        output.setAdvanceEnabled(enabled);
    }
    void balance() const {
        assert(int64_t(EFixture::forward)-EFixture::reverse==admitted+output.leadSteps_-output.pendingSteps());
    }
    void elapse(uint64_t until) {
        assert(until>=EFixture::tick);
        while(EFixture::tick<until) {
            ++EFixture::tick;TCNT0=uint8_t(EFixture::tick);
            if((EXTRUDER_TIMSK&_BV(EXTRUDER_OCIE))&&TCNT0==EXTRUDER_OCR) {
                output.serviceTimerCompare();balance();
            }
        }
    }
    void wait(uint32_t ticks) {elapse(EFixture::tick+ticks);}
    void add(int16_t steps) {
        assert(output.canAcceptBaseSteps(steps>0,uint8_t(steps>0?steps:-steps)));
        output.addSteps(steps);admitted+=steps;balance();
    }
    void drain() {
        output.drain();balance();wait(4000);
        assert(!output.pendingSteps()&&!output.leadSteps_);
        assert(!(EXTRUDER_TIMSK&_BV(EXTRUDER_OCIE)));
        assert(output.drain());output.cancelDrain();balance();
    }
    void prehistory(unsigned kind) {
        if(kind==1||kind==2) {add(kind==1?2:-2);wait(4000);drain();}
        if(kind==3) {
            // Old lead is released before a new zero-gain prime.
            output.setLeadSteps(6);balance();wait(4000);drain();
            assert(admitted==0&&EFixture::forward==6&&EFixture::reverse==6);
        }
    }
};
struct Trace {std::vector<uint64_t> pulses;unsigned firstDelay;};
Trace line(bool enabled,unsigned kind,unsigned period) {
    Fixture f(enabled);f.prehistory(kind);
    const auto origin=EFixture::tick;
    const auto first=EFixture::forwardAt.size();
    const auto reverse=EFixture::reverse;
    constexpr uint64_t duration=750000; // three seconds at 250kHz
    unsigned n=0;
    for(uint64_t at=period;at<duration;at+=period) {
        f.elapse(origin+at);f.add(1);++n;
        assert(!f.output.leadSteps_);
    }
    f.elapse(origin+duration);f.drain();
    assert(EFixture::reverse==reverse&&EFixture::forwardAt.size()-first==n);
    Trace result{};
    for(size_t i=first;i<EFixture::forwardAt.size();++i)
        result.pulses.push_back(EFixture::forwardAt[i]-origin);
    result.firstDelay=unsigned(result.pulses.front()-period);
    return result;
}
unsigned count(const Trace& t,uint64_t a,uint64_t b) {
    return unsigned(std::upper_bound(t.pulses.begin(),t.pulses.end(),b)-
                    std::upper_bound(t.pulses.begin(),t.pulses.end(),a));
}
void compare(unsigned kind,unsigned period) {
    const auto a=line(false,kind,period),b=line(true,kind,period);
    assert(a.pulses.size()==b.pulses.size());
    unsigned windows=0,different=0,maxDelta=0,strictA=0,strictB=0;
    for(unsigned phase=0;phase<125;++phase) {
        for(uint64_t t=62500+uint64_t(phase)*250;t+31250<=750000;t+=31250) {
            const unsigned na=count(a,t,t+31250),nb=count(b,t,t+31250);
            const unsigned delta=na>nb?na-nb:nb-na;
            ++windows;different+=delta!=0;maxDelta=std::max(maxDelta,delta);
            const unsigned low=(period==1190?675:1350),high=(period==1190?825:1650);
            strictA+=uint64_t(na)*250000000ULL>=uint64_t(31250)*280*low&&uint64_t(na)*250000000ULL<=uint64_t(31250)*280*high;
            strictB+=uint64_t(nb)*250000000ULL>=uint64_t(31250)*280*low&&uint64_t(nb)*250000000ULL<=uint64_t(31250)*280*high;
        }
    }
    assert(windows&&maxDelta<=1&&strictA==windows&&strictB==windows);
    std::printf("zero-gain writer: history=%u period=%u pulses=%zu firstDelayOff=%u firstDelayOn=%u windows=%u differing=%u maxDelta=%u allInBand=%u/%u PASS\n",
        kind,period,a.pulses.size(),a.firstDelay,b.firstDelay,windows,different,maxDelta,strictA,strictB);
}
int main() {
    // Negative control: zero lead does not imply true A0 mode. A single
    // reversed nominal step can be held by the enabled writer until drain.
    for(bool enabled:{false,true}) {
        Fixture f(enabled);f.prehistory(2);
        const auto n=EFixture::forward;
        f.add(1);f.wait(2000);
        assert(f.output.pendingSteps()==(enabled?1:0));
        assert(EFixture::forward-n==unsigned(!enabled));
        f.drain();assert(EFixture::forward-n==1);
    }
    std::puts("zero-gain negative: enabled writer holds isolated reversal; drain delivers it PASS");
    for(unsigned kind=0;kind<4;++kind)for(unsigned period:{1190U,595U})compare(kind,period);
}
'''
(out / 'zero-gain.cpp').write_text(code)
subprocess.run(['g++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined',
                '-fno-sanitize-recover=all','-I',str(fw),str(out/'zero-gain.cpp'),
                '-o',str(out/'zero-gain')], check=True)
subprocess.run([str(out/'zero-gain')],check=True)
