// Full actual Z-home body and actual reference/CMP-wait owners. The queue
// seam supplies finite motor/endstop outcomes, never the final homed result.
// PrintJob Stop/terminal injections isolate the final publication guard.
// An accepted user Stop resets selection in its separate actual owner;
// that owner is not executed here (covered by the 496 caller cases).
#include "z-correction.inc"
enum class HomeCase { Success, MissingContact, BlockedRelease, MissingRetest, LateStop, LateTerminal };
static HomeCase homeCase;
static unsigned moves, emergencyVisits, thermalVisits, pressureVisits, delayVisits, servicePhase, uiVisits;
static unsigned latePublications;
static uint32_t clockNow;
static void checkSelection(){
    assert(senseOffsetControl.limits().thresholdDigits==1600&&"selected P survives full Z home");
    eq(1600,180);saved(2400,180);
    InterruptProtectedBlock lock;
    if(!observerRetired)
        assert(!senseOffsetControl.beginObservationLocked()
               &&"full Z context cleanup reopened an old observation");
    assert(!senseOffsetControl.prepareObservationLocked());
}
namespace GCodeInput {
void serviceEmergencyInput(){
    assert(interruptsEnabled&&servicePhase==0&&emergencyVisits<3);
    assert(!Printer::areAxisHomed()&&!Printer::isAxisHomed(Z_AXIS));
    assert(Printer::isAxisHomed(X_AXIS)&&Printer::isAxisHomed(Y_AXIS));
    assert(!Printer::zMotion.compensationEnabled());
    ++emergencyVisits;servicePhase=1;
}
}
namespace Commands {
void serviceTemperatureTick(){assert(interruptsEnabled&&servicePhase==1);++thermalVisits;servicePhase=2;}
void serviceStrainGauge(){
    assert(interruptsEnabled&&servicePhase==2&&!moves);
    assert(zMotion.directPosition().remaining()==7&&extrusionCompensation.remainderUnits()==17);
    assert(layers.currentLayerSteps()==100&&layers.fadeStartSteps()==100);
    if(!pressureVisits)assertPhysical(50);
    checkSelection();
    beginSenseOffsetService(clockNow);
    assertPhysical(0);assert(zOffset.effectiveSteps()==0&&!senseOffsetControl.inLearningRange());
    checkSelection();++pressureVisits;servicePhase=3;
}
}
namespace HAL {
uint32_t timeInMilliseconds(){return clockNow;}
void delayMilliseconds(unsigned delay){
    assert(interruptsEnabled&&delay==1&&servicePhase==3&&delayVisits<3);
    InterruptProtectedBlock lock;
    // Supplied Timer1 service opportunity, real correction-step/ledger code.
    assert(zMotion.stepCorrection()==-3+int32_t(delayVisits));ZMotion::finishPulse();
    ++delayVisits;++clockNow;servicePhase=0;
}
}
#include "cmp-wait.inc"
static void recordHomeUi(const char* text){
    assert(interruptsEnabled);
    if(*text)assert(!uiVisits);
    else assert(uiVisits==1&&Printer::areAxisHomed());
    ++uiVisits;
}
#define UI_STATUS_UPD(text) recordHomeUi(text)
static void cutAtPublication(){
    assert(interruptsEnabled&&moves==4&&minSwitchClosed&&!Printer::zMotion.isHomed());
    InterruptProtectedBlock lock;
    assert(Printer::printJob.isPrinting());
    if(homeCase==HomeCase::LateStop)assert(Printer::printJob.beginStop());
    else{assert(homeCase==HomeCase::LateTerminal);assert(Printer::printJob.beginMotionEmergency());}
    ++latePublications;
}
bool Printer::queueRelativeMMCoordinates(float x,float y,float z,float e,float speed,bool wait,QueueMoveMode mode){
    assert(interruptsEnabled&&!x&&!y&&!e&&wait&&z&&moves<11);
    assert(emergencyVisits==3&&thermalVisits==3&&pressureVisits==3&&delayVisits==3&&!servicePhase);
    assert(!areAxisHomed()&&!zMotion.isHomed()&&zMotion.correctionCleared());
    assert(!zMotion.directPosition().remaining()&&!extrusionCompensation.remainderUnits());
    assert(layers.currentLayerSteps()==0&&layers.previousLayerSteps()==0&&layers.fadeStartSteps()==1280);
    assertPhysical(0);checkSelection();
    ++moves;
    if(moves==1){
        assert(std::fabs(z+201.0f)<0.00001f&&speed==5&&mode==QueueMoveMode::HomingToEndstop);
        minSwitchClosed=homeCase!=HomeCase::MissingContact;
        zMotion.setMotorReference(minSwitchClosed?0:-640);
    }else if(homeCase==HomeCase::BlockedRelease){
        assert(z==0.1f&&speed==1.25f&&mode==QueueMoveMode::Homing);
        assert(minSwitchClosed&&zMotion.motorSteps()==0); // supplied stuck release
    }else if(moves==2){
        assert(z==0.1f&&speed==1.25f&&mode==QueueMoveMode::Homing);
        minSwitchClosed=false;zMotion.setMotorReference(128);
    }else if(moves==3){
        assert(z==0.5f&&speed==0.5f&&mode==QueueMoveMode::Homing);
        assert(!minSwitchClosed);zMotion.setMotorReference(768);
    }else{
        assert(moves==4&&std::fabs(z+1.1f)<0.00001f&&speed==0.25f&&mode==QueueMoveMode::HomingToEndstop);
        minSwitchClosed=homeCase!=HomeCase::MissingRetest;
        zMotion.setMotorReference(minSwitchClosed?-1:-640);
        if(homeCase==HomeCase::LateStop||homeCase==HomeCase::LateTerminal){
            // No intervening simulated lock: this fires in the actual final
            // homeZAxis publication lock, after the successful contact check.
            beforeLock=cutAtPublication;locksUntilHook=1;
        }
    }
    return true; // queue result supplied; actual source checks each endstop
}
#include "full-home-source.inc"
static void resetHome(HomeCase selected){
    assert(interruptsEnabled&&!beforeLock&&!stepHigh);
    observerRetired=false;
    {InterruptProtectedBlock lock;senseOffsetControl.discardObservationLocked();senseOffsetMinimum=FirstModelLayer{};}
    assert(decode({2400,180,true}));beginSenseOffsetSelection();
    eq(2400,180);assert(senseOffsetControl.setThresholdDigits(1600));
    {InterruptProtectedBlock lock;
     assert(senseOffsetControl.beginObservationLocked()&&senseOffsetControl.prepareObservationLocked());}
    checkSelection();
    scan=prime=paused=blockAll=false;calibration=unlocked=true;
    printJob=PrintJob{};printJob.admitPrintMotion();
    xyReferenceFlags=0;setXYHomed(xHomedMask,true);setXYHomed(yHomedMask,true);zMotion.setHomed(true);
    assert(isAxisHomed(X_AXIS)&&isAxisHomed(Y_AXIS)&&isAxisHomed(Z_AXIS)&&areAxisHomed());
    motorWake.reset();motorWake.afterAsserted(4,0);motorWake.service(27);assert(zStepperEnabled());
    zMotion.configureTravel(1280,200);zMotion.setScanInProgress(false);zMotion.clearScanAndCorrection();
    zMotion.resetDirectPosition();setZAxisSteps(256,0.2f);zMotion.setMotorReference(256);
    minSwitchClosed=directionPositive=false;stepRises=0;
    enableCMPnow();assert(zMotion.compensationEnabled());
    layers.resetTracking(1280);senseOffsetControl.resetWindow();
    assert(zOffset.setPersistentOffset({1280,-10},0,1280));seedSenseWindow(9);
    assertPhysical(0);assert(senseOffsetControl.inLearningRange());
    assert(zOffset.setPersistentOffset({1280,-10},50,1280));assert(zOffset.effectiveSteps()==64);
    extrusionCompensation.publishRatio(1);extrusionCompensation.restoreRemainderUnits(17);
    zMotion.requestDirectMove(7);layers.recordPlannedMove({100,true,true,true},1280);
    zMotion.requestCorrection(3);
    for(int32_t pending=3;pending>0;--pending){
        InterruptProtectedBlock lock;assert(zMotion.stepCorrection()==pending);ZMotion::finishPulse();
    }
    assert(stepRises==3&&zMotion.motorSteps()==259&&!zMotion.correctionCleared());
    homeCase=selected;clockNow=1000;
    moves=emergencyVisits=thermalVisits=pressureVisits=delayVisits=servicePhase=uiVisits=latePublications=0;
    locksUntilHook=0;
}
int main(){
    struct Expected {HomeCase which;const char* name;unsigned moves;int32_t motor;bool homed;};
    const Expected cases[]={
        {HomeCase::Success,"success",4,0,true},
        {HomeCase::MissingContact,"missing-contact",1,-640,false},
        {HomeCase::BlockedRelease,"blocked-release",11,0,false},
        {HomeCase::MissingRetest,"missing-retest",4,-640,false},
        {HomeCase::LateStop,"injected-stop-phase/reference-rejected",4,-1,false},
        {HomeCase::LateTerminal,"injected-terminal/reference-rejected",4,-1,false},
    };
    unsigned count=0,totalMoves=0;
    for(const auto& expected:cases){
        resetHome(expected.which);Printer::homeZAxis();
        assert(interruptsEnabled&&!beforeLock&&!stepHigh&&!servicePhase);
        assert(moves==expected.moves&&zMotion.motorSteps()==expected.motor);
        assert(bool(isAxisHomed(Z_AXIS))==expected.homed&&areAxisHomed()==expected.homed);
        assert(isAxisHomed(X_AXIS)&&isAxisHomed(Y_AXIS));
        assert(zMotion.nominalSteps()==(expected.homed?0:256));
        assert(cartesianPlanner.lastQueuedSteps(Z_AXIS)==(expected.homed?0:256));
        assert(moveTarget.machineMM(Z_AXIS)==(expected.homed?0.0f:0.2f));
        assert(!zMotion.compensationEnabled()&&zMotion.correctionCleared()&&!zMotion.directPosition().remaining());
        assert(extrusionCompensation.ratio()==0&&!extrusionCompensation.remainderUnits());
        assert(layers.currentLayerSteps()==0&&layers.previousLayerSteps()==0&&layers.fadeStartSteps()==1280);
        assertPhysical(0);assert(zOffset.effectiveSteps()==0&&!senseOffsetControl.inLearningRange());
        assert(emergencyVisits==3&&thermalVisits==3&&pressureVisits==3&&delayVisits==3&&stepRises==6);
        const bool late=expected.which==HomeCase::LateStop||expected.which==HomeCase::LateTerminal;
        assert(latePublications==unsigned(late)&&uiVisits==unsigned(expected.homed?2:1));
        assert(printJob.commandsBlocked()==late);
        assert(printJob.stopBraking()==(expected.which==HomeCase::LateStop));
        assert(printJob.motionEmergencyPending()==(expected.which==HomeCase::LateTerminal));
        checkSelection();
        {InterruptProtectedBlock lock;
         assert(!senseOffsetControl.takeObservationLocked()&&"full Z home revived a prepared old observation");}
        std::printf("Task0043 full Z home %s: moves=%u CMP-visits=%u homed=%u P=1600 consumed PASS\n",expected.name,moves,pressureVisits,unsigned(expected.homed));
        ++count;totalMoves+=moves;
    }
    assert(count==6&&totalMoves==28);
    std::puts("Task0043 full Z home: 6 actual-body/reference/CMP-wait cases, 28 supplied queue outcomes PASS");
}
