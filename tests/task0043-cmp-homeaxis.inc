// Deliberately included in three declaration/definition passes. This composes
// actual HomeAxis/XY, reference, CMP, Wait/Advance and DMS-zero bodies. Supplied
// queue/endstop, Direct/Z-correction opportunities and UI inputs are finite.
// E pending-balance progress is supplied: actual drain/AllOutputs run, but no
// E timer/physical pulse writer. No presenter, ADC transport or epoch hook.
#if defined(TASK0043_HOMEAXIS_SUPPORT)
#include <cstring>
#include "RMath.h"
#include "WobbleCorrection.h"
#include "MotionNumericDomain.h"
#include "StrainGauge.h"
#include "IdleStatus.h"
#include "QueueTask.h"
#define PSTR(text) text
#define _BV(bit) (1U << (bit))
#define EXTRUDER_OCIE 1
static uint8_t EXTRUDER_TIMSK=0;
#include "ExtrusionOutput.h"
enum class HomeAxisCase { Full, OnlyX, Clearance, FailedClearance, PausedWait, ToolOffset };
static HomeAxisCase homeCase;
static unsigned exclusions,maintenanceLeaves,jogServices,refreshes,uiEnds;
static unsigned queueVisits,directVisits,eVisits,pumps,cmpVisits,thermalVisits,emergencyVisits,delayVisits,servicePhase;
static unsigned moves,axisMoves[3],axisCount,axisOrder[3],offsetMoves,positionReports,errors;
static unsigned zeroClears,zeroReads,zeroSets,zeroSuccess;
static uint32_t clockNow;
static bool settings=true,scanDispatch=false,direct=false;
static int32_t highestMesh=0;
namespace EEPROM {bool settingsReady(){return settings;}}
namespace EepromZones {bool machineSettingsReady(){return settings;}}
static bool heatBedScanRunning(){return false;} // No scan owns these six inputs.
enum class ScanAbort {EndstopProtection};
namespace Calibration {
struct Session {
    bool dispatching()const{return scanDispatch;}
    void requestAbort(ScanAbort){assert(false&&"no scan was admitted in these cases");}
} scanSession;
}
static void recordHomeUi(const char*);
struct UIDisplay {
    struct ScopedActionExclusion {
        explicit ScopedActionExclusion(UIDisplay&){assert(!exclusions);++exclusions;}
        // This UI projection verifies the held homing exclusion; menu flags have their own replay.
        void markHoming(){assert(exclusions==1);}
        ~ScopedActionExclusion(){assert(exclusions==1);--exclusions;}
    };
    void leaveMaintenanceForHost(){assert(exclusions==1);++maintenanceLeaves;}
    void setStatusP(const char* value){recordHomeUi(value);}
    void refreshPage(){assert(interruptsEnabled&&exclusions==1);++refreshes;}
} uid;
#define UI_STATUS_UPD(text) recordHomeUi(text)
namespace Com {
static const char* tSenseOffsetDisabled="old no-CMP disable report";
void printFLN(const char* text){
    assert(interruptsEnabled);
    if(text==tSenseOffsetDisabled){
        assert(servicePhase==2&&!cmpVisits&&!moves&&exclusions==1);
        assert(axisCount==1&&axisOrder[0]==X_AXIS&&!axisMoves[Z_AXIS]);
        std::fputs("Task0043 old no-CMP writer reached in actual XY wait\n",stderr);
        return;
    }
    assert(!std::strcmp(text,"Error: Homing switch sequence failed"));++errors;
}
void printFLN(const char* text,short value){assert(interruptsEnabled);assert(!std::strcmp(text,"DigitOffset = ")&&value==123);}
}
struct ToolOffset {
    int32_t values[2]={};
    int32_t steps(uint8_t axis)const{assert(axis<Z_AXIS);return values[axis];}
};
struct Extruder {ToolOffset offsetMM;static Extruder* current;};
static Extruder extruder[NUM_EXTRUDER];
Extruder* Extruder::current=&extruder[0];
struct PrintLine {
    uint8_t flags=0;
    QueueTask task=QueueTask::None;
    void setQueueTaskId(QueueTask value){task=value;}
    static bool hasLines();
    static bool directMoveActive(){return direct;}
    static int32_t guardedAxisPosition(uint8_t);
};
enum FirmwareState {Processing,Paused};
namespace Commands {
enum class MotionWait {AllOutputs,QueueAndZ};
enum class PauseWait {Cancel,Resume};
bool waitForMotion(MotionWait,PauseWait);
void checkForPeriodicalActions(FirmwareState);
void printCurrentPosition();
}
static bool readAveragePressure(short*);

