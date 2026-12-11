// Actual owner admission/retirement fragments with supplied physical outcomes.
// Actual selection boundaries are distinct from reference loss and Idle.
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#define INLINE inline
#define PSTR(x) x
#define NUM_EXTRUDER 2
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#define Z_ENDSTOP_DRIVE_OVER 0.5f
#define Z_MIN_PIN 1
#define Z_MAX_PIN 2
#define Z_DIR_PIN 3
#define Z_STEP_PIN 4
#define INVERT_Z_DIR false
#define LOW 0
#define DEVICE_TYPE_RF1000 1
#define DEVICE_TYPE_RF2000 2
#define DEVICE_TYPE_RF2000v2 3
#define MOTHERBOARD DEVICE_TYPE_RF1000
namespace Gpio {
template<unsigned PinNumber> struct Pin {
    static int read(){return 1;}
    static void write(bool){}
    static void low(){}
    static void high(){}
};
}
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){unprotect();}
    void unprotect(){interruptsEnabled=previous;}
};
#include "SenseOffsetControl.h"
#include "ZOffset.h"
#include "ZMotion.h"
#include "XYMotion.h"
#include "IdleStatus.h"
#include "idle.inc"
#include "PrintLayers.h"
#define private public
#include "PrintJob.h"
#undef private
#include "QueueTask.h"
constexpr uint8_t X_AXIS=0,Y_AXIS=1,Z_AXIS=2,E_AXIS=3;
#include "flags.inc"
constexpr int32_t oneMM=1280;
using std::signbit;
class MoveQueue;
static bool direct=false;
struct PrintLine {
    uint8_t joinFlags=0,flags=0,dir=0,primaryAxis=X_AXIS;
    int32_t delta[4]{},stepsRemaining=0;
    QueueTask task=QueueTask::None;
    QueueTask queueTaskId()const{return task;}
    bool isWarmUp()const{return flags&FLAG_WARMUP;}
    void setAxisSteps(uint8_t,int32_t);
    static bool directMoveActive(){return direct;}
    static void stopDirectMove(){direct=false;}
#include "axis.inc"
};
#include "axis-set.inc"
static void recordFlow(PrintLine& move,float eSteps){
#include "flow.inc"
}
#include "SenseOffsetMinimum.h"
static PrintLine oldSlot;
static unsigned retirements=0,cmpWaits=0,stops=0,presentations=0,waits=0,heatCuts=0;
static bool waitOK=true,allowed=true,allowedAfter=true,pauseAfter=false,stopInWait=false;
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
FirstModelLayer senseOffsetMinimum;
ZOffset zOffset;
ZMotion zMotion{1280};
XYMotion xyMotion;
PrintLayers layers{1280};
PrintJob printJob;
struct ExtrusionCompensation {void publishRatio(float ratio){assert(!ratio);}} extrusionCompensation;
IdleStatus idleStatus;
bool blockAll=false;
struct Pause {
    bool blocked=false;
    bool blocksCalibration()const{return blocked;}
    void cancel(){blocked=false;}
} pause;
static constexpr uint8_t xHomedMask=1,yHomedMask=2,toolHomingShift=2;
static uint8_t xyReferenceFlags=0;
#include "xy-home.inc"
#include "home-query.inc"
void beginSenseOffsetSelection();
void loseSenseOffsetReferenceLocked();
#include "disable-cmp.inc"
static void disableCMPnow(bool wait){
    disableCMPnow();
    assert(wait&&!areAxisHomed());
    assert(!senseOffsetMinimum.continuesAtMinimum(&oldSlot,256)&&!senseOffsetControl.inLearningRange());
    ++cmpWaits;
}
#include "set-homed.inc"
void stopPrint();
void finishPrintStop(){assert(interruptsEnabled&&printJob.stopBraking()==(printJob.phase_!=PrintJob::Phase::CancellingStoppedOutput));++stops;}
void stopForThermalFault(){assert(false);}
}
static bool isAnyTempsensorDefect(){return false;}
struct Extruder {static void setHeatedBedTemperature(int){}static void setTemperatureForAllExtruders(int){}};
namespace HAL {void revokeAllHeaters(){assert(interruptsEnabled);++heatCuts;}}
namespace Commands {
enum class MotionWait {AllOutputs};enum class PauseWait {Resume};
bool waitForMotion(MotionWait,PauseWait){
    ++waits;assert(Printer::printJob.finishing());
    // Admission of a completion tail must not retire its old slots.
    assert(Printer::senseOffsetMinimum.eligible(&oldSlot,256,true,true));
    allowed=allowedAfter;Printer::pause.blocked=pauseAfter;
    if(stopInWait)Printer::stopPrint();
    return waitOK;
}
}
static int ui_text_output_object=0,ui_text_operation_denied=0;
static void showError(int,int){}
static bool completionAdmitted(){return allowed;}
static void retractForPresentation(){assert(Printer::printJob.presenting()&&!Printer::senseOffsetMinimum.continuesAtMinimum(&oldSlot,256));}
void PrintJob::presentObject(bool){++presentations;leaveCompletion();}
#include "stop.inc"
#include "completion.inc"
#include "lifecycle.inc"
using Phase=PrintJob::Phase;
using namespace Printer;
static PrintLine flat(){
    PrintLine p;p.setAxisSteps(X_AXIS,20);p.setAxisSteps(E_AXIS,3);
    p.stepsRemaining=19;recordFlow(p,3);return p;
}
static void reset(bool higherQueued){
    assert(interruptsEnabled);printJob=PrintJob{};idleStatus.cancel();
    xyReferenceFlags=3;zMotion.setHomed(true);zMotion.enableCompensation();
    blockAll=direct=pause.blocked=false;waitOK=allowed=allowedAfter=true;pauseAfter=stopInWait=false;
    // Supplied initial selection, followed by actual minimum publication
    // and activation. A queued higher slot does not change executed height.
    senseOffsetMinimum=FirstModelLayer{};
    assert(senseOffsetControl.publishStoredLimits(1000,180));beginSenseOffsetSelection();
    oldSlot=flat();assert(senseOffsetMinimum.publish(oldSlot,256,true,false,true,oneMM));
    assert(senseOffsetMinimum.activate(oldSlot,256)==FirstModelLayer::Change::First);
    if(higherQueued){auto later=flat();assert(senseOffsetMinimum.publish(later,512,true,false,true,oneMM));
        assert(senseOffsetMinimum.minimumHeight()==256&&!senseOffsetMinimum.eligible(&later,512,true,true));}
    assert(senseOffsetControl.setThresholdDigits(1500));
    assert(zOffset.setPersistentOffset({0,-5},25,1280));
    {InterruptProtectedBlock lock;senseOffsetControl.takeNumericResetLocked();senseOffsetControl.discardObservationLocked();}
    for(unsigned i=0;i<9;++i)assert(!senseOffsetControl.observe(3000,25,senseOffsetControl.limits()).completed);
    {InterruptProtectedBlock lock;assert(senseOffsetControl.beginObservationLocked()&&senseOffsetControl.prepareObservationLocked());}
    retirements=cmpWaits=stops=presentations=waits=heatCuts=0;
}
static void check(bool retired,bool selectionBoundary=false){
    assert(interruptsEnabled);
    assert(senseOffsetMinimum.eligible(&oldSlot,256,true,true)==!retired);
    assert(senseOffsetControl.inLearningRange()==!retired);
    assert(senseOffsetControl.limits().thresholdDigits==(selectionBoundary?1000:1500)&&senseOffsetControl.limits().maxMicrometers==180);
    assert(zOffset.senseMicrometers()==25&&zOffset.manualMicrometers()==-5&&zOffset.effectiveSteps()==26);
    {InterruptProtectedBlock lock;assert(senseOffsetControl.takeObservationLocked()==!retired);assert(!senseOffsetControl.takeObservationLocked());}
    if(retired){
        assert(senseOffsetMinimum.unusedOpening()==selectionBoundary);
        if(!selectionBoundary){auto next=flat();assert(!senseOffsetMinimum.publish(next,256,true,false,true,oneMM));}
        // Reference notification is byte-only: the old history remains
        // until foreground takes the dirty obligation. No IRQ numeric reset.
        assert(senseOffsetControl.hasNumericHistory()==!selectionBoundary);
        {InterruptProtectedBlock lock;assert(senseOffsetControl.takeNumericResetLocked());}
        senseOffsetControl.resetWindow();
        for(unsigned i=0;i<9;++i)assert(!senseOffsetControl.observe(3000,25,senseOffsetControl.limits()).completed);
        const auto decision=senseOffsetControl.observe(3000,25,senseOffsetControl.limits());
        assert(decision.completed&&decision.increment>0);
    }
}
static void references(){
    unsigned n=0,retired=0;
    for(bool closed:{false,true})for(unsigned initial=0;initial<8;++initial)
    for(int8_t x:{-1,0,1})for(int8_t y:{-1,0,1})for(int8_t z:{-1,0,1})for(unsigned blocked=0;blocked<3;++blocked){
        reset(closed);xyReferenceFlags=uint8_t(initial&3);zMotion.setHomed(initial&4);
        if(blocked){printJob.admitPrintMotion();if(blocked==1)assert(printJob.beginStop());else assert(printJob.beginMotionEmergency());}
        const bool wantX=x<0?bool(initial&1):x&&!blocked;
        const bool wantY=y<0?bool(initial&2):y&&!blocked;
        const bool wantZ=z<0?bool(initial&4):z&&!blocked;
        const bool loss=!(wantX&&wantY&&wantZ);
        setHomed(x,y,z);
        assert(bool(isAxisHomed(X_AXIS))==wantX&&bool(isAxisHomed(Y_AXIS))==wantY&&bool(isAxisHomed(Z_AXIS))==wantZ);
        assert(cmpWaits==unsigned(loss)&&retirements==unsigned(loss));check(loss);++n;retired+=loss;
    }
    assert(n==1296);
    std::printf("Task0043 reference retirement: %u actual setter cases, %u retired before CMP wait PASS (initial states supplied)\n",n,retired);
}
static void stopsAndCompletion(){
    unsigned n=0,accepted=0;
    for(bool closed:{false,true})for(bool terminal:{false,true})for(unsigned i=0;i<=unsigned(Phase::WaitingToIdle);++i){
        reset(closed);printJob.phase_=Phase(i);if(terminal)assert(printJob.beginMotionEmergency());
        const bool want=!terminal&&(i==1||i==2||i==3||i==4||i==5||i==6);
        direct=true;stopPrint();assert(retirements==unsigned(want)&&stops==unsigned(want)&&heatCuts==unsigned(want));
        assert(direct==!want);check(want,want);++n;accepted+=want;
    }
    assert(n==56&&accepted==12);
    std::printf("Task0043 Stop retirement: %u actual admission cases, %u accepted PASS\n",n,accepted);
    n=accepted=0;
    for(bool closed:{false,true})for(bool printing:{false,true})for(bool entry:{false,true})
    for(bool waited:{false,true})for(bool post:{false,true})for(bool paused:{false,true})for(bool stopped:{false,true}){
        reset(closed);if(printing)printJob.admitPrintMotion();assert(printJob.beginCompletion());
        allowed=entry;waitOK=waited;allowedAfter=post;pauseAfter=paused;stopInWait=stopped;
        const bool stopAccepted=entry&&stopped;
        const bool present=entry&&waited&&post&&!paused&&!stopped;
        const bool want=stopAccepted||present;
        printJob.runCompletion(true,true);
        assert(waits==unsigned(entry)&&stops==unsigned(stopAccepted)&&presentations==unsigned(present));
        assert(retirements==unsigned(want));check(want,want);++n;accepted+=want;
    }
    assert(n==128&&accepted==36);
    std::printf("Task0043 completion retirement: %u actual tail-admission cases, %u retired PASS (physical outcomes supplied)\n",n,accepted);
}
int main(){references();stopsAndCompletion();}
