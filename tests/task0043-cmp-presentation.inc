// Actual selected completion/Stop callers and physical presentation owners.
// Finite queue/direct, guarded motor and pending E-balance progress are supplied.
// No heated retract, full command dispatcher, ISR scheduler or hardware claim.
#include "z-correction.inc"

enum class PresentationCase { IdlePanel, Completion, AdmissionLost, InvalidY, ZLedgerMismatch, AcceptedStop };
static PresentationCase presentationCase;
static uint32_t clockNow=1000;
static unsigned queueSlots=0,periodicVisits=0,pressureVisits=0,cmpVisits=0,eVisits=0;
static unsigned heatCuts=0,bedCuts=0,hotendCuts=0,fanCuts=0,guardedMoves=0;
static unsigned disabledPins=0,extruderPins=0,invalidatedJog=0,positionReports=0,errors=0;
static unsigned outputStatuses=0,disabledStatuses=0,stopStatuses=0,serialReads=0,discardedQueues=0;
static bool directActive=false,queuedMoving=false,oldFrameActive=false,rxPending=false;
static int16_t expectedDuringOutput=1600;
static int32_t initialZ=256;
constexpr int32_t physicalZTarget=256000,physicalYTarget=35840;

static void oldObservationNotReplaced() {
    InterruptProtectedBlock lock;
    if(!observerRetired)
        assert(!senseOffsetControl.beginObservationLocked()
               &&"presentation context cleanup reopened an old observation");
    assert(!senseOffsetControl.prepareObservationLocked());
}
static void preserveSelection() {
    assert(senseOffsetControl.limits().thresholdDigits==1600&&"selected P survives actual presentation context");
    eq(1600,180);saved(2400,180);
    oldObservationNotReplaced();
}
static void currentSelection() {
    const int16_t expected=printJob.presenting()?expectedDuringOutput:
        presentationCase==PresentationCase::AcceptedStop?2400:1600;
    if(expected==1600)preserveSelection();else{eq(2400,180);saved(2400,180);}
    assertPhysical(zMotion.compensationEnabled()?50:0);
}
static void newSelection() {
    eq(2400,180);saved(2400,180);
    InterruptProtectedBlock lock;
    assert(!senseOffsetControl.takeObservationLocked()&&"presentation revived the old prepared result");
}
static bool isAnyTempsensorDefect(){return false;}
static void discardScans(){assert(interruptsEnabled);}
static int ui_text_output_object=0,ui_text_operation_denied=0;
static void showError(int,int){assert(interruptsEnabled);++errors;}
struct Com {
    static void printFLN(const char*){assert(interruptsEnabled);}
    static void printErrorFLN(const char*){assert(interruptsEnabled);}
};
namespace TemperatureController {bool autotuneActive(){return false;}}
namespace ThermalEmergency {struct Ledger {bool active()const{return false;}};Ledger faultLedger(){return {};}}
namespace HAL {
uint32_t timeInMilliseconds(){return clockNow;}
void revokeAllHeaters(){
    assert(interruptsEnabled);++heatCuts;
    if(presentationCase==PresentationCase::AcceptedStop)eq(2400,180);
    else if(printJob.presenting())eq(expectedDuringOutput,180);
}
void delayMilliseconds(unsigned delay);
}
Extruder fittedExtruder;
Extruder* Extruder::current=&fittedExtruder;
void Extruder::setHeatedBedTemperature(int value){assert(interruptsEnabled&&!value&&heatCuts>bedCuts);++bedCuts;}
void Extruder::setTemperatureForAllExtruders(int value){assert(interruptsEnabled&&!value&&bedCuts>hotendCuts);++hotendCuts;}
namespace GCodeInput {
void readFromSerial(){assert(interruptsEnabled&&printJob.commandsBlocked());++serialReads;rxPending=false;}
void serviceEmergencyInput(){assert(interruptsEnabled);}
bool peekCurrentCommand(){return rxPending;}
bool dispatchDeferred(){return false;}
}
namespace StepExecutor {bool queuedMotionMoving(){return queuedMoving;}}
bool PrintLine::hasLines(){return queueSlots!=0;}
bool PrintLine::directMoveActive(){return directActive;}
void PrintLine::stopDirectMove(){assert(!interruptsEnabled);directActive=false;}
void PrintLine::discardQueuedMoves(){assert(!interruptsEnabled);queueSlots=0;++discardedQueues;}
void ExtrusionOutput::startTimer(int16_t,uint8_t mask){assert(!interruptsEnabled);EXTRUDER_TIMSK=mask|_BV(EXTRUDER_OCIE);}
void ExtrusionOutput::stopTimer(){assert(!interruptsEnabled);EXTRUDER_TIMSK=0;}
namespace ExtruderEnablePins {
void write(uint8_t channel,bool value){
    assert(!interruptsEnabled&&channel==0&&!value&&!motorWake.readyFor(8));
    assert(extrusionOutput.blocked()&&!extrusionOutput.pendingSteps());++extruderPins;
}
}
void Printer::invalidatePanelJog(){
    assert(interruptsEnabled&&printJob.presenting()&&guardedMoves==2);
    assert(zMotion.motorSteps()==physicalZTarget&&xyMotion.motorSteps(Y_AXIS)==physicalYTarget);
    assert(zMotion.correctionCleared()&&!zMotion.compensationEnabled());
    assert(!queueSlots&&!directActive&&!extrusionOutput.pendingSteps());
    assertPhysical(0);currentSelection();++invalidatedJog;
}
static void recordEnable(unsigned pin,bool value) {
    assert(!interruptsEnabled&&!value&&invalidatedJog==1&&guardedMoves==2);
    const unsigned mask=pin==X_ENABLE_PIN?1:pin==Y_ENABLE_PIN?2:pin==Z_ENABLE_PIN?4:0;
    assert(mask&&!motorWake.readyFor(uint8_t(mask))&&!(disabledPins&mask));
    if(mask==1){assert(!disabledPins&&areAxisHomed());}
    if(mask==2){assert(disabledPins==1&&!isAxisHomed(X_AXIS)&&isAxisHomed(Y_AXIS));
        assert(!xyMotion.motorSteps(X_AXIS)&&!xyMotion.nominalSteps(X_AXIS)&&!cartesianPlanner.lastQueuedSteps(X_AXIS));}
    if(mask==4){assert(disabledPins==3&&!areAxisHomed()&&!isAxisHomed(Z_AXIS));}
    disabledPins|=mask;
}
static void recordStatus(const char* text) {
    assert(interruptsEnabled);
    if(text[0]=='o'){assert(printJob.presenting()&&!guardedMoves);++outputStatuses;}
    else if(text[0]=='s'&&text[2]=='e'){assert(invalidatedJog==1);++disabledStatuses;}
    else{assert(text[0]=='s'&&presentationCase==PresentationCase::AcceptedStop);++stopStatuses;}
}
namespace Commands {
enum class MotionWait {AllOutputs,QueueAndZ};
enum class PauseWait {Cancel,Resume};
bool waitForMotion(MotionWait,PauseWait);
enum FirmwareState {Processing,Paused};
void checkForPeriodicalActions(FirmwareState);
void serviceTemperatureTick(){assert(interruptsEnabled);}
void serviceStrainGauge(){
    assert(interruptsEnabled);
    const bool disabled=!zMotion.compensationEnabled();
    oldObservationNotReplaced();
    beginSenseOffsetService(clockNow);++pressureVisits;
    if(disabled){++cmpVisits;assertPhysical(0);}else assertPhysical(50);
    currentSelection();
}
void setFanSpeed(uint8_t value){assert(interruptsEnabled&&!value&&printJob.presenting());++fanCuts;}
void printCurrentPosition(){assert(interruptsEnabled);++positionReports;}
}
using Commands::Processing;
using Commands::Paused;

