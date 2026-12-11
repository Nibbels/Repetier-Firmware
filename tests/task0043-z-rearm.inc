// Real Z target publication + executed correction steps, with the same
// scalar time-window comparator as the captured tagged-path experiment.
// This fixed XY/Off-profile test supplies motion eligibility and service
// cadence; it does not measure linked AVR time or a material response.
static void scalarRearm(unsigned scenario,bool wrap) {
    assert(scenario<4);
    reset(50);Printer::meshAvailable=false;task0043Fence=SettleFence{};
    ZOffset offset;
    constexpr int16_t limit=15;
    assert(offset.setPersistentOffset({0,5},8,100.0f));
    assert(offset.effectiveSteps()==1);
    Printer::zOffset.steps=offset.effectiveSteps();
    task0043Fence.arm(offset.effectiveSteps());
    recalculateZCompensation();settleCorrection();
    assert(motorPosition==51&&pulseCount==1&&zMotion.task0043CorrectionSettled());
    const uint32_t origin=wrap?UINT32_MAX-700:1000;
    task0043Fence.observe(origin-1,true);
    assert(task0043Fence.fresh(origin));
    adc.continuous=true;adc.disconnected=false;adc.stuckBusy=false;adc.checkedReady=false;
    adc.conversionMs=125;adc.triggers.clear();oracleStarts=oraclePublications=oracleRetries=0;
    StrainGauge gauge;adc.readyAt=origin+39;gauge.begin(origin);
    Collector observer;
    const unsigned delay=scenario==1?350:16;
    const int16_t force=scenario==3?1500:3000;
    // Independent oracle: actual target publication after each logical
    // write, followed by physical motor ledger equality. Old equality
    // cannot satisfy a new write, even if it rounds to the same step.
    bool published=true,settled=true,startValid=false;
    uint32_t due=0,settledAt=origin-1,startedAt=0;
    unsigned blockSamples=0,decisions=0,commits=0,capped=0;
    unsigned rounded=0,skippedForSettlement=0,firstDecision=0,lastDecision=0;
    for(uint32_t t=0;t<4000;++t) {
        const uint32_t now=origin+t;
        if(!published&&t>=due) {
            const auto prior=task0043Publications;
            recalculateZCompensation();
            assert(task0043Publications==prior+1);
            assert(zMotion.correctionTarget()==offset.effectiveSteps());
            published=true;
        }
        tick();
        if(published&&!settled&&motorPosition==50+offset.effectiveSteps()) {
            assert(zMotion.motorOffsetSteps()==offset.effectiveSteps());
            settled=true;settledAt=now;
        }
        task0043Fence.observe(now,true);
        const bool eligible=published&&settled&&now-settledAt!=0&&now-settledAt<0x80000000UL;
        assert(task0043Fence.fresh(now)==eligible);
        if(!eligible&&(observer.armed||observer.block.weight))observer.discard();
        if(!eligible)blockSamples=0;
        const auto a=oracleStarts,p=oraclePublications,r=oracleRetries;
        const unsigned confirmationsBeforeService = oracleConfirmations;
        const auto event=gauge.service(now);
        assert(event==((oracleStarts!=a?Event::Started:0)|(oraclePublications!=p?Event::Published:0)|(oracleRetries!=r?Event::Failed:0)|(oracleConfirmations!=confirmationsBeforeService?StrainGauge::Confirmed:0)));
        assert(!(event&Event::Failed));
        bool decision=false;
        if(event&Event::Published) {
            StrainGauge::Sample sample{};
            assert(gauge.latest(now,sample)==StrainGauge::Availability::Ready);
            assert(sample.startedAtMs==startedAt&&sample.readAtMs==now&&now-startedAt==129);
            assert(gauge.correctedDigits(sample)==force);
            const bool valid=startValid&&eligible;
            assert(observer.armed==valid);
            if(valid) {
                assert(published&&settled&&startedAt-settledAt!=0&&startedAt-settledAt<0x80000000UL);
                decision=++blockSamples==4; // four 129ms apertures >=500ms
                if(decision)blockSamples=0;
            } else {
                blockSamples=0;
                skippedForSettlement+=!eligible;
            }
        }
        if(event&Event::Started) {
            // Old completed decision owns its block until retirement;
            // the next already-submitted conversion is not reusable.
            startValid=eligible&&!decision;startedAt=now;adc.nextResult=force;
        }
        const int request=observer.observe(gauge,now,event,true,eligible,false);
        assert((request>=0)==decision);
        if(!decision)continue;
        assert(event&Event::Published&&event&Event::Started&&eligible);
        assert(request==(scenario==3?0:4));
        ++decisions;if(!firstDecision)firstDecision=oraclePublications;
        lastDecision=oraclePublications;
        const bool lift=request&&offset.senseMicrometers()<limit;
        const auto next=offset.prepareSenseIncrement(uint8_t(request),limit,100.0f);
        const auto oldSteps=offset.effectiveSteps();
        {
            InterruptProtectedBlock lock;
            assert(observer.retire(false));
            if(lift) {
                offset.applySenseIncrement(next);++commits;
                Printer::zOffset.steps=offset.effectiveSteps();
                task0043Fence.arm(offset.effectiveSteps());
                assert(zMotion.task0043CorrectionSettled()); // old target equality
                assert(!task0043Fence.fresh(now));
                rounded+=offset.effectiveSteps()==oldSteps;
                published=settled=false;due=t+delay;
            } else if(request)++capped;
        }
        assert(offset.manualMicrometers()==5&&offset.senseMicrometers()<=limit);
        if(scenario==2&&commits==1) {
            // A travel limit prevents the newly published target from
            // becoming applied, even though no queue wait is requested.
            maxContact=51;zMotion.configureTravel(100.0f,.51f);
        }
        if(decisions==3)break;
    }
    assert(!oracleRetries&&firstDecision==4);
    if(scenario==2) {
        assert(decisions==1&&commits==1&&!rounded&&!capped);
        assert(published&&!settled&&motorPosition==51&&pulseCount==1);
        assert(!zMotion.correctionCanMove()&&!StepExecutor::needCmpWait());
        assert(task0043Fence.state==SettleFence::State::Apply&&skippedForSettlement>10);
    } else if(scenario==3) {
        assert(decisions==3&&!commits&&!rounded&&!capped&&lastDecision==14);
        assert(motorPosition==51&&pulseCount==1&&offset.senseMicrometers()==8);
    } else {
        assert(decisions==3&&commits==2&&rounded==1&&capped==1);
        assert(lastDecision==(scenario==1?18U:14U));
        assert(published&&settled&&motorPosition==52&&pulseCount==2);
        assert(offset.senseMicrometers()==15);
        if(scenario==1)assert(skippedForSettlement==4);
    }
    assert(offset.manualMicrometers()==5&&interruptsEnabled);
    std::printf("Task0043 scalar Z rearm: case=%u wrap=%u decisions=%u writes=%u rounded=%u capped=%u first=%u last=%u settlementSkips=%u PASS\n",
                scenario,unsigned(wrap),decisions,commits,rounded,capped,firstDecision,lastDecision,skippedForSettlement);
    TwiTransfer::finishActive();
}
