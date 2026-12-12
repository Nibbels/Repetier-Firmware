#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };
#include "SenseOffsetControl.h"
#include "PrintJob.h"
#include "IdleStatus.h"
#include "idle.inc"

static uint32_t clockNow=0;
static bool scanning=false, direct=false;
static unsigned readyMessages=0;
namespace HAL { uint32_t timeInMilliseconds(){return clockNow;} }
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
PrintJob printJob;
IdleStatus idleStatus;
bool blockAll=false;
struct Pause { bool on=false; bool isPaused() const{return on;} } pause;
struct Prime { bool on=false; bool active() const{return on;} } startLine;
struct Minimum {unsigned selections=0;void beginSelection(){++selections;}} senseOffsetMinimum;
struct Offset {int32_t effectiveSteps()const{return 0;}} zOffset;
void admitPrintMotion();
void beginSenseOffsetSelection();
}
struct Queue {unsigned n=0;unsigned count()const{return n;}} queue;
struct PrintLine {
    static bool hasLines(){return queue.n!=0;}
    static bool directMoveActive(){return direct;}
};
static int nominalFeedrate_=5;
static bool isAnyScanRunning(){return scanning;}
static void showIdle(){++readyMessages;}
static void scheduleAfterMove(){
#include "finish.inc"
}
static void visitStandby(uint32_t uTime){
#include "standby.inc"
}
#include "selection.inc"
#include "admission.inc"
using namespace Printer;
static void eq(int16_t p,int16_t s){
    const auto pair=senseOffsetControl.limits();
    assert(pair.thresholdDigits==p&&pair.maxMicrometers==s);
    assert(senseOffsetControl.limitsMatch(pair));
}
static void reset(int16_t p=1000,int16_t s=180){
    printJob=PrintJob{};idleStatus.cancel();queue.n=0;readyMessages=0;
    pause.on=startLine.on=scanning=direct=blockAll=false;
    assert(senseOffsetControl.publishStoredLimits(p,s));
    beginSenseOffsetSelection();senseOffsetMinimum.selections=0;
}
static void idleGaps(){
    unsigned cases=0, idle=0, lost=0;
    for(uint32_t origin:{0UL,0xffffff00UL})
    for(unsigned gap:{0U,500U,501U,5000U})
    for(bool priming:{false,true})for(bool paused:{false,true})
    for(bool queued:{false,true})for(bool directMove:{false,true}){
        reset();clockNow=origin;admitPrintMotion();assert(printJob.isPrinting());
        // Live P and a successful saved-cap publication are supplied.
        assert(senseOffsetControl.setThresholdDigits(1500));
        assert(senseOffsetControl.publishStoredLimits(1000,90));
        startLine.on=priming;pause.on=paused;queue.n=queued;direct=directMove;
        scheduleAfterMove();visitStandby(origin+gap);
        const bool expectedIdle=gap>500&&!priming&&!paused&&!queued&&!directMove;
        assert(printJob.isIdle()==expectedIdle&&readyMessages==unsigned(expectedIdle));
        idle+=expectedIdle;
        // Same host job resumes, not a second print. No explicit end/start.
        admitPrintMotion();assert(printJob.isPrinting());
        const auto actual=senseOffsetControl.limits();
        lost+=actual.thresholdDigits!=1500||actual.maxMicrometers!=90;
        eq(1500,90);
        assert(!senseOffsetMinimum.selections);
        ++cases;
    }
    assert(!lost);
    assert(cases==128&&idle==4);
    std::printf("Task0043 actual idle gaps: cases=%u idleTransitions=%u lostJobSelection=%u PASS\n",cases,idle,lost);
}
static void blockedIdle(){
    for(bool terminal:{false,true}){
        reset();clockNow=100;admitPrintMotion();scheduleAfterMove();
        assert(senseOffsetControl.setThresholdDigits(1500));
        assert(senseOffsetControl.publishStoredLimits(1000,90));
        if(terminal)assert(printJob.beginMotionEmergency());else blockAll=true;
        visitStandby(601);assert(!readyMessages);eq(1500,90);
        if(terminal)assert(printJob.emergencyLocked());else assert(printJob.isPrinting());
    }
    std::puts("Task0043 idle terminal/block guards: two supplied states PASS");
}
static void explicitBoundaries(){
    unsigned cases=0;
    for(int16_t p:{500,7500,1000,10999,11000})for(int16_t s:{1,180,300})
    for(bool setP:{false,true})for(bool setS:{false,true}){
        reset(p,s);eq(p,s);
        // Explicit prestart edit after a supplied verified start boundary.
        if(setP)assert(senseOffsetControl.setThresholdDigits(500));
        if(setS)assert(senseOffsetControl.publishStoredLimits(p,55));
        eq(setP?500:p,setS?55:s);
        // Only P has a volatile override. Every saved cap publication is
        // immediately shared by the live selection, including after edits.
        assert(senseOffsetControl.publishStoredLimits(2400,200));
        eq(setP?500:2400,200);
        admitPrintMotion();eq(setP?500:2400,200);
        // A later pair of manual edits stays local through the print tail.
        senseOffsetControl.setThresholdDigits(1500);
        senseOffsetControl.setThresholdDigits(1600);eq(1600,200);
        assert(printJob.beginCompletion()&&printJob.isPrinting());eq(1600,200);
        assert(printJob.beginPresentation());
        // Call the actual grouped boundary helper. Its caller admissions
        // are independently exercised by job-boundary/epoch-owners.
        beginSenseOffsetSelection();eq(2400,200);
        printJob.leaveCompletion();admitPrintMotion();eq(2400,200);
        assert(printJob.beginStop());beginSenseOffsetSelection();eq(2400,200);
        assert(senseOffsetMinimum.selections==2);
        ++cases;
    }
    assert(cases==60);
    std::printf("Task0043 installed selection: %u default/edit cases, shared cap, prestart P and explicit boundary helper PASS\n",cases);
}
int main(){idleGaps();blockedIdle();explicitBoundaries();}