static void suppliedEBalanceProgress() {
    InterruptProtectedBlock lock;
    const int16_t pending=extrusionOutput.pendingSteps();
    assert(pending<0&&pending>=-2&&!extrusionOutput.blocked());
    // Supplied pending-balance progress after the actual Advance drain owner
    // creates the debt. No physical Timer0/STEP pulse is executed here.
    extrusionOutput.addSteps(1);++eVisits;
}
void Commands::checkForPeriodicalActions(FirmwareState state) {
    assert(interruptsEnabled&&state==Processing&&inactivity.waitActive()&&++periodicVisits<30);
    ++clockNow;
    if(printJob.finishing())preserveSelection();
    if(presentationCase==PresentationCase::AdmissionLost&&printJob.finishing())heatingDenied=true;
    serviceStrainGauge();
    if(queueSlots){--queueSlots;return;}
    if(directActive){directActive=false;return;}
    if(Printer::needsCMPwait()){
        InterruptProtectedBlock lock;
        const int32_t pending=zMotion.stepCorrection();assert(pending<0&&pending>=-3);
        ZMotion::finishPulse();return;
    }
    suppliedEBalanceProgress();
}
void HAL::delayMilliseconds(unsigned delay) {
    assert(interruptsEnabled&&delay==1&&Printer::needsCMPwait());
    InterruptProtectedBlock lock;
    assert(zMotion.stepCorrection()<0);ZMotion::finishPulse();++clockNow;
}
#include "cmp-wait.inc"
#include "wait.inc"
static void cleanupEPositions();
namespace {void retractForPresentation();}
#include "job-owner.inc"
#include "retract.inc"
#include "presentation.inc"
#include "stop-full.inc"
#include "e-cleanup.inc"
#include "extruder-disable.inc"
#include "idle.inc"

