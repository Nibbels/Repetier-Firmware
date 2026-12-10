// Actual job/idle/home/prime admission owners. Physical homing, wait and
// presentation outcomes and recognition result are supplied. No host job ID.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#define PSTR(x) x
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){unprotect();}
    void unprotect(){interruptsEnabled=previous;}
};
#include "SenseOffsetControl.h"
#include "PrintJob.h"
#include "StartLine.h"
#include "IdleStatus.h"
#include "idle.inc"
struct GCode {
    unsigned mask=0;bool recognition=true,valid=true;
    bool hasX()const{return mask&1;}bool hasY()const{return mask&2;}
    bool hasZ()const{return mask&4;}bool hasE()const{return mask&8;}
    bool hasNoXYZ()const{return !(mask&7);}
};
static uint32_t clockNow=1000;
using millis_t=uint32_t;
static bool homeBoundary=false,homeOK=true,homeAllowed=true;
static bool scanning=false,heatingDenied=false,panelJog=false,tuning=false,calibrated=true;
static bool queued=false,direct=false,moving=false,debt=false,rxPending=false,deferred=false;
static bool waitOK=true,completionWait=false,admitAfter=true,pauseAfter=false;
static unsigned cutInWait=0,homes=0,cmpEnables=0,eResets=0,primes=0,commits=0;
static unsigned presentations=0,heatCuts=0,waits=0,readyMessages=0;
static int16_t presentationSelection=2400;
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
PrintJob printJob;
StartLine startLine;
IdleStatus idleStatus;
bool blockAll=false;
struct Pause {
    bool paused=false;
    bool isPaused()const{return paused;}
    bool blocksCalibration()const{return paused;}
    void cancel(){assert(interruptsEnabled);paused=false;}
} pause;
struct ZMotion {bool compensationEnabled()const{return true;}} zMotion;
bool areAxisHomed(){return true;}
bool heatingInhibited(){return heatingDenied||printJob.emergencyLocked();}
bool panelJogActive(){return panelJog;}
void admitPrintMotion();void stopPrint();void finishPrintStop();
void homeAxesAndEnableCompensation(bool,bool,bool);
bool homeAxis(bool x,bool y,bool z){assert(x||y||z);++homes;return homeOK&&!blockAll&&!printJob.commandsBlocked();}
void setEPositionMM(int v){assert(!v);++eResets;}
void enableCMPnow(){++cmpEnables;}
void stopForThermalFault(){assert(false);}
struct ExtrusionOutput {
    enum class Inhibit {PrintStop};
    bool inhibited=false;
    bool blocked()const{return inhibited;}
    bool drain(){assert(!interruptsEnabled);return !debt;}
    void inhibit(Inhibit){assert(!interruptsEnabled);inhibited=true;}
    void allow(Inhibit){assert(!interruptsEnabled&&inhibited);inhibited=false;}
} extrusionOutput;
}
using namespace Printer;
using Printer::ExtrusionOutput;
static bool isHomingAllowed(){return homeAllowed&&!scanning;}
static bool isAnyScanRunning(){return scanning;}
static bool isAnyTempsensorDefect(){return false;}
static bool bedCalibrationReady(){return true;}
static void discardScans(){}
static void showIdle(){++readyMessages;}
static int ui_text_output_object=0,ui_text_operation_denied=0;
static void showError(int,int){}
struct Com {static void printFLN(const char*){}};
struct PrintLine {
    static bool hasLines(){return queued;}
    static bool directMoveActive(){return direct;}
    static void stopDirectMove(){assert(!interruptsEnabled);direct=false;}
    static void discardQueuedMoves(){assert(!interruptsEnabled);queued=false;}
};
namespace StepExecutor {bool queuedMotionMoving(){return moving;}}
struct Extruder {
    static bool allHeatersCalibrated(){return calibrated;}
    static void setHeatedBedTemperature(int){}
    static void setTemperatureForAllExtruders(int){}
};
namespace TemperatureController {bool autotuneActive(){return tuning;}}
namespace HAL {uint32_t timeInMilliseconds(){return clockNow;}void revokeAllHeaters(){assert(interruptsEnabled);++heatCuts;}}
namespace GCodeInput {void readFromSerial(){}bool peekCurrentCommand(){return rxPending;}bool dispatchDeferred(){return deferred;}}
static void eq(int16_t p){
    const auto a=senseOffsetControl.limits(),saved=senseOffsetControl.storedLimits();
    assert(a.thresholdDigits==p&&saved.thresholdDigits==2400&&a.maxMicrometers==180&&saved.maxMicrometers==180);
}
namespace Commands {
enum class MotionWait {QueueAndZ,AllOutputs};enum class PauseWait {Resume};
bool waitForMotion(MotionWait w,PauseWait){
    assert(interruptsEnabled);
    if(w==MotionWait::AllOutputs){
        assert(completionWait&&printJob.finishing());++waits;
        eq(1600); // preserve selected P during the admitted print tail
        heatingDenied=!admitAfter;pause.paused=pauseAfter;
        if(cutInWait==1)stopPrint();
        if(cutInWait==2){InterruptProtectedBlock lock;assert(printJob.beginDiagnosticStorageEmergency());}
    }
    return waitOK;
}
}
static void retractForPresentation(){assert(printJob.presenting());eq(presentationSelection);}
void PrintJob::presentObject(bool){assert(presenting());eq(presentationSelection);++presentations;leaveCompletion();}
#include "admission.inc"
#include "home.inc"
#include "g28.inc"
#include "job.inc"
#include "stop.inc"
#include "prime-entry.inc"
static void visitStandby(uint32_t uTime){
#include "standby.inc"
}
void StartLine::runPrepared(GCode& c){
    // Real entry owner reached; the numerical and physical exit are premises.
    ++primes;assert(printJob.isPrinting()&&!printJob.commandsBlocked());
    if(c.recognition&&senseOffsetControl.beginPreset()){
        assert(senseOffsetControl.preparePreset());
        InterruptProtectedBlock lock;
        if(senseOffsetControl.finishPresetLocked(c.valid,1500))++commits;
    }
}
static void prime(bool enabled=true,bool valid=true){GCode c;c.recognition=enabled;c.valid=valid;startLine.run(c);}
static void reset(bool wrap=false){
    assert(interruptsEnabled&&!startLine.active());printJob=PrintJob{};idleStatus.cancel();pause=Printer::Pause{};extrusionOutput=ExtrusionOutput{};
    clockNow=wrap?UINT32_MAX-900:1000;
    homeBoundary=false;homeOK=homeAllowed=waitOK=admitAfter=calibrated=true;
    scanning=heatingDenied=panelJog=tuning=queued=direct=moving=debt=rxPending=deferred=blockAll=completionWait=pauseAfter=false;
    cutInWait=homes=cmpEnables=eResets=primes=commits=presentations=heatCuts=waits=readyMessages=0;
    presentationSelection=2400;
    senseOffsetControl.publishStoredLimits(2400,180);senseOffsetControl.resetSelection();
    {InterruptProtectedBlock lock;assert(!senseOffsetControl.finishPresetLocked(false,0));}
    eq(2400);prime();assert(primes==1&&commits==1);eq(1500);
    senseOffsetControl.setThresholdDigits(1600);eq(1600);
}
static void gap(bool resume=true){
    idleStatus.schedule(clockNow);visitStandby(clockNow+500);assert(printJob.isPrinting());
    clockNow+=501;visitStandby(clockNow);assert(printJob.isIdle());
    eq(1600);if(resume){prime();eq(1600);assert(commits==1);}
}
static void homesAndGaps(){
    unsigned cases=0,homeResets=0;
    for(bool useHome:{false,true})for(unsigned gaps:{0U,1U,4U})for(unsigned mask=0;mask<16;++mask)
    for(bool allowed:{false,true})for(bool success:{false,true}){
        reset();homeBoundary=useHome;
        for(unsigned n=0;n<gaps;++n)gap();
        homeAllowed=allowed;homeOK=success;
        const bool axes=mask==0||bool(mask&7);
#ifdef TASK0043_SELECTED_JOB_BOUNDARY
        // Full, partial, denied and failed G28 all preserve the selection.
        // Geometry/physical learning invalidation is a separate owner.
        const bool resetP=false;
#else
        const bool full=mask==0||(mask&7)==7;
        const bool resetP=useHome&&allowed&&success&&full;
#endif
        GCode command;command.mask=mask;homeAxes(&command);
        assert(homes==unsigned(allowed&&axes)&&cmpEnables==unsigned(allowed&&axes&&success));
        assert(eResets==unsigned(allowed&&bool(mask&8)));
        eq(resetP?2400:1600);
        prime();assert(commits==1+unsigned(resetP));eq(resetP?1500:1600);
        assert(printJob.isPrinting());++cases;homeResets+=resetP;
    }
#ifdef TASK0043_SELECTED_JOB_BOUNDARY
    assert(cases==384&&!homeResets);
    std::printf("Task0043 selected job/home callers: %u G28/idle cases, wrapper preserves selection and one-shot PASS\n",cases);
#else
    assert(cases==384&&homeResets==9);
    std::printf("Task0043 actual job/home boundary: %u G28/idle cases, %u full-home rearm comparisons PASS\n",cases,homeResets);
#endif
}
static void completions(){
    unsigned cases=0,ended=0;
    for(bool idle:{false,true})for(bool entry:{false,true})for(bool waited:{false,true})
    for(bool after:{false,true})for(bool paused:{false,true})for(unsigned cut=0;cut<3;++cut){
        reset();if(idle)gap(false);
        heatingDenied=!entry;waitOK=waited;admitAfter=after;pauseAfter=paused;cutInWait=cut;completionWait=true;
        const bool stop=entry&&cut==1;
        const bool terminal=entry&&cut==2;
        const bool presented=entry&&waited&&after&&!paused&&!cut;
        printJob.finishAndPresent();
        assert(waits==unsigned(entry)&&presentations==unsigned(presented)&&heatCuts==unsigned(stop));
        assert(printJob.emergencyLocked()==terminal);
        eq(stop||presented?2400:1600);
        if(stop||terminal){const auto n=primes;prime();assert(primes==n&&commits==1);}
        else{
            heatingDenied=pause.paused=false;waitOK=true;completionWait=false;
            prime();eq(presented?1500:1600);assert(commits==1+unsigned(presented));
        }
        ++cases;ended+=stop||presented;
    }
    assert(cases==96&&ended==18);
    std::printf("Task0043 actual completion boundary: %u tail/admission/Stop/terminal cases, %u explicit resets PASS\n",cases,ended);
}
static void stops(){
    unsigned cases=0;
    for(bool wrap:{false,true})for(bool delayed:{false,true})for(bool idle:{false,true}){
        reset(wrap);if(idle)gap(false);
        moving=debt=queued=delayed;stopPrint();
        if(idle){assert(printJob.isIdle()&&!heatCuts);eq(1600);++cases;continue;}
        assert(printJob.commandsBlocked()&&heatCuts==1);eq(2400);
        const auto n=primes;prime();assert(primes==n&&commits==1);
        if(delayed){assert(printJob.stopBraking());printJob.service(clockNow);assert(printJob.stopBraking());
            moving=false;printJob.service(clockNow);assert(printJob.stopBraking());debt=false;printJob.service(clockNow);}
        assert(!printJob.stopBraking()&&extrusionOutput.blocked()&&!queued);
        printJob.service(clockNow+2000);printJob.servicePendingOutput(clockNow+2000);assert(printJob.commandsBlocked());
        printJob.service(clockNow+2001);printJob.servicePendingOutput(clockNow+3001);assert(printJob.commandsBlocked());
        printJob.servicePendingOutput(clockNow+3002);assert(printJob.isIdle()&&presentations==1&&!extrusionOutput.blocked());
        prime();assert(primes==n+1&&commits==2);eq(1500);++cases;
    }
    assert(cases==8);
    std::printf("Task0043 actual Stop boundary: %u drain/outer-release/idle/wrap cases PASS\n",cases);
}
static void panel(){
    unsigned cases=0;
    for(bool busy:{false,true})for(bool pending:{false,true})for(bool ready:{false,true}){
        reset();gap(false);rxPending=pending;queued=busy;waitOK=ready;completionWait=true;
#ifdef TASK0043_SELECTED_JOB_BOUNDARY
        // The actual panel owner accepts Idle only. Pure object output is
        // not an explicit print-end notification, even when it succeeds.
        presentationSelection=1600;
#endif
        const bool admitted=!busy&&!pending;
        assert(printJob.requestPresentation()==admitted);eq(1600);
        printJob.servicePendingOutput(clockNow);
        const bool presented=admitted&&ready;
        assert(printJob.isIdle()&&presentations==unsigned(presented));
#ifdef TASK0043_SELECTED_JOB_BOUNDARY
        eq(1600);
        queued=rxPending=false;waitOK=true;completionWait=false;
        prime();assert(commits==1);eq(1600); // successful output cannot rearm
#else
        eq(presented?2400:1600);
#endif
        ++cases;
    }
    assert(cases==8);
#ifdef TASK0043_SELECTED_JOB_BOUNDARY
    std::printf("Task0043 selected idle panel: %u owner/queue/wait cases, P and consumed recognition preserved PASS\n",cases);
#else
    std::printf("Task0043 actual panel presentation: %u idle owner/queue/wait cases PASS\n",cases);
#endif
}
int main(){homesAndGaps();completions();stops();panel();}

