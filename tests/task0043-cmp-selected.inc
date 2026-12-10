// Selected single-P/one-shot composition with the same actual CMP, Z-home
// prefix and pressure-service fragments as the historical comparison.
// Full homeAxis/presentObject outcomes and first-actual-layer admission are
// separate owner compositions; this replay retains the nominal/fade gate.
enum class RecognitionState { Collecting, Prepared, Applied };
static bool finishSelected(bool admitted,int16_t p){
    InterruptProtectedBlock lock;return senseOffsetControl.finishPresetLocked(admitted,p);
}
static void resetSelected(RecognitionState state=RecognitionState::Applied){
    assert(interruptsEnabled&&!beforeLock);
    assert(!finishSelected(false,0));
    // Fresh test case only. No physical event below resets a selection epoch.
    senseOffsetControl.resetSelection();decode({2400,180,false,true});
    eq(2400,180);saved(2400,180);
    if(state==RecognitionState::Applied){
        assert(senseOffsetControl.beginPreset()&&senseOffsetControl.preparePreset()&&finish());
        eq(1500,180);saved(2400,180);
    }
    senseOffsetControl.setThresholdDigits(1600);
    if(state!=RecognitionState::Applied){
        assert(senseOffsetControl.beginPreset());
        if(state==RecognitionState::Prepared)assert(senseOffsetControl.preparePreset());
    }
    scan=prime=paused=blockAll=false;calibration=unlocked=true;
    printJob=PrintJob{};printJob.admitPrintMotion();
    senseOffsetControl.resetWindow();zMotion.setHomed(true);zMotion.setNominalSteps(256);
    zMotion.resetDirectPosition();enableCMPnow();assert(zMotion.compensationEnabled());
    layers.resetTracking(1280);zMotion.clearScanAndCorrection();
    assert(zOffset.setPersistentOffset({1280,-10},0,1280));extrusionCompensation.reset();
    eq(1600,180);saved(2400,180);
}
static void consumedAfterCleanup(){
    assert(!senseOffsetControl.beginPreset());
    assert(!finishSelected(false,0));
    assert(!senseOffsetControl.beginPreset()&&"consumed CMP cleanup rearmed recognition");
    eq(1600,180);saved(2400,180);
}
static void selectedContextLoss(){
    unsigned cases=0;
    for(RecognitionState state:{RecognitionState::Collecting,RecognitionState::Prepared,RecognitionState::Applied})
    for(bool home:{false,true}){
        resetSelected(state);sample(9);assertPhysical(0);assert(senseOffsetControl.inLearningRange());
        assert(zOffset.setPersistentOffset({1280,-10},50,1280));assert(zOffset.effectiveSteps()==64);
        zMotion.requestCorrection(27);zMotion.requestDirectMove(7);
        extrusionCompensation.publishRatio(1);extrusionCompensation.restoreRemainderUnits(17);
        layers.recordPlannedMove({100,true,true,true},1280);
        assert(layers.currentLayerSteps()==100&&layers.fadeStartSteps()==100);
        if(home)beginZHome();else disableCMPnow();
        assert(senseOffsetControl.limits().thresholdDigits==1600&&"selected P survives physical context loss");
        eq(1600,180);saved(2400,180);
        assert(!zMotion.compensationEnabled()&&!zMotion.correctionTarget()&&extrusionCompensation.ratio()==0);
        assert(!senseOffsetControl.inLearningRange()&&!senseOffsetControl.beginPreset()&&!senseOffsetControl.preparePreset());
        if(home){
            assert(!zMotion.isHomed()&&!zMotion.directPosition().remaining()&&!extrusionCompensation.remainderUnits());
            assert(layers.currentLayerSteps()==0&&layers.previousLayerSteps()==0&&layers.fadeStartSteps()==1280);
            assertPhysical(0);assert(zOffset.effectiveSteps()==0);
        }else{
            assert(zMotion.isHomed()&&zMotion.directPosition().remaining()==7&&extrusionCompensation.remainderUnits()==17);
            assert(layers.currentLayerSteps()==100&&layers.fadeStartSteps()==100);
            assertPhysical(50);assert(zOffset.effectiveSteps()==64);
        }
        // Even a visit with no ADC sample due owns the physical/window clear.
        serviceSenseOffset(false,0,{false,false});
        assert(senseOffsetControl.limits().thresholdDigits==1600&&"selected P survives no-CMP service");
        eq(1600,180);saved(2400,180);assertPhysical(0);assert(zOffset.effectiveSteps()==0);
        assert(!senseOffsetControl.inLearningRange());
        if(state==RecognitionState::Applied)consumedAfterCleanup();
        else{
            assert(!finishSelected(true,2500));eq(1600,180);saved(2400,180);
            assert(senseOffsetControl.beginPreset()&&senseOffsetControl.preparePreset());
            assert(finishSelected(true,1700));eq(1700,180);saved(2400,180);
            assert(!senseOffsetControl.beginPreset());
        }
        assert(interruptsEnabled);++cases;
    }
    assert(cases==6);
    std::printf("Task0043 selected CMP: %u collecting/prepared/applied physical context and cleanup cases PASS\n",cases);
}
static void selectedNoSampleService(){
    resetSelected();disableCMPnow();
    assert(zOffset.setPersistentOffset({1280,-10},50,1280));
    // Supply a stale window after CMP closure to isolate the service's own
    // no-sample reset from the preceding CMP transaction's reset.
    for(unsigned i=0;i<9;++i)
        assert(!senseOffsetControl.observe(3000,0,senseOffsetControl.limits()));
    assert(senseOffsetControl.inLearningRange());
    serviceSenseOffset(false,0,{false,false});
    assert(senseOffsetControl.limits().thresholdDigits==1600&&"selected P survives no-CMP service");
    assertPhysical(0);assert(zOffset.effectiveSteps()==0&&!senseOffsetControl.inLearningRange());
    consumedAfterCleanup();enableCMPnow();sample(9);assertPhysical(0);
    sample();assert(zOffset.senseMicrometers()>0);consumedAfterCleanup();
    std::puts("Task0043 selected CMP no-sample service: physical/window clear and consumed selection retained PASS");
}
static void selectedPublicationFences(){
    unsigned cases=0;
    resetSelected();sample(9);assertPhysical(0);assert(senseOffsetControl.inLearningRange());
    disableCMPnow();enableCMPnow();sample();assertPhysical(0);sample(9);
    assert(zOffset.senseMicrometers()>0);consumedAfterCleanup();++cases;
    for(RecognitionState state:{RecognitionState::Prepared,RecognitionState::Applied}){
        resetSelected(state);sample(9);assertPhysical(0);
        // Same directed pre-commit lock boundary as the historical replay.
        beforeLock=+[]{disableCMPnow();enableCMPnow();};locksUntilHook=3;
        sample();assert(!beforeLock&&zMotion.compensationEnabled());assertPhysical(0);
        eq(1600,180);saved(2400,180);
        if(state==RecognitionState::Applied)consumedAfterCleanup();
        else{
            assert(!finishSelected(true,2500));eq(1600,180);
            assert(senseOffsetControl.beginPreset()&&senseOffsetControl.preparePreset());
            assert(finishSelected(true,1700));
        }
        ++cases;
    }
    resetSelected();assert(zOffset.setPersistentOffset({1280,-10},50,1280));
    senseOffsetControl.publishStoredLimits(2400,25);sample(20);
    assertPhysical(50);assert(zOffset.effectiveSteps()==64);eq(1600,25);saved(2400,25);
    assert(!senseOffsetControl.beginPreset()&&!finishSelected(false,0)&&!senseOffsetControl.beginPreset());++cases;
    assert(cases==4);
    std::printf("Task0043 selected CMP: %u off/on, publication ABA and lowered cap controls PASS\n",cases);
}
int main(){selectedContextLoss();selectedNoSampleService();selectedPublicationFences();}
