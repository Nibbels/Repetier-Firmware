// Research only: the existing SenseOffset commit with a proposed sticky
// single-reader fence. Context invalidations are supplied by this fixture.
#include <cassert>
#include <cstdint>
#include <cstdio>

static bool interruptsEnabled=true;
static unsigned injectAt=0;
static void (*inject)()=nullptr;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock() {
        if(previous && injectAt && --injectAt==0) {
            interruptsEnabled=false;
            const auto fn=inject;inject=nullptr;assert(fn);fn();
        }
        interruptsEnabled=false;
    }
    ~InterruptProtectedBlock(){interruptsEnabled=previous;}
};
#define INLINE inline
#define _BV(n) (1U << (n))
static uint8_t EXTRUDER_TIMSK=0;
constexpr uint8_t EXTRUDER_OCIE=1;
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#include "SenseOffsetControl.h"
#include "ZOffset.h"
#include "PrintPause.h"
#include "PrintJob.h"
#include "StartLine.h"
#include "ExtrusionOutput.h"
void ExtrusionOutput::startTimer(int16_t pending,uint8_t mask) {
    if(pending)EXTRUDER_TIMSK=mask|_BV(EXTRUDER_OCIE);
}
void ExtrusionOutput::stopTimer(){EXTRUDER_TIMSK=0;}
constexpr uint8_t Z_AXIS=2;
struct Com { static constexpr int tSenseOffsetDisabled=0; static void printFLN(int) {} };
static bool isAnyScanRunning(){return false;}
namespace Printer {
SenseOffsetControl senseOffsetControl(300);
ZOffset zOffset;
PrintPause pause;
PrintJob printJob;
StartLine startLine;
ExtrusionOutput extrusionOutput;
bool blockAll=false;
struct { bool enabled=true; int32_t nominal=256; bool compensationEnabled() const{return enabled;}
         int32_t nominalSteps() const{return nominal;} } zMotion;
struct { int32_t fadeStartSteps() const{return 256;} } layers;
float stepsPerMm(uint8_t axis){assert(axis==Z_AXIS);return 1280.0f;}
}

#include "task0043-observation-fence.inc"
static Fence fence;
#include "commit-pause-firmware.inc"
namespace legacy {
#include "commit-original.inc"
}
namespace proposed {
#include "commit-fenced.inc"
}

// Actual PrintPause latch and endpoint limit guard are independent old
// controls. Other events show why the future observation needs its own
// continuous witness. Directed interleavings, not observed ISR reachability.
enum class Event { None, Pause, PauseCancel, Limits, LimitsABA, CmpOff, CmpABA,
                   Stop, Terminal, NewJob, EInhibitABA, MotionBreak, AdcFault };
static Event event;
static void beforeCommit() {
    using namespace Printer;
    assert(!interruptsEnabled);
    switch(event) {
    case Event::None:break;
    case Event::Pause:pause.request(PrintPause::Destination::InPlace);break;
    case Event::PauseCancel:pause.request(PrintPause::Destination::InPlace);pause.cancelLocked();break;
    case Event::Limits:senseOffsetControl.setThresholdDigits(2000);break;
    case Event::LimitsABA:senseOffsetControl.setThresholdDigits(2000);senseOffsetControl.setThresholdDigits(1000);break;
    case Event::CmpOff:zMotion.enabled=false;break;
    case Event::CmpABA:zMotion.enabled=false;zMotion.enabled=true;break;
    case Event::Stop:assert(printJob.beginStop());break;
    case Event::Terminal:assert(printJob.beginMotionEmergency());blockAll=true;break;
    case Event::NewJob:printJob.finishPrintMotion();printJob.admitPrintMotion();break;
    case Event::EInhibitABA:extrusionOutput.inhibit(ExtrusionOutput::Inhibit::Pressure);extrusionOutput.allow(ExtrusionOutput::Inhibit::Pressure);break;
    case Event::MotionBreak:case Event::AdcFault:break; // supplied observation event
    }
    if(event!=Event::None)fence.revokeLocked();
    // A next Started event cannot overwrite the outstanding block, even
    // if the invalidation restored all endpoint predicates in the meantime.
    assert(!fence.beginLocked());
}
static void reset() {
    using namespace Printer;
    assert(interruptsEnabled && !injectAt && !inject);
    zMotion.enabled=true;zMotion.nominal=256;blockAll=false;printJob=PrintJob{};printJob.admitPrintMotion();
    extrusionOutput=ExtrusionOutput{}; EXTRUDER_TIMSK=0;
    {InterruptProtectedBlock lock;pause.cancelLocked();fence.takeLocked();}
    pause.beginSenseOffsetSample();
    senseOffsetControl.resetWindow();senseOffsetControl.setThresholdDigits(1000);senseOffsetControl.setMaxMicrometers(300);
    assert(zOffset.clearSenseOffset(1280.0f)&&zOffset.setManualMicrometers(0,1280.0f));
}
static int run(bool candidate,Event e) {
    using namespace Printer;
    reset();event=e;
    auto service=candidate?proposed::serviceSenseOffset:legacy::serviceSenseOffset;
    // Keep the actual old request arithmetic identical in both branches.
    // A prequalified fresh block is a premise here, not a sensor replay.
    {InterruptProtectedBlock lock;assert(fence.beginLocked());}
    for(unsigned i=0;i<9;++i) {
        service(true,3000,pause.beginSenseOffsetSample());
        assert(!zOffset.senseMicrometers());
    }
    const auto sample=pause.beginSenseOffsetSample();
    {InterruptProtectedBlock lock;assert(fence.prepareLocked());}
    // First lock in service is limits(); second is actual final commit.
    injectAt=2;inject=beforeCommit;
    service(true,3000,sample);
    assert(!injectAt && !inject && interruptsEnabled);
    const int applied=zOffset.senseMicrometers();
    assert(applied==0 || applied==25);
    assert(zOffset.effectiveSteps()==(applied?32:0));
    if(candidate){InterruptProtectedBlock lock;assert(!fence.takeLocked());}
    return applied;
}

