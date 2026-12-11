// Installed observation/selection owners with actual CMP and Z-home reset.
// Seeded history is explicit prior state; this replay never claims ADC learning.
#include "lifecycle.inc"
enum class ObservationState { Collecting, Prepared };
static void resetSelected(ObservationState state=ObservationState::Prepared,int16_t p=1600,int16_t cap=180){
    assert(interruptsEnabled&&!beforeLock);
    observerRetired=false;
    {InterruptProtectedBlock lock;senseOffsetControl.discardObservationLocked();senseOffsetMinimum=FirstModelLayer{};}
    scan=prime=paused=blockAll=false;calibration=unlocked=true;
    printJob=PrintJob{};printJob.admitPrintMotion();
    zMotion.setHomed(true);zMotion.setNominalSteps(256);zMotion.resetDirectPosition();
    enableCMPnow();assert(zMotion.compensationEnabled());
    layers.resetTracking(1280);zMotion.clearScanAndCorrection();
    assert(zOffset.setPersistentOffset({1280,-10},0,1280));extrusionCompensation.reset();
    assert(decode({2400,cap,true}));beginSenseOffsetSelection();
    assert(senseOffsetControl.setThresholdDigits(p));
    {InterruptProtectedBlock lock;
     senseOffsetControl.takeNumericResetLocked();
     assert(senseOffsetControl.beginObservationLocked());
     if(state==ObservationState::Prepared)assert(senseOffsetControl.prepareObservationLocked());}
    eq(p,cap);saved(2400,cap);
}
static void oldObservationUnavailable(){
    InterruptProtectedBlock lock;
    if(!observerRetired)
        assert(!senseOffsetControl.beginObservationLocked()&&"CMP context cleanup reopened an old observation");
    assert(!senseOffsetControl.prepareObservationLocked());
}
static void selectedContextLoss(){
    unsigned cases=0;
    for(auto state:{ObservationState::Collecting,ObservationState::Prepared})
    for(int16_t p:{500,1600,11000})for(int16_t cap:{1,180,300})for(bool home:{false,true}){
        resetSelected(state,p,cap);seedSenseWindow(9);
        assertPhysical(0);assert(senseOffsetControl.inLearningRange());
        assert(zOffset.setPersistentOffset({1280,-10},50,1280));assert(zOffset.effectiveSteps()==64);
        zMotion.requestCorrection(27);zMotion.requestDirectMove(7);
        extrusionCompensation.publishRatio(1);extrusionCompensation.restoreRemainderUnits(17);
        layers.recordPlannedMove({100,true,true,true},1280);
        assert(layers.currentLayerSteps()==100&&layers.fadeStartSteps()==100);
        if(home)beginZHome();else disableCMPnow();
        assert(senseOffsetControl.limits().thresholdDigits==p&&"selected P survives physical context loss");
        eq(p,cap);saved(2400,cap);
        assert(!zMotion.compensationEnabled()&&!zMotion.correctionTarget()&&extrusionCompensation.ratio()==0);
        assert(!senseOffsetControl.inLearningRange());oldObservationUnavailable();
        if(home){
            assert(!zMotion.isHomed()&&!zMotion.directPosition().remaining()&&!extrusionCompensation.remainderUnits());
            assert(layers.currentLayerSteps()==0&&layers.previousLayerSteps()==0&&layers.fadeStartSteps()==1280);
            assertPhysical(0);assert(zOffset.effectiveSteps()==0);
        }else{
            assert(zMotion.isHomed()&&zMotion.directPosition().remaining()==7&&extrusionCompensation.remainderUnits()==17);
            assert(layers.currentLayerSteps()==100&&layers.fadeStartSteps()==100);
            assertPhysical(50);assert(zOffset.effectiveSteps()==64);
        }
        // Waiting ADC still reaches the installed foreground physical reset.
        beginSenseOffsetService(1000);
        assert(senseOffsetControl.limits().thresholdDigits==p&&"selected P survives no-CMP service");
        eq(p,cap);saved(2400,cap);assertPhysical(0);assert(zOffset.effectiveSteps()==0);
        assert(observerRetired&&!senseOffsetControl.inLearningRange()&&!senseOffsetControl.hasNumericHistory());
        {InterruptProtectedBlock lock;
         assert(!senseOffsetControl.takeObservationLocked()&&"CMP cleanup revived the old prepared result");}
        assert(interruptsEnabled);++cases;
    }
    assert(cases==36);
    std::printf("Task0043 installed CMP: %u collecting/prepared, positive-domain and physical reset cases PASS\n",cases);
}
static void selectedNoSampleService(){
    resetSelected();disableCMPnow();
    assert(zOffset.setPersistentOffset({1280,-10},50,1280));
    // Deliberately seed late numeric history after the CMP transaction, so the
    // no-sample service must close visibility and schedule its own retirement.
    seedSenseWindow(9);assert(senseOffsetControl.inLearningRange());
    beginSenseOffsetService(1000);
    assert(senseOffsetControl.limits().thresholdDigits==1600&&"selected P survives no-CMP service");
    assertPhysical(0);assert(!zOffset.effectiveSteps()&&!senseOffsetControl.inLearningRange());
    oldObservationUnavailable();
    beginSenseOffsetService(1001);
    assert(observerRetired&&!senseOffsetControl.hasNumericHistory());
    {InterruptProtectedBlock lock;assert(!senseOffsetControl.takeObservationLocked());}
    eq(1600,180);saved(2400,180);
    std::puts("Task0043 installed CMP no-sample service: physical/window clear, exact retirement and P preserved PASS");
}
static void selectedPublicationFences(){
    for(auto state:{ObservationState::Collecting,ObservationState::Prepared}){
        resetSelected(state);seedSenseWindow(9);
        // Immediate off/on ABA cannot restore the old owner's authority.
        disableCMPnow();enableCMPnow();assert(zMotion.compensationEnabled());
        assert(!senseOffsetControl.inLearningRange());oldObservationUnavailable();
        beginSenseOffsetService(1000);
        assert(observerRetired&&!senseOffsetControl.hasNumericHistory());
        {InterruptProtectedBlock lock;assert(!senseOffsetControl.takeObservationLocked());}
        eq(1600,180);saved(2400,180);assertPhysical(0);
    }
    resetSelected();assert(zOffset.setPersistentOffset({1280,-10},50,1280));
    assert(senseOffsetControl.publishStoredLimits(2400,25));
    const auto increment=zOffset.prepareSenseIncrement(25,senseOffsetControl.limits().maxMicrometers,1280);
    {InterruptProtectedBlock lock;zOffset.applySenseIncrement(increment);}
    assert(zOffset.senseMicrometers()==50&&"lowered cap withdrew existing clearance");
    beginSenseOffsetService(1000);assertPhysical(50);assert(zOffset.effectiveSteps()==64);
    eq(1600,25);saved(2400,25);
    std::puts("Task0043 installed CMP off/on ABA, retired result and lowered-cap preservation PASS");
}
static void decodedDefaults(){
    unsigned cases=0;
    for(bool overrideP:{false,true})for(int16_t p:{500,7500,11000})
    for(int16_t cap:{1,180,300})for(bool digitZ:{false,true}){
        resetSelected();
        if(!overrideP)beginSenseOffsetSelection();
        {InterruptProtectedBlock lock;senseOffsetControl.discardObservationLocked();
         senseOffsetControl.takeNumericResetLocked();
         assert(senseOffsetControl.beginObservationLocked()&&senseOffsetControl.prepareObservationLocked());}
        assert(decode({p,cap,digitZ}));
        {InterruptProtectedBlock lock;assert(!senseOffsetControl.takeObservationLocked());}
        eq(overrideP?1600:p,cap);saved(p,cap);assert(digitCompensation.enabled==digitZ);
        beginSenseOffsetSelection();eq(p,cap);++cases;
    }
    for(const Decoder d: {Decoder{0,180,false},Decoder{499,180,false},Decoder{11001,180,false},
                          Decoder{2400,0,false},Decoder{2400,301,false}}){
        resetSelected();seedSenseWindow(9);
        assert(!decode(d));eq(1600,180);saved(2400,180);
        assert(digitCompensation.enabled&&senseOffsetControl.inLearningRange());
        {InterruptProtectedBlock lock;assert(senseOffsetControl.takeObservationLocked());}
        ++cases;
    }
    resetSelected();assert(printJob.beginCompletion());
    assert(printJob.isPrinting()&&printJob.finishing()&&!printJob.commandsBlocked());
    eq(1600,180);saved(2400,180);
    {InterruptProtectedBlock lock;assert(senseOffsetControl.takeObservationLocked());}
    std::printf("Task0043 installed decoder: %u valid/invalid stored pairs; FinishingPrint retains printing and selection PASS\n",cases);
}
int main(){selectedContextLoss();selectedNoSampleService();selectedPublicationFences();decodedDefaults();}