#elif defined(TASK0043_HOMEAXIS_PRINTER)
IdleStatus idleStatus;
ExtrusionOutput extrusionOutput;
DirectPosition extruderDirect;
WobbleCorrection wobbleCorrection;
bool movementUnlocked_=true;
int32_t maxSoftEndstopSteps_[2]={39200,39200};
float axisLengthMM_[3]={245,245,200};
float axisLengthMm(uint8_t axis){assert(axis<=Z_AXIS);return axisLengthMM_[axis];}
int32_t bedMeshHighestZSteps(){return highestMesh;}
struct Gauge : StrainGauge {
    void clearZeroOffset(){++zeroClears;StrainGauge::clearZeroOffset();}
    bool setZeroFromAverage(int16_t value){
        ++zeroSets;const bool result=StrainGauge::setZeroFromAverage(value);zeroSuccess+=result;return result;
    }
} strainGauge;
void servicePanelJog(){assert(interruptsEnabled&&exclusions==1&&!inactivity.waitActive());++jogServices;}
void offsetRelativeStepsCoordinates(int32_t,int32_t,int32_t,int32_t,DirectMoveMode);
void homeXYAxis(uint8_t);
void homeDigits();
bool homeAxis(bool,bool,bool);
void homeAxesAndEnableCompensation(bool,bool,bool);

