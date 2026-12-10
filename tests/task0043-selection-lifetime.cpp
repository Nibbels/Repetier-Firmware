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
struct ZMotion { bool compensationEnabled() const{return true;} } zMotion;
void admitPrintMotion();
void enableSenseOffsetnow();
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
#include "activate.inc"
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
    senseOffsetControl.publishStoredLimits(p,s);
    senseOffsetControl.setAutoStart(true);
#ifdef OVERLAY_CANDIDATE
    senseOffsetControl.clearSelectionAtBoundary();
#else
    senseOffsetControl.setThresholdDigits(p);senseOffsetControl.setMaxMicrometers(s);
#endif
}
static void idleGaps(){
    unsigned cases=0, idle=0, lost=0;
    for(uint32_t origin:{0UL,0xffffff00UL})
    for(unsigned gap:{0U,500U,501U,5000U})
    for(bool priming:{false,true})for(bool paused:{false,true})
    for(bool queued:{false,true})for(bool directMove:{false,true}){
        reset();clockNow=origin;admitPrintMotion();assert(printJob.isPrinting());
        // A successful automatic or manual job-local setting is supplied.
        senseOffsetControl.setThresholdDigits(1500);senseOffsetControl.setMaxMicrometers(90);
        startLine.on=priming;pause.on=paused;queue.n=queued;direct=directMove;
        scheduleAfterMove();visitStandby(origin+gap);
        const bool expectedIdle=gap>500&&!priming&&!paused&&!queued&&!directMove;
        assert(printJob.isIdle()==expectedIdle&&readyMessages==unsigned(expectedIdle));
        idle+=expectedIdle;
        // Same host job resumes, not a second print. No explicit end/start.
        admitPrintMotion();assert(printJob.isPrinting());
        const auto actual=senseOffsetControl.limits();
        lost+=actual.thresholdDigits!=1500||actual.maxMicrometers!=90;
#ifdef OVERLAY_CANDIDATE
        eq(1500,90);
#else
        eq(expectedIdle?1000:1500,expectedIdle?180:90);
#endif
        ++cases;
    }
#ifdef OVERLAY_CANDIDATE
    assert(!lost);
#else
    assert(lost==idle&&lost>0);
#endif
    std::printf("Task0043 actual idle gaps: cases=%u idleTransitions=%u lostJobSelection=%u PASS\n",cases,idle,lost);
}
static void blockedIdle(){
    for(bool terminal:{false,true}){
        reset();clockNow=100;admitPrintMotion();scheduleAfterMove();
        senseOffsetControl.setThresholdDigits(1500);senseOffsetControl.setMaxMicrometers(90);
        if(terminal)assert(printJob.beginMotionEmergency());else blockAll=true;
        visitStandby(601);assert(!readyMessages);eq(1500,90);
        if(terminal)assert(printJob.emergencyLocked());else assert(printJob.isPrinting());
    }
    std::puts("Task0043 idle terminal/block guards: two supplied states PASS");
}
#ifdef OVERLAY_CANDIDATE
static void explicitBoundaries(){
    unsigned cases=0;
    for(int16_t p:{0,1,1000,10999,11000})for(int16_t s:{1,180,300})
    for(bool setP:{false,true})for(bool setS:{false,true}){
        reset(p,s);eq(p,s);
        // Explicit prestart edit after a supplied verified start boundary.
        if(setP)senseOffsetControl.setThresholdDigits(0);
        if(setS)senseOffsetControl.setMaxMicrometers(55);
        eq(setP?0:p,setS?55:s);
        // Persisted settings publication updates unoverridden fields only.
        senseOffsetControl.publishStoredLimits(2400,200);
        eq(setP?0:2400,setS?55:200);
        admitPrintMotion();eq(setP?0:2400,setS?55:200);
        // A valid automatic result, followed by user correction, is supplied.
        senseOffsetControl.setThresholdDigits(1500);
        senseOffsetControl.setThresholdDigits(1600);eq(1600,setS?55:200);
        assert(printJob.beginCompletion()&&printJob.isPrinting());eq(1600,setS?55:200);
        assert(printJob.beginPresentation());
        // Boundary notification is supplied by this fixture, not shipping.
        senseOffsetControl.clearSelectionAtBoundary();eq(2400,200);
        printJob.leaveCompletion();admitPrintMotion();eq(2400,200);
        assert(printJob.beginStop());senseOffsetControl.clearSelectionAtBoundary();eq(2400,200);
        ++cases;
    }
    std::printf("Task0043 detached overlay: %u default/mask cases, prestart edits, manual override and supplied explicit boundaries PASS\n",cases);
}
#endif
int main(){idleGaps();blockedIdle();
#ifdef OVERLAY_CANDIDATE
    explicitBoundaries();
#endif
}
