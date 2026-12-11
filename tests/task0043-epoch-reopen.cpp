// Actual homing wrapper, wait/queue/Advance owners; physical step/axis results
// and adversarial late contexts supplied. No production job-ID decision.
#include <cassert>
#include <cmath>
using std::signbit;
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#define INLINE inline
#define PSTR(x) x
#define _BV(x) (1U<<(x))
#define EXTRUDER_OCIE 1
static uint8_t EXTRUDER_TIMSK=0;
static bool irq=true;
struct InterruptProtectedBlock {
    bool previous=irq;
    InterruptProtectedBlock(){irq=false;}
    ~InterruptProtectedBlock(){irq=previous;}
};
#include "StrainGauge.h"
#include "gauge-zero.inc"
static uint32_t now=0;
namespace HAL {
void forbidInterrupts(){irq=false;}
uint32_t timeInMilliseconds(){return now;}
}
#include "MachineInactivity.h"
#include "IdleStatus.h"
#include "idle.inc"
#include "PrintJob.h"
#include "QueueTask.h"
#include "ExtrusionOutput.h"
void ExtrusionOutput::startTimer(int16_t,uint8_t mask){EXTRUDER_TIMSK=mask|_BV(EXTRUDER_OCIE);}
void ExtrusionOutput::stopTimer(){EXTRUDER_TIMSK=0;}
constexpr uint8_t X_AXIS=0,Y_AXIS=1,Z_AXIS=2,E_AXIS=3;
#include "flags.inc"
constexpr uint8_t FLAG_JOIN_FIRST_LAYER=32;
constexpr int32_t oneMM=1280;
struct PrintLine {
    uint8_t joinFlags=0,flags=0,dir=0,primaryAxis=X_AXIS;
    int32_t delta[4]{},stepsRemaining=0;
    QueueTask task=QueueTask::None;
    QueueTask queueTaskId()const{return task;}
    void setQueueTaskId(QueueTask value){task=value;}
    bool isWarmUp()const{return flags&FLAG_WARMUP;}
    void setAxisSteps(uint8_t,int32_t);
    static bool hasLines();
    static bool directMoveActive();
#include "axis.inc"
};
#include "axis-set.inc"
static void recordFlow(PrintLine& move,float eSteps){
#include "flow.inc"
}
namespace Printer {IdleStatus idleStatus;}
#include "queue.inc"
#include "task0043-first-layer-policy.inc"
static MoveQueue queue;
static FirstLayerTag layer;
static bool direct,cmpPending,settings,scan,scanDispatch,prime,unlocked,calibrated;
static unsigned waitMode,failAxis,late,opens,pumps,zeroAttempts,zeroClears,zeroSets,zeroResults,exclusions;
struct ZeroCase {short average;bool readFailed,expectedResult;};
// Current policy always attempts zeroing. Literal zero is a successful
// reference, replacing the retired zeroing-disabled fixture axis.
static const ZeroCase zeroCases[]={{0,false,true},{123,false,true},{123,true,false},{5000,false,false}};
static const ZeroCase* zeroInput=&zeroCases[1];
constexpr int16_t previousZeroOffset=-321;
static uint8_t refs;
bool PrintLine::hasLines(){return queue.count()!=0;}
bool PrintLine::directMoveActive(){return direct;}
namespace EEPROM {bool settingsReady(){return settings;}}
static bool isAnyScanRunning(){return scan;}
enum class ScanAbort {EndstopProtection};
namespace Calibration {struct Session {bool dispatching()const{return scanDispatch;}void requestAbort(ScanAbort){assert(scan);}} scanSession;}
struct UIDisplay {
    struct ScopedActionExclusion {
        explicit ScopedActionExclusion(UIDisplay&){++exclusions;}
        // Menu flags are outside this epoch replay; the actual caller must own exclusion.
        void markHoming(){assert(exclusions==1);}
        ~ScopedActionExclusion(){--exclusions;}
    };
    void leaveMaintenanceForHost(){}
} uid;
namespace Com {void printFLN(const char*){}void printFLN(const char*,short){}}
static bool readAveragePressure(short* average);
namespace Printer {
MachineInactivity inactivity;
PrintJob printJob;
ExtrusionOutput extrusionOutput;
bool blockAll=false;
struct Pause {bool paused=false;bool isPaused()const{return paused;}} pause;
// Count calls/results without supplying the gauge's validity decision.
// Both state-changing methods execute the unmodified production source.
struct Gauge : StrainGauge {
    void clearZeroOffset(){++zeroClears;StrainGauge::clearZeroOffset();}
    bool setZeroFromAverage(int16_t digits){
        ++zeroSets;
        const bool result=StrainGauge::setZeroFromAverage(digits);
        zeroResults+=result;return result;
    }
} strainGauge;
struct ZMotion {bool enabled=false;void enableCompensation(){enabled=true;}} zMotion;
bool areAxisHomed(){return refs==7;}
bool isAxisHomed(uint8_t a){return refs&(1U<<a);}
bool isZHomeSafe(){return true;}
bool movementUnlocked(){return unlocked;}
bool bedCalibrationReady(){return calibrated;}
bool needsCMPwait(){return cmpPending;}
void servicePanelJog(){}
void disableCMPnow(){zMotion.enabled=false;}
void allowMovement(){unlocked=true;}
void lockMovement(){unlocked=false;}
// Axis switch results supplied; the existing epoch-owners replay covers
// actual reference-loss retirement. No simulated physical position claim.
void homeXYAxis(uint8_t a){assert(exclusions&&!queue.count()&&!direct&&!cmpPending&&!extrusionOutput.pendingSteps());layer.retire();refs&=~(1U<<a);if(failAxis!=a+1U)refs|=1U<<a;}
void homeZAxis(){homeXYAxis(Z_AXIS);}
void homeDigits();
bool homeAxis(bool,bool,bool);
void homeAxesAndEnableCompensation(bool,bool,bool);
void enableCMPnow();
// Proposed geometric epoch boundary, not a new job detector or a DMS
// measurement gate. Old tagged slots must not be reachable by the executor.
void reopenLearningIfSettled(){
    InterruptProtectedBlock lock;
    if(!areAxisHomed()||!movementUnlocked()||blockAll||printJob.hostCommandsBlocked()
        ||printJob.completionActive()||pause.isPaused()||scan||prime||queue.count()||queue.active()
        ||direct||needsCMPwait()||extrusionOutput.pendingSteps())return;
    layer.reset();++opens;
}
}
static bool readAveragePressure(short* average){
    assert(!Printer::strainGauge.zeroOffset()&&!Printer::strainGauge.effectiveZeroOffset());
    ++zeroAttempts;*average=zeroInput->average;return zeroInput->readFailed;
}
static void checkZeroing(bool expectedAttempt){
    const bool expectedSet=expectedAttempt&&!zeroInput->readFailed;
    const bool expectedResult=expectedSet&&zeroInput->expectedResult;
    assert(zeroClears==unsigned(expectedAttempt)&&zeroAttempts==unsigned(expectedAttempt));
    assert(zeroSets==unsigned(expectedSet)&&zeroResults==unsigned(expectedResult));
    const int16_t expectedOffset=expectedAttempt?(expectedResult?zeroInput->average:0):previousZeroOffset;
    assert(Printer::strainGauge.zeroOffset()==expectedOffset);
    assert(Printer::strainGauge.effectiveZeroOffset()==expectedOffset);
}
enum FirmwareState {Processing,Paused};
namespace Commands {
enum class MotionWait {AllOutputs,QueueAndZ};
enum class PauseWait {Cancel,Resume};
bool waitForMotion(MotionWait,PauseWait);
void checkForPeriodicalActions(FirmwareState){
    assert(irq&&Printer::inactivity.waitActive()&&exclusions&&++pumps<40);++now;
    if(waitMode==2){Printer::printJob.beginMotionEmergency();return;}
    InterruptProtectedBlock lock;
    if(queue.count()){
        if(!queue.active())queue.activateFront();
        queue.retireFront();
    }else if(direct)direct=false;
    else if(cmpPending)cmpPending=false;
    else {auto& e=Printer::extrusionOutput;const auto p=e.pendingSteps();assert(p);e.addSteps(p>0?-1:1);}
}
void printCurrentPosition(){
    // Deliberate adversarial publication-boundary controls, not asserted
    // reachable physical paths during the present panel exclusion.
    switch(late){
    case 1:Printer::printJob.beginMotionEmergency();break;
    case 2:Printer::printJob.admitPrintMotion();assert(Printer::printJob.beginStop());break;
    case 3:queue.publish(false);break;
    case 4:direct=true;break;
    case 5:Printer::extrusionOutput.addSteps(1);break;
    case 6:Printer::pause.paused=true;break;
    case 7:scan=true;break;
    case 8:refs=3;break;
    case 9:unlocked=false;break;
    case 10:assert(Printer::printJob.beginCompletion());break;
    case 11:prime=true;break;
    case 12:cmpPending=true;break;
    case 13:Printer::blockAll=true;break;
    default:break;
    }
}
}
#include "wait.inc"
#include "home.inc"
#include "cmp.inc"
static void prepare(PrintLine& p,bool deposition){
    p=PrintLine{};p.setAxisSteps(X_AXIS,20);p.setAxisSteps(E_AXIS,deposition?3:0);
    p.stepsRemaining=19;recordFlow(p,deposition?3:0);
}
static void reset(){
    using namespace Printer;
    assert(irq&&!exclusions);queue=MoveQueue{};layer.reset();
    printJob=PrintJob{};inactivity=MachineInactivity{};extrusionOutput=ExtrusionOutput{};EXTRUDER_TIMSK=0;
    refs=7;blockAll=scan=scanDispatch=prime=false;unlocked=calibrated=settings=true;pause.paused=false;
    direct=cmpPending=true;zMotion.enabled=true;opens=pumps=zeroAttempts=zeroClears=zeroSets=zeroResults=0;
    zeroInput=&zeroCases[1];
    assert(strainGauge.StrainGauge::setZeroFromAverage(previousZeroOffset));
    // Advance lead already emitted, leaving a negative tail on drain().
    extrusionOutput.setAdvanceEnabled(true);extrusionOutput.setLeadSteps(2);extrusionOutput.addSteps(-2);
    // Wrap the actual ring and leave three old tagged slots reachable.
    for(unsigned i=0;i<27;++i){
        auto& p=queue.writeSlot();prepare(p,true);assert(layer.publish(p,256,true,false));queue.publish(false);
        if(i<24){InterruptProtectedBlock lock;queue.activateFront();queue.retireFront();}
    }
    assert(queue.count()==3&&layer.taggedPath(queue.activateFront(),256));
}
int main(){
    unsigned n=0,accepted=0,zeroIndependent=0;
    for(bool wrapper:{false,true})for(unsigned axes=0;axes<8;++axes)for(bool ready:{false,true})
    for(unsigned wait=0;wait<3;++wait)for(unsigned failure=0;failure<4;++failure)
    for(const auto& zero:zeroCases)for(unsigned after=0;after<14;++after){
        // Late owner controls apply to otherwise healthy full home; other
        // combinations are independent primary admission controls.
        if(after&&(!wrapper||axes!=7||!ready||wait||failure))continue;
        reset();settings=ready;waitMode=wait;failAxis=failure;zeroInput=&zero;late=after;
        Printer::pause.paused=wait==1;
        if(wrapper)Printer::homeAxesAndEnableCompensation(axes&1,axes&2,axes&4);
        else Printer::homeAxis(axes&1,axes&2,axes&4);
        const bool want=wrapper&&axes==7&&ready&&!wait&&!failure&&!after;
        // DMS zero runs after successful full physical homing, before the
        // late context controls and independently of geometric reopening.
        checkZeroing(axes==7&&ready&&!wait&&!failure);
        assert(irq&&!exclusions&&!Printer::inactivity.waitActive());
        assert(opens==unsigned(want));++n;accepted+=want;
        if(want){
            assert(!queue.count()&&!queue.active()&&!direct&&!cmpPending&&!Printer::extrusionOutput.pendingSteps());
            assert(queue.slot(0).joinFlags&FLAG_JOIN_FIRST_LAYER);
            assert(!layer.taggedPath(&queue.slot(0),256));
            assert(pumps==7);
            zeroIndependent+=!zero.expectedResult;
            // No old tag reachable even when new motion uses the same Z.
            // Force a complete slot reuse including old tagged storage.
            for(unsigned i=0;i<MoveQueue::capacity+1U;++i){
                auto& p=queue.writeSlot();prepare(p,i!=0);assert(layer.publish(p,256,true,false)==(i!=0));
                queue.publish(false);assert(layer.taggedPath(queue.activateFront(),256)==(i!=0));
                InterruptProtectedBlock lock;queue.retireFront();
            }
        }
    }
    assert(n==1588&&accepted==4&&zeroIndependent==2);
    // Scan-owned internal home can succeed without opening a print epoch.
    for(bool dispatch:{false,true}){
        reset();waitMode=failAxis=late=0;scan=true;scanDispatch=dispatch;
        assert(Printer::homeAxis(true,true,true)==dispatch&&!opens);
        checkZeroing(dispatch);
    }
    // Full explicit home can succeed during Printing: a geometric reset
    // is not evidence that the sender actually started a different job.
    reset();waitMode=failAxis=late=0;Printer::printJob.admitPrintMotion();
    Printer::homeAxesAndEnableCompensation(true,true,true);
    assert(opens==1&&Printer::printJob.isPrinting());
    checkZeroing(true);
    std::puts("Task0043 epoch identity: internal scan/blocked scan and full home during Printing controls PASS");
    std::puts("Task0043 DMS zero policy: zero/nonzero success, read failure and rejected average use actual clear/set methods PASS");
    std::printf("Task0043 settled home epoch: %u actual wait/queue/wrapper cases, %u reopened, %u independent of successful DMS zero PASS (physical outcomes supplied)\n",n,accepted,zeroIndependent);
}