#else
#include "z-correction.inc"
#include "gauge-zero.inc"
#include "idle.inc"
namespace HAL {
uint32_t timeInMilliseconds(){return clockNow;}
void forbidInterrupts(){interruptsEnabled=false;}
void delayMilliseconds(unsigned delay){
    assert(interruptsEnabled&&delay==1&&servicePhase==3&&delayVisits<3);
    InterruptProtectedBlock lock;
    assert(zMotion.stepCorrection()==-3+int32_t(delayVisits));ZMotion::finishPulse();
    ++delayVisits;++clockNow;servicePhase=0;
}
}
void ExtrusionOutput::startTimer(int16_t,uint8_t mask){assert(!interruptsEnabled);EXTRUDER_TIMSK=mask|_BV(EXTRUDER_OCIE);}
void ExtrusionOutput::stopTimer(){EXTRUDER_TIMSK=0;}
#include "queue.inc"
static MoveQueue queue;
bool PrintLine::hasLines(){return queue.count()!=0;}
#include "guarded-position.inc"
static bool finishSelection(bool admitted,int16_t value){
    InterruptProtectedBlock lock;return senseOffsetControl.finishPresetLocked(admitted,value);
}
static void checkSelection(){
    assert(senseOffsetControl.limits().thresholdDigits==1600&&"selected P survives outer homeAxis");
    eq(1600,180);saved(2400,180);
    assert(!senseOffsetControl.beginPreset());
    assert(!finishSelection(false,0));
    assert(!senseOffsetControl.beginPreset()&&"outer homeAxis context cleanup rearmed recognition");
    eq(1600,180);saved(2400,180);
}
namespace GCodeInput {
void serviceEmergencyInput(){
    assert(interruptsEnabled&&servicePhase==0&&emergencyVisits<3&&exclusions==1);
    assert(!Printer::areAxisHomed()&&Printer::isAxisHomed(Z_AXIS));
    assert(!Printer::zMotion.compensationEnabled()&&!moves);
    ++emergencyVisits;servicePhase=1;
}
}
namespace Commands {
void serviceTemperatureTick(){assert(interruptsEnabled&&servicePhase==1);++thermalVisits;servicePhase=2;}
void serviceStrainGauge(){
    assert(interruptsEnabled&&servicePhase==2&&!moves);
    assert(extrusionCompensation.remainderUnits()==17&&layers.currentLayerSteps()==100);
    if(!cmpVisits)assertPhysical(50);
    checkSelection();serviceSenseOffset(false,0,{false,false});
    assertPhysical(0);assert(zOffset.effectiveSteps()==0&&!senseOffsetControl.inLearningRange());
    checkSelection();++cmpVisits;servicePhase=3;
}
void checkForPeriodicalActions(FirmwareState state){
    assert(interruptsEnabled&&state==Processing&&exclusions==1&&inactivity.waitActive()&&++pumps<=11);
    assert(zMotion.compensationEnabled()&&Printer::areAxisHomed()&&!moves);
    assert(zMotion.correctionTarget()==3&&!zMotion.correctionCanMove());
    checkSelection();++clockNow;
    InterruptProtectedBlock lock;
    if(queue.count()){
        assert(!directVisits&&!eVisits);queue.activateFront();queue.retireFront();++queueVisits;
    }else if(direct){
        assert(queueVisits==2&&!eVisits&&xyMotion.directPosition(Y_AXIS).remaining()>0);
        xyMotion.advanceDirect(Y_AXIS,1);xyMotion.recordMotorStep(Y_AXIS,1);++directVisits;
        if(!xyMotion.directPosition(Y_AXIS).remaining())direct=false;
    }else{
        assert(queueVisits==2&&directVisits==7&&extrusionOutput.pendingSteps()==-2+int16_t(eVisits));
        // Supplied pending-balance progress after the actual drain released
        // lead. serviceTimerCompare and electrical E pulses are not executed.
        extrusionOutput.addSteps(1);++eVisits;
    }
}
void printCurrentPosition(){assert(interruptsEnabled&&exclusions==1);++positionReports;}
}
#include "cmp-wait.inc"
#include "wait.inc"
static void recordHomeUi(const char* text){
    assert(interruptsEnabled&&exclusions==1);
    if(!*text){++uiEnds;return;}
    assert(!std::strncmp(text,"Home ",5)&&axisCount<3);
    const uint8_t axis=text[5]=='X'?X_AXIS:text[5]=='Y'?Y_AXIS:Z_AXIS;
    axisOrder[axisCount++]=axis;
}
static bool readAveragePressure(short* average){
    assert(interruptsEnabled&&exclusions==1&&areAxisHomed()&&moves==10);
    assert(!strainGauge.zeroOffset()&&!strainGauge.effectiveZeroOffset());
    checkSelection();++zeroReads;*average=123;return false;
}
void Printer::offsetRelativeStepsCoordinates(int32_t x,int32_t y,int32_t z,int32_t e,DirectMoveMode mode){
    assert(NUM_EXTRUDER==2&&homeCase==HomeAxisCase::ToolOffset&&interruptsEnabled&&exclusions==1);
    assert(x==320&&!y&&!z&&!e&&mode==DirectMoveMode::Homing&&!offsetMoves);
    assert(axisMoves[X_AXIS]==3&&!isAxisHomed(X_AXIS)&&xyMotion.motorSteps(X_AXIS)==0);
    assert(xyMotion.nominalSteps(X_AXIS)==0&&cartesianPlanner.lastQueuedSteps(X_AXIS)==0&&moveTarget.machineMM(X_AXIS)==0);
    InterruptProtectedBlock lock;
    xyMotion.requestDirect(X_AXIS,x);
    // Finite supplied direct executor: stop one physical step before its target.
    for(unsigned i=0;i<319;++i){xyMotion.advanceDirect(X_AXIS,1);xyMotion.recordMotorStep(X_AXIS,1);}
    ++offsetMoves;
}
bool Printer::queueRelativeMMCoordinates(float x,float y,float z,float e,float speed,bool wait,QueueMoveMode mode){
    assert(interruptsEnabled&&exclusions==1&&wait&&!e&&movementUnlocked_&&moves<10);
    assert(queueVisits==2&&directVisits==7&&eVisits==2&&pumps==11&&!PrintLine::hasLines()&&!direct);
    assert(!extrusionOutput.pendingSteps()&&cmpVisits==3&&delayVisits==3&&!servicePhase);
    assert(zMotion.correctionCleared()&&!zMotion.compensationEnabled());
    assertPhysical(0);checkSelection();
    const uint8_t axis=x?X_AXIS:y?Y_AXIS:Z_AXIS;
    assert((x!=0)+(y!=0)+(z!=0)==1);
    const float distance=axis==X_AXIS?x:axis==Y_AXIS?y:z;
    ++moves;const unsigned number=++axisMoves[axis];
    assert(!isAxisHomed(axis));
    if(axis<Z_AXIS){
        assert(mode==QueueMoveMode::HomingToEndstop&&number<=3);
        bool& contact=axis==X_AXIS?xSwitchClosed:ySwitchClosed;
        if(number==1){
            const float seek=homeCase==HomeAxisCase::ToolOffset?-498.0f:-490.0f;
            assert(distance==seek&&speed==60&&!xyMotion.directPosition(axis).steps());
            contact=true;xyMotion.setMotorSteps(axis,-1);
        }else if(number==2){
            assert(distance==5&&speed==3&&contact);contact=false;xyMotion.setMotorSteps(axis,799);
        }else{
            assert(distance==-10&&speed==3&&!contact);
            contact=homeCase!=HomeAxisCase::FailedClearance;
            xyMotion.setMotorSteps(axis,contact?-1:-801);
        }
        return true;
    }
    assert(number<=4&&!zMotion.directPosition().remaining()&&!extrusionCompensation.remainderUnits());
    assert(layers.currentLayerSteps()==0&&layers.previousLayerSteps()==0&&layers.fadeStartSteps()==1280);
    if(number==1){
        assert(std::fabs(distance+201.0f)<0.00001f&&speed==5&&mode==QueueMoveMode::HomingToEndstop);
        minSwitchClosed=true;zMotion.setMotorReference(0);
    }else if(number==2){
        assert(distance==0.1f&&speed==1.25f&&mode==QueueMoveMode::Homing&&minSwitchClosed);
        minSwitchClosed=false;zMotion.setMotorReference(128);
    }else if(number==3){
        assert(distance==0.5f&&speed==0.5f&&mode==QueueMoveMode::Homing&&!minSwitchClosed);
        zMotion.setMotorReference(768);
    }else{
        assert(std::fabs(distance+1.1f)<0.00001f&&speed==0.25f&&mode==QueueMoveMode::HomingToEndstop);
        minSwitchClosed=true;zMotion.setMotorReference(-1);
    }
    return true;
}
#include "full-home-source.inc"
static void resetHome(HomeAxisCase value){
    assert(interruptsEnabled&&!beforeLock&&!stepHigh&&!exclusions);
    assert(!finishSelection(false,0));senseOffsetControl.resetSelection();decode({2400,180,false,true});
    assert(senseOffsetControl.beginPreset()&&senseOffsetControl.preparePreset()&&finish());
    senseOffsetControl.setThresholdDigits(1600);checkSelection();
    scan=prime=paused=blockAll=false;calibration=settings=true;scanDispatch=false;movementUnlocked_=true;
    printJob=PrintJob{};printJob.admitPrintMotion();inactivity=MachineInactivity{};idleStatus.cancel();
    xyMotion=XYMotion{};xyReferenceFlags=0;setXYHomed(xHomedMask,true);setXYHomed(yHomedMask,true);zMotion.setHomed(true);
    motorWake.reset();motorWake.afterAsserted(7,0);motorWake.service(27);assert(motorWake.readyFor(7));
    zMotion.configureTravel(1280,200);zMotion.setScanInProgress(false);zMotion.clearScanAndCorrection();
    zMotion.resetDirectPosition();setZAxisSteps(256,0.2f);zMotion.setMotorReference(256);
    setXAxisSteps(320,2);setYAxisSteps(1600,10);xyMotion.setMotorSteps(X_AXIS,320);xyMotion.setMotorSteps(Y_AXIS,1600);
    minSwitchClosed=xSwitchClosed=ySwitchClosed=directionPositive=false;stepRises=0;
    enableCMPnow();assert(zMotion.compensationEnabled());
    layers.resetTracking(1280);senseOffsetControl.resetWindow();
    assert(zOffset.setPersistentOffset({1280,-10},0,1280));sample(9);
    assertPhysical(0);assert(senseOffsetControl.inLearningRange());
    assert(zOffset.setPersistentOffset({1280,-10},50,1280)&&zOffset.effectiveSteps()==64);
    extrusionCompensation.publishRatio(1);extrusionCompensation.restoreRemainderUnits(17);
    layers.recordPlannedMove({100,true,true,true},1280);zMotion.requestCorrection(3);
    for(int32_t pending=3;pending>0;--pending){InterruptProtectedBlock lock;assert(zMotion.stepCorrection()==pending);ZMotion::finishPulse();}
    assert(stepRises==3&&zMotion.motorSteps()==259&&!zMotion.correctionCanMove());
    queue=MoveQueue{};
    for(unsigned i=0;i<26;++i){queue.publish(false);if(i<24){InterruptProtectedBlock lock;queue.activateFront();queue.retireFront();}}
    assert(queue.count()==2&&queue.readIndex()==0&&queue.writeIndex()==2&&!queue.active());
    xyMotion.requestDirect(Y_AXIS,7);direct=true;
    extrusionOutput=ExtrusionOutput{};EXTRUDER_TIMSK=0;
    {InterruptProtectedBlock lock;extrusionOutput.setAdvanceEnabled(true);extrusionOutput.setLeadSteps(2);extrusionOutput.addSteps(-2);}
    assert(!extrusionOutput.pendingSteps()); // Actual drain still owes two emitted lead steps.
    for(auto& tool:extruder){tool.offsetMM.values[0]=tool.offsetMM.values[1]=0;}
    Extruder::current=&extruder[0];
#if NUM_EXTRUDER > 1
    if(value==HomeAxisCase::ToolOffset){extruder[1].offsetMM.values[0]=320;xyReferenceFlags|=xHomedMask<<toolHomingShift;}
#else
    assert(value!=HomeAxisCase::ToolOffset);
#endif
    assert(strainGauge.StrainGauge::setZeroFromAverage(-321));
    highestMesh=value==HomeAxisCase::Clearance||value==HomeAxisCase::FailedClearance?100:0;
    paused=value==HomeAxisCase::PausedWait;
    homeCase=value;clockNow=1000;
    exclusions=maintenanceLeaves=jogServices=refreshes=uiEnds=0;
    queueVisits=directVisits=eVisits=pumps=cmpVisits=thermalVisits=emergencyVisits=delayVisits=servicePhase=0;
    moves=axisCount=offsetMoves=positionReports=errors=zeroClears=zeroReads=zeroSets=zeroSuccess=0;
    for(auto& count:axisMoves)count=0;
    for(auto& axis:axisOrder)axis=255;
}
static void checkXY(uint8_t axis,int32_t nominal,int32_t motor,float target,bool homed){
    assert(xyMotion.nominalSteps(axis)==nominal&&xyMotion.motorSteps(axis)==motor);
    assert(cartesianPlanner.lastQueuedSteps(axis)==nominal&&moveTarget.machineMM(axis)==target);
    assert(bool(isAxisHomed(axis))==homed);
}
static void checkZ(int32_t nominal,int32_t motor,float target,bool homed){
    assert(zMotion.nominalSteps()==nominal&&zMotion.motorSteps()==motor);
    assert(cartesianPlanner.lastQueuedSteps(Z_AXIS)==nominal&&moveTarget.machineMM(Z_AXIS)==target);
    assert(bool(isAxisHomed(Z_AXIS))==homed);
}
static void runCase(HomeAxisCase value,const char* name){
    resetHome(value);
    const bool full=value==HomeAxisCase::Full||value==HomeAxisCase::PausedWait||value==HomeAxisCase::ToolOffset;
    const bool zOnly=value==HomeAxisCase::Clearance||value==HomeAxisCase::FailedClearance;
    if(zOnly)assert(!isZHomeSafe());
    if(value==HomeAxisCase::FailedClearance||value==HomeAxisCase::ToolOffset)
        assert(!homeAxis(full,!zOnly&&full,zOnly||full));
    else homeAxesAndEnableCompensation(full||value==HomeAxisCase::OnlyX,full,zOnly||full);
    assert(interruptsEnabled&&!beforeLock&&!stepHigh&&!servicePhase&&!exclusions&&!inactivity.waitActive());
    assert(maintenanceLeaves==1&&jogServices==1&&positionReports==1);
    checkSelection();assert(printJob.isPrinting()&&!printJob.commandsBlocked());
    const bool failed=value==HomeAxisCase::FailedClearance||value==HomeAxisCase::PausedWait||value==HomeAxisCase::ToolOffset;
    assert(errors==unsigned(failed)&&zMotion.compensationEnabled()==!failed&&movementUnlocked()==!failed);
    assert(idleStatus.poll(clockNow+500)==IdleStatus::Transition::Waiting);
    assert(idleStatus.poll(clockNow+501)==IdleStatus::Transition::Ready);
    if(value==HomeAxisCase::PausedWait){
        assert(!moves&&!axisCount&&!cmpVisits&&!pumps&&!offsetMoves&&!uiEnds&&!refreshes);
        assert(queue.count()==2&&direct&&!extrusionOutput.pendingSteps());
        assert(!zMotion.correctionCleared()&&zMotion.correctionTarget()==0&&stepRises==3);
        checkXY(X_AXIS,320,320,2,true);checkXY(Y_AXIS,1600,1600,10,true);checkZ(256,259,0.2f,true);
        assertPhysical(50);assert(zOffset.effectiveSteps()==64);
    }else{
        assert(queueVisits==2&&directVisits==7&&eVisits==2&&pumps==11&&!queue.count()&&!queue.active()&&!direct);
        assert(cmpVisits==3&&thermalVisits==3&&emergencyVisits==3&&delayVisits==3&&stepRises==6);
        assert(zMotion.correctionCleared()&&!extrusionOutput.pendingSteps());assertPhysical(0);assert(zOffset.effectiveSteps()==0);
        if(value==HomeAxisCase::Full){
            assert(moves==10&&axisCount==3&&axisOrder[0]==X_AXIS&&axisOrder[1]==Y_AXIS&&axisOrder[2]==Z_AXIS&&uiEnds==3&&refreshes==2);
            checkXY(X_AXIS,0,0,0,true);checkXY(Y_AXIS,0,0,0,true);checkZ(0,0,0,true);
        }else if(value==HomeAxisCase::OnlyX){
            assert(moves==3&&axisCount==1&&axisOrder[0]==X_AXIS&&uiEnds==1&&refreshes==1);
            checkXY(X_AXIS,0,0,0,true);checkXY(Y_AXIS,1600,1607,10,true);checkZ(256,256,0.2f,true);
        }else if(value==HomeAxisCase::Clearance){
            assert(moves==7&&axisCount==2&&axisOrder[0]==Y_AXIS&&axisOrder[1]==Z_AXIS&&uiEnds==2&&refreshes==1);
            checkXY(X_AXIS,320,320,2,true);checkXY(Y_AXIS,0,0,0,true);checkZ(0,0,0,true);
        }else if(value==HomeAxisCase::FailedClearance){
            assert(moves==3&&axisCount==1&&axisOrder[0]==Y_AXIS&&!axisMoves[Z_AXIS]&&!uiEnds&&refreshes==1);
            checkXY(X_AXIS,320,320,2,true);checkXY(Y_AXIS,1600,-801,10,false);checkZ(256,256,0.2f,true);
        }else{
            assert(value==HomeAxisCase::ToolOffset&&moves==3&&axisCount==1&&axisOrder[0]==X_AXIS&&offsetMoves==1&&!uiEnds&&refreshes==1);
            assert(xyMotion.directPosition(X_AXIS).steps()==319&&xyMotion.directPosition(X_AXIS).remaining()==1);
            assert(xyReferenceFlags&(xHomedMask<<toolHomingShift));
            checkXY(X_AXIS,0,319,0,false);checkXY(Y_AXIS,1600,1607,10,true);checkZ(256,256,0.2f,true);
        }
    }
    const bool zDone=value==HomeAxisCase::Full||value==HomeAxisCase::Clearance;
    assert(layers.currentLayerSteps()==(zDone?0:100)&&layers.fadeStartSteps()==(zDone?1280:100));
    assert(extrusionCompensation.ratio()==0&&extrusionCompensation.remainderUnits()==(zDone?0:17));
    assert(!senseOffsetControl.inLearningRange());
    const unsigned zero=value==HomeAxisCase::Full?1:0;
    assert(zeroClears==zero&&zeroReads==zero&&zeroSets==zero&&zeroSuccess==zero);
    assert(strainGauge.zeroOffset()==(zero?123:-321)&&strainGauge.effectiveZeroOffset()==(zero?123:-321));
    std::printf("Task0043 homeAxis %s: moves=%u wait-pumps=%u CMP-visits=%u zero=%u P=1600 consumed PASS\n",name,moves,pumps,cmpVisits,zero);
}
int main(){
#if NUM_EXTRUDER == 1
    runCase(HomeAxisCase::Full,"XYZ");
    runCase(HomeAxisCase::OnlyX,"X-only");
    runCase(HomeAxisCase::Clearance,"Z-with-Y-clearance");
    runCase(HomeAxisCase::FailedClearance,"failed-Y-no-Z");
    runCase(HomeAxisCase::PausedWait,"pause-cancels-wait");
    std::puts("Task0043 homeAxis single: 5 actual-body/queue/Advance/reference cases PASS");
#else
    static_assert(NUM_EXTRUDER==2,"Only the directed dual-tool control is selected");
    runCase(HomeAxisCase::ToolOffset,"dual-tool-shortfall");
    std::puts("Task0043 homeAxis dual: actual XY origin before failed tool clearance PASS");
#endif
}
#endif
