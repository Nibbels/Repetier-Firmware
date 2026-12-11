#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#define EMERGENCY_PAUSE_DIGITS_MAX 11000
#define PSTR(x) x
#define INLINE inline
constexpr uint8_t X_AXIS=0,Y_AXIS=1,Z_AXIS=2,E_AXIS=3;
constexpr int Processing=1;
static bool interruptsEnabled=true;
struct InterruptProtectedBlock {
    bool previous=interruptsEnabled;
    InterruptProtectedBlock(){interruptsEnabled=false;}
    ~InterruptProtectedBlock(){interruptsEnabled=previous;}
};
#include "SenseOffsetControl.h"
#include "PrintJob.h"
#include "PrintLayers.h"
#include "MoveTarget.h"
#include "ExtrusionPlanner.h"
#include "StartLine.h"
#include "ZOffset.h"

// Only the extra recognition request/result is supplied here. Ordinary
// M3912 parsing, producer, coordinate staging and exit are actual source.
struct GCode {
    bool recognition, ready;
    int32_t S=0,P=0;
    float E=20,F=15,Y=0;
    bool hasS()const{return false;} bool hasP()const{return false;}
    bool hasE()const{return false;} bool hasF()const{return false;}
    bool hasY()const{return false;} bool hasI()const{return false;}
    float getI()const{return 2;}
    GCode(bool enable,bool valid):recognition(enable),ready(valid){}
};
struct Com {static void printFLN(const char*){}};
namespace RMath {
float min(float a,float b){return a<b?a:b;}
int16_t absolute(int16_t v){return v<0?-v:v;}
uint8_t clamp(uint8_t v,uint8_t lo,uint8_t hi){return v<lo?lo:v>hi?hi:v;}
}
struct Tool {uint8_t id;float offsetMM[2];};
Tool extruder[2]={{0,{0,0}},{1,{33.6f,0}}};
struct Extruder {static Tool* current;static bool allHeatersCalibrated(){return true;}};
Tool* Extruder::current=&extruder[0];
struct DigitCompensation {
    struct FlowProfile {int16_t minDigits,maxDigits;int8_t e,speed;};
    FlowProfile profile{2000,6100,0,-30};
    FlowProfile flowProfile()const{return profile;}
    void setFlowProfile(FlowProfile p){profile=p;}
    void resetFlow(){}
};
struct ExtrusionCompensation {using Units=int32_t;Units rem=77;Units remainderUnits()const{return rem;}void restoreRemainderUnits(Units v){rem=v;}};
static unsigned activities=0,waits=0,published=0,zeroMoves=0,services=0,attempted=0,commits=0;
namespace Printer {
SenseOffsetControl senseOffsetControl{180};
PrintJob printJob;
extern StartLine startLine;
PrintLayers layers{1280};
MoveTarget moveTarget;
ZOffset zOffset;
DigitCompensation digitCompensation;
ExtrusionCompensation extrusionCompensation;
ExtrusionPlanner extrusionPlanner;
struct {bool relative=true;bool relativeEOverride()const{return relative;}void setRelativeEOverride(bool v){relative=v;}} gcodeModes;
struct {bool compensationEnabled()const{return true;}} zMotion;
struct {void recordActivity(uint32_t){++activities;}} inactivity;
float stepsPerMm(uint8_t){return 1280;} float mmPerStep(uint8_t){return 1.0f/1280;}
int32_t xyMaxSteps(uint8_t){return 128000;}
float axisLengthMm(uint8_t){return 170;} float axisHomingFeedrate(uint8_t){return 40;}
#include "e-position.inc"
bool areAxisHomed(){return true;} void admitPrintMotion(){printJob.admitPrintMotion();}
}
static bool isAnyScanRunning(){return false;}
static bool bedCalibrationReady(){return true;}
struct HAL {static uint32_t timeInMilliseconds(){return services;}};
enum class Fault {None,Reject,NoMotion,SkipWait,StopWait,StopService};
static Fault fault=Fault::None;
static unsigned faultAt=0;
struct ExitSnapshot {bool settled;float position,remainder,steps;ExtrusionCompensation::Units ecmp;};
static ExitSnapshot exitSnapshot{};
namespace Commands {
enum class MotionWait {QueueAndZ};enum class PauseWait {Resume};
bool waitForMotion(MotionWait,PauseWait){
    using namespace Printer;
    const bool settled=!printJob.commandsBlocked();
    exitSnapshot={settled,moveTarget.machineMM(E_AXIS),moveTarget.remainderMM(E_AXIS),
        extrusionPlanner.stepRemainder(),extrusionCompensation.remainderUnits()};
    return settled;
}
void checkForPeriodicalActions(int){if(++services==faultAt&&fault==Fault::StopService)assert(Printer::printJob.beginStop());}
}
enum class QueueMoveMode {Ordinary};
enum class QueueMoveResult {Rejected,NoMotion,Published};
struct PrintLine {
    static bool waitForXFreeLines(uint8_t n){assert(n==1);++waits;
        if(waits==faultAt&&fault==Fault::SkipWait)assert(Printer::startLine.requestSkip());
        if(waits==faultAt&&fault==Fault::StopWait)assert(Printer::printJob.beginStop());
        return !Printer::printJob.commandsBlocked();
    }
    static QueueMoveResult prepareQueueMove(MoveTarget& draft,QueueMoveMode mode,bool optimize,float feed,bool wobble,uint8_t){
        assert(mode==QueueMoveMode::Ordinary&&optimize&&feed>0&&!wobble&&Printer::startLine.active());
        ++attempted;
        if(waits==faultAt&&fault==Fault::Reject)return QueueMoveResult::Rejected;
        // Queue admission is supplied; execute the actual logical/quantized
        // E owner for every accepted draft so failed exits cannot hide drift.
        ExtrusionPlanner::Prepared extrusion{};
        assert(Printer::extrusionPlanner.prepareSteps({draft.machineMM(E_AXIS),draft.remainderMM(E_AXIS)},1.0f,1280.0f,extrusion));
        Printer::extrusionPlanner.commitPrepared(extrusion);
        Printer::moveTarget=draft;
        if(waits==faultAt&&fault==Fault::NoMotion){++zeroMoves;return QueueMoveResult::NoMotion;}
        ++published;return QueueMoveResult::Published;
    }
};
// Proposed minimal sticky producer witness. Numerical readiness is a
// separate supplied premise; NoMotion never establishes delivered motion.
static unsigned zeroPreviewSettled=0,zeroPreviewUnsettled=0;
static bool recognition=false,ready=false,producerOK=false;
static unsigned observedPublished=0,observedZero=0;
static void beginRecognition(const GCode& c){
    assert(!interruptsEnabled);recognition=c.recognition;ready=c.ready;producerOK=true;observedPublished=observedZero=0;
    if(recognition)assert(Printer::senseOffsetControl.beginObservationLocked());
}
static void rejectProducer(){producerOK=false;}
static void observeAdmission(QueueMoveResult result){
    if(result==QueueMoveResult::Rejected)rejectProducer();
    else if(result==QueueMoveResult::Published)++observedPublished;
    else ++observedZero;
}
static void finishRecognition(bool settled,bool skipped){
    assert(!interruptsEnabled);
    auto& target=Printer::senseOffsetControl;
    const bool prepared=recognition&&ready&&producerOK&&target.prepareObservationLocked();
    const bool authorized=target.takeObservationLocked();
    if(prepared&&authorized&&settled&&!skipped&&Printer::printJob.isPrinting()&&!Printer::printJob.commandsBlocked()){
        assert(target.setThresholdDigits(1500));++commits;
    }
    assert(!target.takeObservationLocked());
    recognition=false;ready=false;producerOK=false;
}
#include "prime.inc"