static unsigned lifecycleControls() {
    unsigned n=0;
    // Exhaustively place a supplied revocation in any subset of the four
    // intervals between open, prepare, repeated start attempts and take.
    // Independent expectation: a single unrevoked prepared block only.
    for(unsigned mask=0;mask<16;++mask)for(unsigned starts=0;starts<16;++starts) {
        InterruptProtectedBlock lock;Fence f;assert(f.beginLocked());
        if(mask&1)f.revokeLocked();
        if(starts&1)assert(!f.beginLocked());
        const bool prepared=f.prepareLocked();assert(prepared==!(mask&1));
        if(mask&2)f.revokeLocked();
        if(starts&2)assert(!f.beginLocked());
        if(mask&4)f.revokeLocked();
        if(starts&4)assert(!f.beginLocked());
        if(mask&8)f.revokeLocked();
        if(starts&8)assert(!f.beginLocked());
        assert(f.takeLocked()==(mask==0));
        assert(!f.takeLocked()); // old decision is single-use
        assert(f.beginLocked()&&f.prepareLocked()&&f.takeLocked());
        ++n;
    }
    return n;
}

// Actual early exits: the caller must retire a prepared decision even
// when the shipping arithmetic does not reach its final commit lock.
// This fixture does not install a new controller or retain a stale block.
static void retirementControls() {
    using namespace Printer;
    for(unsigned scenario=0;scenario<6;++scenario) {
        reset();
        if(scenario==1)senseOffsetControl.setThresholdDigits(0);
        if(scenario==2)zMotion.enabled=false;
        if(scenario==3)pause.request(PrintPause::Destination::InPlace);
        if(scenario==4)zMotion.nominal=257;
        const auto sample=pause.beginSenseOffsetSample();
        {InterruptProtectedBlock lock;assert(fence.beginLocked()&&fence.prepareLocked());}
        // No sample, zero threshold, disabled CMP, pause, outside layer,
        // or an insufficient first observation, respectively.
        proposed::serviceSenseOffset(scenario!=0,3000,sample);
        assert(!zOffset.senseMicrometers()&&!zOffset.effectiveSteps());
        {
            InterruptProtectedBlock lock;
            assert(!fence.beginLocked()); // still outstanding, not consumed
            fence.discardLocked();        // caller's unconditional retirement
            assert(!fence.takeLocked());
            assert(fence.beginLocked()&&fence.prepareLocked()&&fence.takeLocked());
        }
    }
    std::puts("Task0043 commit retirement: six actual early returns, discard and explicit rearm PASS");
}

#include "task0043-first-layer-commit.inc"

int main(){
    const unsigned controls=lifecycleControls();
    unsigned legacyFalse=0,candidateFalse=0,oldReject=0;
    for(unsigned i=0;i<=unsigned(Event::AdcFault);++i){
        const auto e=Event(i);const int a=run(false,e),b=run(true,e);
        const bool oldAllows=e!=Event::Pause&&e!=Event::PauseCancel&&e!=Event::Limits&&e!=Event::CmpOff;
        assert(bool(a)==oldAllows);assert(bool(b)==(e==Event::None));
        if(e!=Event::None){legacyFalse+=bool(a);candidateFalse+=bool(b);oldReject+=!a;}
    }
    assert(controls==256&&legacyFalse==8&&candidateFalse==0&&oldReject==4);
    std::printf("Task0043 commit fence: protocol=%u directed=13 legacyUnwitnessed=%u candidateUnwitnessed=%u oldGuards=%u PASS\n",controls,legacyFalse,candidateFalse,oldReject);
    retirementControls();
    layerCommitControls();
}
