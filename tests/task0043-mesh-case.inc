// The real profile has 100 steps of relief over 100mm in X, no Y
// variation. At 100steps/mm the independently expected depth is x/100.
static void task0043MeshLineage() {
    using State=SettleFence::State;
    auto& fence=task0043Fence;
    reset(50);Printer::layers.resetTracking(100);
    fence=SettleFence{};
    assert(lineageMesh.begin({1,2,2,{128000,0}}));
    const uint16_t words[]={0,100,0,100,0,0,100,100};
    for(uint16_t i=0;i<8;++i)assert(lineageMesh.word(i,words[i]));
    assert(lineageMesh.finish());lineageMesh.publishVerifiedGeometry(1);
    assert(lineageMesh.available()&&lineageMesh.highestZSteps()==100&&lineageMesh.lowestZSteps()==0);
    useLineageMesh=true;Printer::xyMotion.x=0;Printer::xyMotion.y=5000;
    ZOffset offset;
    assert(offset.setPersistentOffset({128000,0},100.0f));
    Printer::zOffset.steps=offset.effectiveSteps();
    recalculateZCompensation();
    assert(zMotion.correctionTarget()==100&&Printer::extrusionCompensation.ratio()==0);
    settleCorrection();assert(motorPosition==150&&zMotion.task0043CorrectionSettled());
    const int initialPulses=pulseCount;
    // Logical +20um = +2 steps; movement along the slope changes shape
    // by -2. New complete target is numerically equal to the old target.
    offset.applySenseIncrement(offset.prepareSenseIncrement(20,300,100.0f));
    assert(offset.senseMicrometers()==20&&offset.effectiveSteps()==102);
    Printer::zOffset.steps=offset.effectiveSteps();fence.arm(offset.effectiveSteps());
    fence.observe(100,true);assert(fence.state==State::Publish&&!fence.fresh(101));
    Printer::xyMotion.x=200;
    assert(lineageMesh.shapeCorrectionAt(200,5000)==-2);
    const auto publications=task0043Publications;
    recalculateZCompensation();fence.observe(101,true);
    assert(task0043Publications==publications+1&&zMotion.correctionTarget()==100);
    assert(fence.state==State::Fresh&&zMotion.task0043CorrectionSettled());
    assert(!fence.fresh(101)&&fence.fresh(102)&&pulseCount==initialPulses);
    // No motor pulse is required when the new local geometric target is
    // already applied. This is not a proof of force relaxation.
    assert(motorPosition-50-lineageMesh.shapeCorrectionAt(200,5000)==102);
    // A later short mesh-tracking debt can disappear before an endpoint
    // observation, without any physical Z edge. Scope of the original
    // fixed-context settlement fence is only the initial publication.
    Printer::xyMotion.x=400;recalculateZCompensation();
    assert(zMotion.correctionTarget()==98&&!zMotion.task0043CorrectionSettled());
    assert(!StepExecutor::needCmpWait()&&zMotion.correctionCanMove());
    assert(motorPosition-50-lineageMesh.shapeCorrectionAt(400,5000)==104);
    assert(fence.fresh(103)); // intentional negative: not a tracking-error oracle
    Printer::xyMotion.x=200;recalculateZCompensation();
    assert(zMotion.task0043CorrectionSettled()&&pulseCount==initialPulses&&fence.fresh(104));
    // Independently computed actual shape/fade and ECMP publication.
    // Reset to a nominal 500-step layer: fade 100..2100, remaining 1600.
    // At halfway X shape=-50: -40+102=62, ECMP=50/2000=0.025.
    reset(500);Printer::layers.resetTracking(100);Printer::zOffset.steps=offset.effectiveSteps();
    Printer::xyMotion.x=5000;recalculateZCompensation();
    assert(zMotion.correctionTarget()==62);
    assert(Printer::extrusionCompensation.ratio()==float(209715)/8388608.0f);
    settleCorrection();assert(motorPosition==562);
    Printer::xyMotion.x=10000;recalculateZCompensation();
    assert(zMotion.correctionTarget()==22);
    assert(Printer::extrusionCompensation.ratio()==float(419430)/8388608.0f);
    settleCorrection();assert(motorPosition==522&&zMotion.task0043CorrectionSettled());
    useLineageMesh=false;Printer::xyMotion.x=Printer::xyMotion.y=0;
    std::puts("Task0043 mesh lineage: same target/new offset, transient tracking debt, actual 2.5/5% ECMP PASS");
}