static void run(Fault f,unsigned at,bool recognize,bool valid){
    using namespace Printer;
    assert(!startLine.active());printJob=PrintJob{};moveTarget=MoveTarget{};
    extrusionPlanner=ExtrusionPlanner{};
    setEPositionMM(10,0.25f);extrusionPlanner.restoreStepRemainder(0.125f);extrusionCompensation.rem=77;
    gcodeModes.relative=true;assert(senseOffsetControl.publishStoredLimits(1000,90));
    assert(senseOffsetControl.setThresholdDigits(1200));
    assert(zOffset.setPersistentOffset({0,-10},50,1280));
    activities=waits=published=zeroMoves=services=attempted=commits=0;fault=f;faultAt=at;
    GCode c(recognize,valid);startLine.run(c);
    assert(!startLine.active()&&interruptsEnabled&&gcodeModes.relativeEOverride());
    const bool success=recognize&&valid&&(f==Fault::None||f==Fault::NoMotion);
    assert(commits==unsigned(success));
    const auto active=senseOffsetControl.limits(),saved=senseOffsetControl.storedLimits();
    assert(active.thresholdDigits==(success?1500:1200)&&active.maxMicrometers==90);
    assert(saved.thresholdDigits==1000&&saved.maxMicrometers==90);
    assert(zOffset.senseMicrometers()==50&&zOffset.manualMicrometers()==-10);
    assert(observedPublished==published&&observedZero==zeroMoves&&activities==published+zeroMoves);
    assert(digitCompensation.flowProfile().maxDigits==6100);
    if(f==Fault::None||f==Fault::Reject||f==Fault::NoMotion){
        assert(waits==803&&attempted==803&&services==800);
        assert(published==803-unsigned(f!=Fault::None));
        assert(moveTarget.machineMM(E_AXIS)==10&&moveTarget.remainderMM(E_AXIS)==0.25f);
        assert(extrusionPlanner.stepRemainder()==0.125f&&extrusionCompensation.rem==77);
    }else if(f==Fault::SkipWait||f==Fault::StopWait){assert(waits==at&&attempted==at-1);}
    else {assert(services==at);}
    // Carry forward the independent deposition-context exit oracle: settle
    // restores the snapshot, failure retains the actual last admitted E.
    const float position=exitSnapshot.settled?10.0f:exitSnapshot.position;
    const float remainder=exitSnapshot.settled?0.25f:exitSnapshot.remainder;
    const float steps=exitSnapshot.settled?0.125f:exitSnapshot.steps;
    const auto ecmp=exitSnapshot.settled?ExtrusionCompensation::Units(77):exitSnapshot.ecmp;
    assert(moveTarget.machineMM(E_AXIS)==position&&moveTarget.remainderMM(E_AXIS)==remainder);
    assert(extrusionPlanner.stepRemainder()==steps&&extrusionCompensation.remainderUnits()==ecmp);
    ExtrusionPlanner::Prepared probe{};
    assert(extrusionPlanner.prepareSteps({position,remainder},1.0f,1280.0f,probe));
    assert(!probe.steps&&!probe.requestedSteps&&probe.remainder==steps
        &&"prime exit logical E owner diverged from displayed coordinate");
    if(exitSnapshot.settled)++zeroPreviewSettled;else ++zeroPreviewUnsettled;
}
int main(){
    unsigned cases=0;
    for(bool enabled:{false,true})for(bool valid:{false,true}){
        run(Fault::None,0,enabled,valid);++cases;
        for(unsigned i=1;i<=803;++i){
            for(auto f:{Fault::Reject,Fault::NoMotion,Fault::SkipWait,Fault::StopWait}){run(f,i,enabled,valid);++cases;}
        }
        for(unsigned i=1;i<=800;++i){run(Fault::StopService,i,enabled,valid);++cases;}
    }
    assert(cases==16052&&zeroPreviewSettled==9640&&zeroPreviewUnsettled==6412);
    std::printf("Task0043 actual producer-to-exit: tools=%d cases=%u reject/no-motion/skip/stop positions and proposal gates; zeroPreview settled=%u unsettled=%u PASS\n",NUM_EXTRUDER,cases,zeroPreviewSettled,zeroPreviewUnsettled);
}