GuardedMoveResult PrintLine::runGuardedMoveTo(uint8_t axis,int32_t target,uint16_t rate,
                                             GuardedStop stop,GuardedMoveOwner owner) {
    assert(interruptsEnabled&&printJob.presenting()&&areAxisHomed()&&movementUnlocked());
    assert(!oldFrameActive&&stop==GuardedStop::Distance&&owner==GuardedMoveOwner::Presentation);
    assert(!zMotion.compensationEnabled()&&zMotion.correctionCleared()&&cmpVisits==3);
    currentSelection();
    if(guardedMoves==0){
        assert(axis==Z_AXIS&&target==physicalZTarget&&rate==11520);
        zMotion.setMotorReference(presentationCase==PresentationCase::ZLedgerMismatch?physicalZTarget-1:physicalZTarget);
    }else{
        assert(guardedMoves==1&&axis==Y_AXIS&&target==physicalYTarget&&rate==12800);
        assert(zMotion.motorSteps()==physicalZTarget);xyMotion.setMotorSteps(Y_AXIS,physicalYTarget);
    }
    ++guardedMoves;
    return {GuardedMoveStatus::PositionReached,target};
}

static void reset(PresentationCase selected) {
    assert(interruptsEnabled&&!stepHigh&&!inactivity.waitActive());
    {InterruptProtectedBlock lock;extrusionOutput=ExtrusionOutput{};EXTRUDER_TIMSK=0;}
    printJob=PrintJob{};printJob.admitPrintMotion();idleStatus.cancel();
    scan=prime=paused=blockAll=false;calibration=unlocked=true;heatingDenied=false;allowMovement();
    xyReferenceFlags=0;setXYHomed(xHomedMask,true);setXYHomed(yHomedMask,true);zMotion.setHomed(true);
    motorWake.reset();motorWake.afterAsserted(15,0);motorWake.service(27);unmarkAllSteppersDisabled();
    assert(areAxisHomed()&&movementUnlocked()&&motorWake.readyFor(15));
    zMotion.configureTravel(1280,200);zMotion.setScanInProgress(false);zMotion.clearScanAndCorrection();
    const bool stopped=selected==PresentationCase::AcceptedStop;
    initialZ=stopped?1280:256;
    {
        InterruptProtectedBlock lock;
        setXAxisSteps(stopped?320:160,stopped?2.0f:1.0f);
        setYAxisSteps(stopped?640:320,stopped?4.0f:2.0f);
        setZAxisSteps(initialZ,stopped?1.0f:0.2f);
        xyMotion.setMotorSteps(X_AXIS,(stopped?320:160)+3);
        xyMotion.setMotorSteps(Y_AXIS,(stopped?640:320)-4);
        xyMotion.transferJogToNominal(X_AXIS,3,0);xyMotion.transferJogToNominal(Y_AXIS,-4,0);
        zMotion.transferJogToNominal(2,0);zMotion.setMotorReference(initialZ+2);
        extruderDirect.restoreSettled(5);setEPositionMM(13.0f,0.25f);
        extrusionPlanner.restoreStepRemainder(0.25f);
    }
    moveTarget.setWorkOffsetMM(X_AXIS,3);moveTarget.setWorkOffsetMM(Y_AXIS,-4);moveTarget.setWorkOffsetMM(Z_AXIS,1);
    maxSoftEndstopSteps_[Y_AXIS]=selected==PresentationCase::InvalidY?3199:39040;
    observerRetired=false;
    {InterruptProtectedBlock lock;senseOffsetControl.discardObservationLocked();senseOffsetMinimum=FirstModelLayer{};}
    assert(decode({2400,180,true}));beginSenseOffsetSelection();
    eq(2400,180);assert(senseOffsetControl.setThresholdDigits(1600));
    {InterruptProtectedBlock lock;
     assert(senseOffsetControl.beginObservationLocked()&&senseOffsetControl.prepareObservationLocked());}
    preserveSelection();
    enableCMPnow();layers.resetTracking(1280);senseOffsetControl.resetWindow();
    assert(zOffset.setPersistentOffset({1280,-10},0,1280));seedSenseWindow(9);
    assert(senseOffsetControl.inLearningRange());
    assert(zOffset.setPersistentOffset({1280,-10},50,1280));assert(zOffset.effectiveSteps()==64);
    extrusionCompensation.publishRatio(1);extrusionCompensation.restoreRemainderUnits(17);
    layers.recordPlannedMove({100,true,true,true},1280);
    {
        InterruptProtectedBlock lock;
        zMotion.requestCorrection(3);
        for(int32_t pending=3;pending;--pending){assert(zMotion.stepCorrection()==pending);ZMotion::finishPulse();}
        extrusionOutput.setAdvanceEnabled(true);extrusionOutput.setLeadSteps(2);extrusionOutput.addSteps(-2);
        assert(!extrusionOutput.pendingSteps());
    }
    assert(!zMotion.correctionCleared()&&!Printer::needsCMPwait());
    presentationCase=selected;clockNow=1000;
    queueSlots=periodicVisits=pressureVisits=cmpVisits=eVisits=heatCuts=bedCuts=hotendCuts=fanCuts=guardedMoves=0;
    disabledPins=extruderPins=invalidatedJog=positionReports=errors=0;
    outputStatuses=disabledStatuses=stopStatuses=serialReads=discardedQueues=selectionResets=0;
    directActive=queuedMoving=oldFrameActive=rxPending=false;beforeLock=nullptr;locksUntilHook=0;
    correctionPulses=0;
    expectedDuringOutput=selected==PresentationCase::Completion||selected==PresentationCase::InvalidY||stopped?2400:1600;
    if(selected==PresentationCase::IdlePanel||selected==PresentationCase::ZLedgerMismatch)printJob.finishPrintMotion();
    else if(selected==PresentationCase::Completion||selected==PresentationCase::AdmissionLost||selected==PresentationCase::InvalidY){queueSlots=2;directActive=true;}
    if(stopped){
        queueSlots=2;queuedMoving=true;rxPending=true;oldFrameActive=true;
        // An admitted queued future target is ahead of the executed counters.
        cartesianPlanner.setAxisSteps(X_AXIS,8000);cartesianPlanner.setAxisSteps(Y_AXIS,16000);cartesianPlanner.setAxisSteps(Z_AXIS,6400);
        moveTarget.setMachineMM(X_AXIS,50);moveTarget.setMachineMM(Y_AXIS,100);moveTarget.setMachineMM(Z_AXIS,5);
        wobbleCorrection.setProfile({25,100,100,200});wobbleCorrection.update(323,1.0f,32000);
        assert(wobbleCorrection.offsetMM(X_AXIS)!=0&&wobbleCorrection.offsetMM(Y_AXIS)!=0);
    }
}
static void physicalEnd(bool disabled) {
    assert(interruptsEnabled&&!stepHigh&&!inactivity.waitActive());
    assertPhysical(0);assert(!zOffset.effectiveSteps()&&!senseOffsetControl.inLearningRange());
    {InterruptProtectedBlock lock;
     assert(!senseOffsetControl.takeObservationLocked()&&"presentation revived the old prepared result");}
    assert(!zMotion.compensationEnabled()&&zMotion.correctionCleared());
    assert(!extrusionCompensation.ratio()&&extrusionCompensation.remainderUnits()==17);
    assert(cmpVisits==3&&correctionPulses==3);
    assert(moveTarget.workOffsetMM(X_AXIS)==3&&moveTarget.workOffsetMM(Y_AXIS)==-4&&moveTarget.workOffsetMM(Z_AXIS)==1);
    if(disabled){
        assert(disabledPins==7&&extruderPins==1&&invalidatedJog==1&&disabledStatuses==1);
        assert(areAllSteppersDisabled()&&!movementUnlocked()&&!areAxisHomed()&&!motorWake.awakeMask());
        assert(!xyMotion.nominalSteps(X_AXIS)&&!xyMotion.nominalSteps(Y_AXIS)&&!zMotion.nominalSteps());
        assert(!xyMotion.motorSteps(X_AXIS)&&!xyMotion.motorSteps(Y_AXIS)&&!zMotion.motorSteps());
        for(uint8_t a=0;a<3;++a)assert(!cartesianPlanner.lastQueuedSteps(a)&&!moveTarget.machineMM(a));
        assert(!xyMotion.directPosition(X_AXIS).steps()&&!xyMotion.directPosition(Y_AXIS).steps());
        assert(!zMotion.directPosition().steps()&&!extruderDirect.steps()&&!moveTarget.machineMM(E_AXIS));
        assert(extrusionPlanner.stepRemainder()==0.25f&&extrusionOutput.blocked());
        assert(!layers.currentLayerSteps()&&!layers.previousLayerSteps()&&layers.fadeStartSteps()==1280);
        assert(idleStatus.poll(clockNow+500)==IdleStatus::Transition::Waiting);
        assert(idleStatus.poll(clockNow+501)==IdleStatus::Transition::Ready);
    }else{
        assert(!disabledPins&&!extruderPins&&!invalidatedJog&&!disabledStatuses);
        assert(!areAllSteppersDisabled()&&movementUnlocked()&&areAxisHomed());
        assert(zMotion.nominalSteps()==initialZ&&layers.currentLayerSteps()==100);
        assert(idleStatus.poll(clockNow+501)==IdleStatus::Transition::Waiting);
    }
}
static void ordinaryCases() {
    for(const auto selected:{PresentationCase::IdlePanel,PresentationCase::Completion,
                            PresentationCase::AdmissionLost,PresentationCase::InvalidY,PresentationCase::ZLedgerMismatch}){
        reset(selected);
        const bool panel=selected==PresentationCase::IdlePanel||selected==PresentationCase::ZLedgerMismatch;
        if(panel){
            assert(printJob.requestPresentation());preserveSelection();
            printJob.service(clockNow);assert(printJob.outputRequested()&&!heatCuts&&!guardedMoves&&!selectionResets);
            printJob.servicePendingOutput(clockNow);
        }else printJob.finishAndPresent();
        const bool admitted=selected==PresentationCase::Completion||selected==PresentationCase::InvalidY;
        const bool disabled=selected==PresentationCase::IdlePanel||selected==PresentationCase::Completion;
        assert(selectionResets==unsigned(admitted)&&eVisits==2);
        assert(!queueSlots&&!directActive&&!extrusionOutput.pendingSteps());
        if(selected==PresentationCase::AdmissionLost){
            assert(printJob.isPrinting()&&heatingDenied&&!heatCuts&&!fanCuts&&!guardedMoves&&!cmpVisits&&!correctionPulses);
            assert(zMotion.compensationEnabled()&&!zMotion.correctionCleared()&&areAxisHomed());
            assertPhysical(50);preserveSelection();
            std::puts("Task0043 presentation P3 lost tail admission: no boundary, P1600 preserved, no park PASS");
            continue;
        }
        assert(printJob.isIdle()&&heatCuts==1&&bedCuts==1&&hotendCuts==1&&fanCuts==1&&outputStatuses==1);
        assert(guardedMoves==(disabled?2U:selected==PresentationCase::ZLedgerMismatch?1U:0U));
        assert(errors==unsigned(!disabled));physicalEnd(disabled);
        if(admitted)newSelection();else preserveSelection();
        if(selected==PresentationCase::IdlePanel)std::puts("Task0043 presentation P1 idle panel: actual park/shutdown, P1600 preserved PASS");
        if(selected==PresentationCase::Completion)std::puts("Task0043 presentation P2 completion: actual tail/park/shutdown, one P2400 boundary PASS");
        if(selected==PresentationCase::InvalidY)std::puts("Task0043 presentation P4 invalid park target: no axis move, accepted P2400 boundary retained PASS");
        if(selected==PresentationCase::ZLedgerMismatch)std::puts("Task0043 presentation P5 mismatched Z motor: no Y/shutdown, P1600 preserved PASS");
    }
}
static void acceptedStop() {
    reset(PresentationCase::AcceptedStop);stopPrint();
    assert(selectionResets==1&&printJob.stopBraking()&&heatCuts==1&&bedCuts==1&&hotendCuts==1);
    assert(!guardedMoves&&!discardedQueues&&queueSlots==2&&oldFrameActive);eq(2400,180);
    printJob.service(clockNow);assert(printJob.stopBraking()&&!extrusionOutput.pendingSteps());
    queuedMoving=false;printJob.service(clockNow);assert(printJob.stopBraking()&&extrusionOutput.pendingSteps()==-2);
    suppliedEBalanceProgress();printJob.service(clockNow);assert(printJob.stopBraking()&&extrusionOutput.pendingSteps()==-1);
    suppliedEBalanceProgress();printJob.service(clockNow);
    assert(!printJob.stopBraking()&&printJob.commandsBlocked()&&extrusionOutput.blocked()&&discardedQueues==1&&!queueSlots);
    assert(cartesianPlanner.lastQueuedSteps(X_AXIS)==320&&cartesianPlanner.lastQueuedSteps(Y_AXIS)==640&&cartesianPlanner.lastQueuedSteps(Z_AXIS)==1280);
    assert(moveTarget.machineMM(X_AXIS)==2&&moveTarget.machineMM(Y_AXIS)==4&&moveTarget.machineMM(Z_AXIS)==1&&!moveTarget.machineMM(E_AXIS));
    assert(xyMotion.nominalSteps(X_AXIS)==320&&xyMotion.nominalSteps(Y_AXIS)==640&&zMotion.nominalSteps()==1280);
    assert(!wobbleCorrection.offsetMM(X_AXIS)&&!wobbleCorrection.offsetMM(Y_AXIS));
    assert(positionReports==1&&stopStatuses==1&&selectionResets==1&&eVisits==2);
    clockNow+=2000;printJob.service(clockNow);assert(printJob.commandsBlocked()&&!guardedMoves);
    ++clockNow;printJob.service(clockNow);
    clockNow+=2999;printJob.service(clockNow);
    assert(printJob.commandsBlocked()&&!guardedMoves&&oldFrameActive&&selectionResets==1);
    // The existing outer-loop boundary is supplied; ordinary nested service
    // above never dispatches the reserved physical presentation.
    oldFrameActive=false;printJob.servicePendingOutput(clockNow);
    assert(printJob.isIdle()&&!printJob.hostCommandsBlocked()&&guardedMoves==2&&selectionResets==1);
    assert(heatCuts==2&&bedCuts==2&&hotendCuts==2&&fanCuts==1&&!errors&&serialReads==6);
    assert(positionReports==4&&outputStatuses==1);physicalEnd(true);newSelection();
    std::puts("Task0043 presentation P6 accepted Stop: actual full tail/resync/outer park, one P2400 boundary PASS");
}
int main(){
    ordinaryCases();acceptedStop();
    std::puts("Task0043 actual presentation: 6 directed caller/physical-cleanup cases; cold retract and finite motor/E-balance inputs PASS");
}
