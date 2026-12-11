"""Conditional prime Advance quantization and actual physical E-owner diagnostic.
Arguments: Repetier source directory, scratch output directory.
No actual Timer1 planner, ADC, AVR timing or material plant simulated."""
from pathlib import Path
import hashlib, subprocess, sys
fw=Path(sys.argv[1]); out=Path(sys.argv[2]); out.mkdir(parents=True,exist_ok=True)
def read(name):
    p=fw/name; raw=p.read_bytes(); print(name,hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()); return raw.decode()
def between(s,a,b):
    i=s.index(a); return s[i:s.index(b,i+len(a))]
producer=read('StartLine.cpp'); planner=read('MotionPlanner.cpp'); executor=read('StepExecutor.cpp'); read('ExtrusionPlanner.h'); read('MotionNumericDomain.h')
for name in ('HAL.cpp','Extruder.h','ExtrusionOutput.h','PhysicalEClock.h','StepExecutor.h'):
    read(name)
queue=between(producer,'void queueLines(const Settings& settings) {','\nstruct ExtrusionState')
gain=between(planner,'        const float scale = Extruder::current->advanceL * 65.536f;','\n    }\n    return true;')
lead=between(executor,'    const int16_t leadSteps = (uint32_t(speed)','\n    HAL::forbidInterrupts();')
# Keep exact gain and lead statements. Conditional plateau interval calculation
# uses full occupancy, no binding axis speed caps, XY primary and positive E.
code=r'''#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <climits>
#include <map>
#include <vector>
#include "ExtrusionPlanner.h"
constexpr uint32_t F_CPU = 16000000;
constexpr uint8_t X_AXIS=0,Y_AXIS=1,Z_AXIS=2,E_AXIS=3;
constexpr uint8_t PrimeX=1,PrimeY=2,PrimeZ=4,PrimeE=8;
constexpr uint8_t NUM_EXTRUDER=2;
constexpr int Processing=0;
namespace RMath { using std::min; }
struct Settings { uint8_t extrusion,speed,lines; float y; };
struct Extruder { float advanceL; float offsetMM[2]; static Extruder* current; } extruder[2];
Extruder* Extruder::current=&extruder[1];
struct Printer { struct {bool commandsBlocked() const { return false; }} static printJob;
struct {bool skipRequested() const { return false; }} static startLine;
static float axisLengthMm(uint8_t) { return 170; } static float axisHomingFeedrate(uint8_t) { return 20; } };
decltype(Printer::printJob) Printer::printJob;
decltype(Printer::startLine) Printer::startLine;
struct Commands {static void checkForPeriodicalActions(int) {}};
struct Move { struct {uint16_t advanceL;} stepProfile; };
bool calcGain(Move& move, int32_t eSteps, uint32_t primarySteps) {
    auto& stepProfile=move.stepProfile;
    if (!eSteps) { stepProfile.advanceL=0; return true; }
'''+gain+r'''
    return true;
}
int16_t leadAt(Move& move, uint16_t speed) {
'''+lead+r'''
    return leadSteps;
}
struct Segment { int32_t dx,dy,de; uint16_t vMax,gain; int16_t lead; double ms; };
std::vector<Segment> segments;
ExtrusionPlanner ep;
int32_t prevX=0,prevY=0;
void queuePrimeCoordinates(uint8_t axes,float x,float y,float,float e,float feedrate) {
    int32_t nx=prevX,ny=prevY;
    if (axes&PrimeX) assert(MotionNumericDomain::roundStep(x*160,nx));
    if (axes&PrimeY) assert(MotionNumericDomain::roundStep(y*160,ny));
    int32_t dx=std::abs(nx-prevX),dy=std::abs(ny-prevY);prevX=nx;prevY=ny;
    if (!(axes&PrimeE)) return;
    ExtrusionPlanner::Prepared p{}; assert(ep.prepareSteps({e,0},1.0f,280.0f,p));ep.commitPrepared(p);
    assert(dx>dy && dx>p.steps && p.steps>=0);
    const uint32_t primary=dx;
    const float xx=dx*(1.0f/160), yy=dy*(1.0f/160), ee=p.steps*(1.0f/280);
    const float distance=std::max(float(std::sqrt(xx*xx+yy*yy)),ee);
    const float timeForMove=float(F_CPU)*distance/feedrate;
    int32_t interval;assert(MotionNumericDomain::timerTicks(timeForMove/primary,interval));
    interval=std::max(interval,512);assert(interval>0 && uint32_t(interval)<=F_CPU);
    const uint16_t vMax=F_CPU/interval;Move move{};
    assert(calcGain(move,p.steps,primary));
    segments.push_back({dx,dy,p.steps,vMax,move.stepProfile.advanceL,leadAt(move,vMax),1000.0*dx/vMax});
}
'''+queue
# Rename the cold producer's tool fixture; the actual timedStep uses its own
# minimal tool binding. Keep the planner gain extraction itself unchanged.
code=code.replace('Extruder','PlannerExtruder')
step=between((fw/'Extruder.h').read_text(),'    static INLINE void timedStep(','\n    }\n')+'\n    }\n'
owner=between((fw/'HAL.cpp').read_text(),'namespace {\nconstexpr uint8_t advanceCompareGuard','\n// Inline the direction path')
errors=between((fw/'StepExecutor.h').read_text(),'    struct StepErrors {','    enum class DirectionOwner')
code+=r'''
#define INLINE inline
#define _BV(bit) (1U << (bit))
constexpr uint8_t EXTRUDER_OCIE=1, OCF0A=1;
#define EXT0_STEP_PIN 0
#define EXT1_STEP_PIN 1
// NUM_EXTRUDER was a constexpr in the cold fixture, not a preprocessor
// value. The actual extracted timedStep's #if must see the real macro.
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
uint32_t forward=0, reverse=0;
bool direction=true;
struct HAL {
    template<int Pin> static void stepWithCount(volatile int16_t& pending,int16_t remaining) {
        assert(Pin==1);
        assert(int(pending)-remaining==(direction?1:-1));
        if(direction) ++forward; else ++reverse;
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
// The production owner definitions must be in the global namespace.
'''
# The production owner uses global Printer::blockAll and Extruder::timedStep;
# qualify only those fixture bindings in the extraction, preserving function
# body behavior. No alternative E service arithmetic.
owner=owner.replace('Printer::blockAll','EFixture::Printer::blockAll').replace('Extruder::','EFixture::Extruder::')
code+=owner+'\n'+errors+r'''
struct Counts {
    uint32_t windows=0,netBand=0,strict=0,reverseWindows=0,netBandReverse=0;
    uint32_t maxReverse=0,maxLeadSpan=0,maxDebtSpan=0;
};
void measure(float advance,uint8_t feed) {
    PlannerExtruder::current->advanceL=advance;
    segments.clear();ep=ExtrusionPlanner{};ep.restoreStepRemainder(.375f);prevX=prevY=0;
    queueLines({20,feed,1,24});assert(segments.size()==400);
    ExtrusionOutput output;
    output.setStepInterval(PhysicalEClock::prepareInterval(25,280));
    output.setAdvanceEnabled(advance!=0);
    EXTRUDER_TIMSK=0;EXTRUDER_OCR=0;TCNT0=0;
    EFixture::forward=EFixture::reverse=0;EFixture::direction=true;
    uint64_t ticks=0, cpu=0,admitted=0;
    auto check=[&] {
        assert(int64_t(EFixture::forward)-EFixture::reverse==int64_t(admitted)+output.leadSteps_-output.pendingSteps_);
    };
    // Ideal Timer0 ticks, allowing compare service at exact equality.
    // Process motor demand at the nominal primary boundary only.
    auto elapse=[&](uint64_t target) {
        while(ticks<target) {
            ++ticks; TCNT0=uint8_t(ticks);
            if((EXTRUDER_TIMSK&_BV(EXTRUDER_OCIE)) && TCNT0==EXTRUDER_OCR) {
                output.serviceTimerCompare(); check();
            }
        }
    };
    Counts counts;
    uint64_t winStart=0;uint32_t winF=0,winR=0;
    int minLead=0,maxLead=0,minDebt=0,maxDebt=0;
    auto observe=[&] {
        minLead=std::min(minLead,int(output.leadSteps_));maxLead=std::max(maxLead,int(output.leadSteps_));
        minDebt=std::min(minDebt,int(output.pendingSteps_));maxDebt=std::max(maxDebt,int(output.pendingSteps_));
        if(ticks-winStart<31250) return;
        const uint64_t dt=ticks-winStart;
        const uint32_t f=EFixture::forward-winF,r=EFixture::reverse-winR;
        const int64_t n=int64_t(f)-r;
        // 250000 ticks/s, 280 E steps/mm. Illustrative rate band is F/10
        // mm/s +/-10%, i.e. F*100 um/s; 90*F..110*F.
        const bool net=dt<=50000 && n>0 && n*250000000>=int64_t(dt)*280*90*feed && n*250000000<=int64_t(dt)*280*110*feed;
        ++counts.windows; counts.netBand+=net; counts.reverseWindows+=r!=0;
        counts.netBandReverse+=net&&r;counts.strict+=net&&!r;
        counts.maxReverse=std::max(counts.maxReverse,r);
        counts.maxLeadSpan=std::max(counts.maxLeadSpan,uint32_t(maxLead-minLead));
        counts.maxDebtSpan=std::max(counts.maxDebtSpan,uint32_t(maxDebt-minDebt));
        winStart=ticks;winF=EFixture::forward;winR=EFixture::reverse;
        minLead=maxLead=output.leadSteps_;minDebt=maxDebt=output.pendingSteps_;
    };
    // The full constant-speed model includes initial acquisition and end
    // effects; it is not a continuous cruise claim for the actual printer.
    for(const auto& s:segments) {
        output.setLeadSteps(s.lead);check();
        StepErrors errors{};errors.start(s.dx);
        const uint32_t dt=F_CPU/s.vMax+unsigned(F_CPU%s.vMax!=0);
        const uint64_t before=admitted;
        for(int32_t slot=0;slot<s.dx;++slot) {
            cpu+=dt;elapse(cpu/64);
            if(errors.advanceQueued(E_AXIS,s.de,s.dx)) {
                assert(output.canAcceptBaseSteps(true,1));
                output.addSteps(1);++admitted;check();
            }
            observe();
        }
        assert(admitted-before==uint64_t(s.de));
    }
    assert(admitted==2968);
    uint32_t lineF=EFixture::forward,lineR=EFixture::reverse;
    const int lineDebt=output.pendingSteps_,lineLead=output.leadSteps_;
    output.drain();check();
    elapse(ticks+250000);check();assert(!output.pendingSteps()&&!output.leadSteps_);
    assert(int(EFixture::forward)-int(EFixture::reverse)==2968);
    printf("ideal physical E: F=%u A=%.0f windows=%u netBand=%u strict=%u reverseWindows=%u netBandReverse=%u maxReverse=%u sampledLeadSpan=%u sampledDebtSpan=%u lineF=%u lineR=%u lineLead=%d lineDebt=%d totalF=%u totalR=%u PASS\n",unsigned(feed),advance,counts.windows,counts.netBand,counts.strict,counts.reverseWindows,counts.netBandReverse,counts.maxReverse,counts.maxLeadSpan,counts.maxDebtSpan,lineF,lineR,lineLead,lineDebt,EFixture::forward,EFixture::reverse);
    if(advance==0) assert(!lineR && counts.netBand && counts.netBand==counts.strict);
}
int main() {
    PlannerExtruder::current->offsetMM[0]=34;
    for(uint8_t f : {uint8_t(5),uint8_t(15),uint8_t(50)}) for(float a : {0.0f,35.0f,100.0f,250.0f}) measure(a,f);
}
'''

(out/'reverse_probe.cpp').write_text(code)
subprocess.run(['g++','-std=c++11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all','-I',str(fw),str(out/'reverse_probe.cpp'),'-o',str(out/'reverse_probe')],check=True)
subprocess.run([str(out/'reverse_probe')],check=True)
