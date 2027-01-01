// Actual source above. Only GPIO, timebase and HAL arithmetic are host stubs.
// This checks the reference at compare boundaries; not actual wall-time or
// mechanical acceleration with nested ISR lateness.
static unsigned long cases=0,stepsChecked=0;
static void periodCheck(uint32_t before,uint32_t after,uint32_t delay){
    const double denominator=sqrt(double(before))+sqrt(double(after));
    assert(denominator>0 && delay>=32000000.0/denominator);
}
unsigned trial(uint8_t axis,bool mixed,int sign,unsigned inject,bool stoppable,
               uint16_t maximum,uint16_t exit,uint32_t acceleration,int32_t distance,
               bool cancelPrepared=false, bool checkPanelCruise=false){
    reset(axis,sign>0?100:5000);
    primaryAxis=axis;
    int32_t distances[3]={};distances[axis]=sign*distance;
    if(mixed){assert(axis==X_AXIS);distances[Y_AXIS]=-sign*(distance*371/600);distances[Z_AXIS]=sign*(distance*129/600);}
    for(uint8_t a=0;a<3;++a){
        physical[a]=distances[a]<0?5000:100;closed[a]=false;
        if(a<Z_AXIS){Printer::xyMotion.setMotorSteps(a,physical[a]);Printer::xyMotion.setNominalSteps(a,physical[a]);Printer::xyMotion.resetDirect(a);}
        else{Printer::zMotion.setMotorReference(physical[a]);Printer::zMotion.setNominalSteps(physical[a]);Printer::zMotion.resetDirectPosition();}
    }
    auto& m=PrintLine::direct;m.flags=FLAG_ABORT_AT_ENDSTOPS;m.dir=0;m.primaryAxis=axis;m.stepsRemaining=distance;m.stepProfile={};
    m.stepProfile.vStart=m.stepProfile.vEnd=exit;m.stepProfile.vMax=maximum;
    uint32_t expectedRise=2*acceleration;
#ifdef RFX_PANEL_JOG_PROFILE
    const bool panel=exit==0;
    if (panel) expectedRise=std::min(expectedRise,std::max(uint32_t(8),uint32_t(maximum)*4/3));
    m.directProfile=PreparedDirectProfile::prepare(maximum,exit,acceleration,panel);
    assert(m.directProfile.rise==expectedRise && m.directProfile.drop==2*acceleration);
#else
    m.directProfile=PreparedDirectProfile::prepare(maximum,exit,acceleration);
#endif
    const auto lim=m.directProfile;
    assert(lim.valid);
    int32_t origins[3],nominals[3];
    m.delta[E_AXIS]=0;
    for(uint8_t a=0;a<3;++a){
        m.delta[a]=std::abs(distances[a]);if(distances[a])m.setMoveOfAxis(a);
        if(distances[a]>0)m.setPositiveDirectionForAxis(a);
        if(a==Z_AXIS)Printer::zMotion.requestDirectMove(distances[a]);else Printer::xyMotion.requestDirect(a,distances[a]);
        origins[a]=motor(a);nominals[a]=nominal(a);
    }
    m.task=stoppable?DIRECT_PREPARED_STOPPABLE:DIRECT_PREPARED;
    armed=false;requested=false;visits=0;injectAt=inject;
    StepExecutor::directionOwner=StepExecutor::DirectionOwner::None;
    StepExecutor::stepIntervalTicks=1997;
    StepExecutor::queuedCadencePeriod=77;StepExecutor::queuedCadenceScale=2048;
    if(cancelPrepared){
        InterruptProtectedBlock lock;PrintLine::stopDirectMove();
        assert(m.task==DIRECT_PREPARED_CANCELLED && m.stepsRemaining==distance);
    }
    armed=true;
    long period;
    {InterruptProtectedBlock lock;period=StepExecutor::performDirectMove();}
    auto& clock=StepExecutor::stepClocks[FOR_DIRECT];
    assert(!pulses);
    if(m.task!=DIRECT_IDLE){
        assert(!cancelPrepared && m.stepsRemaining==distance);
        assert(clock.steps==0 && clock.ticks<=PreparedDirectProfile::cap(lim,distance-1));
        if (exit==0) {
            // A single step has its peak between two stationary endpoints.
            // Longer moves can end the first slot at sqrt(2*acceleration).
            const uint32_t energy=std::min(uint32_t(maximum)*maximum,
                distance==1 ? expectedRise/2 : expectedRise);
            const uint32_t rate=uint32_t(sqrt(double(energy)));
            assert(clock.ticks==(distance==1 ? 0 : energy) && rate>0);
            assert(period==long((32000000UL+rate-1)/rate));
        } else {
            periodCheck(uint32_t(exit)*exit,clock.ticks,period);
        }
    }
    unsigned n=0;
    uint64_t elapsed=0, reachedCruiseAt=0;
    for(unsigned tick=0;PrintLine::directMoveActive();++tick){
        assert(tick<unsigned(distance)+2);
        const uint32_t before=clock.ticks;
        const unsigned oldCount=clock.steps;
        if (checkPanelCruise && oldCount==unsigned(distance/2)) {
            assert(reachedCruiseAt && before==lim.ceiling);
            InterruptProtectedBlock lock;
            PrintLine::stopDirectMove();
            requested=true;primaryAt=physical[axis];energyAt=before;
        }
        const bool wasRequested=requested;
        elapsed+=period;
        {InterruptProtectedBlock lock;period=StepExecutor::performDirectMove();}
        assert(!high[0]&&!high[1]&&!high[2]&&m.stepsRemaining>=0);
        n=unsigned(std::abs(motor(axis)-origins[axis]));
        assert(clock.steps==n && n<=unsigned(distance));
        if (before==lim.ceiling && !reachedCruiseAt) reachedCruiseAt=elapsed;
        assert(n==oldCount+1 || (oldCount==0 && requested && m.task==DIRECT_IDLE && n==0));
        for(uint8_t a=0;a<3;++a){
            const int32_t d=distances[a];
            const int32_t wanted=(n*std::abs(d)+unsigned((distance-1)/2))/distance*(d<0?-1:1);
            assert(motor(a)==physical[a] && nominal(a)==nominals[a]);
            assert(ledger(a).steps()==motor(a)-origins[a] && motor(a)-origins[a]==wanted);
        }
        if(m.task!=DIRECT_IDLE){
            assert(m.stepsRemaining==distance-int32_t(n));
            assert(clock.ticks<=PreparedDirectProfile::cap(lim,m.stepsRemaining-1));
            assert(uint64_t(clock.ticks>before?clock.ticks-before:before-clock.ticks)<=lim.drop);
            if(wasRequested || requested)assert(clock.ticks<=before);
            if (clock.ticks>before) assert(clock.ticks-before<=expectedRise);
            periodCheck(before,clock.ticks,period);
        }else if(n)assert(clock.ticks<=lim.exitEnergy);
        ++stepsChecked;
    }
    armed=false;
    for(uint8_t a=0;a<3;++a)assert(ledger(a).steps()==ledger(a).target());
    if(cancelPrepared)assert(!n);
    else if(requested){
        const auto after=unsigned(std::abs(physical[axis]-primaryAt));
        const uint32_t diff=energyAt>lim.exitEnergy?energyAt-lim.exitEnergy:0;
        const uint32_t bound=diff/lim.drop+uint32_t(diff%lim.drop!=0)+1;
        assert(after<=bound);maxTail=std::max(maxTail,after);
    }else assert(n==unsigned(distance));
    if (checkPanelCruise) {
        // Real executor periods, normal machine acceleration and a long hold.
        // At the midpoint allow the pre-armed slot then exactly the brake tail.
        assert(reachedCruiseAt>1400000ULL*16 && reachedCruiseAt<1600000ULL*16);
        assert(n==unsigned(distance/2)+1+(lim.ceiling+lim.drop-1)/lim.drop);
        printf("Panel hold: full speed after %.3f s; release tail %u steps\n",
               reachedCruiseAt/16000000.0,n-unsigned(distance/2));
    }
    // Ordinary direct reference does not overwrite suspended queue state.
    assert(StepExecutor::stepIntervalTicks==1997);
    assert(StepExecutor::queuedCadencePeriod==77 && StepExecutor::queuedCadenceScale==2048);
    ++cases;return visits;
}
// The sole actual queued pulse/ledger executor. Independent uint64_t oracle
// for the armed boundary; no simulated peripheral timing claim.
static uint32_t queueExpected(uint32_t before,uint32_t maximum,uint32_t drop,
                             uint32_t left,uint16_t scale) {
    const uint64_t ceiling=uint64_t(maximum)*maximum;
    const uint64_t rate=scale?uint64_t(maximum)*1024/scale:maximum;
    const uint64_t low=before>drop?before-drop:0;
    const uint64_t high=std::min({ceiling,uint64_t(before)+drop,uint64_t(drop)*(left-1)});
    assert(low<=high);
    return uint32_t(std::max(low,std::min(high,rate*rate)));
}
static uint32_t queueExpectedPeriod(uint32_t before,uint32_t after,uint32_t maximum,
                                   uint32_t accel,uint16_t scale){
    uint32_t denom=uint32_t(sqrt(double(before)))+uint32_t(sqrt(double(after)));
    if(denom)return (32000000UL+denom-1)/denom;
    const uint32_t peak=uint32_t(sqrt(double(std::min(uint32_t(maximum*maximum),accel))));
    assert(peak);
    const uint32_t triangle=(32000000UL+peak-1)/peak;
    const uint64_t num=32000000ULL*(scale?scale:1024U);
    const uint64_t den=uint64_t(maximum)*1024U;
    return std::max(triangle,uint32_t((num+den-1)/den));
}
static unsigned long queueSlots=0,queueRestarts=0;
static void queueTrial(uint16_t maximum,uint32_t accel,int32_t distance,bool mixed,bool restart,bool stable=false){
    reset(X_AXIS,100);armed=false;
    PrintLine m{};
    m.dir=0;m.flags=0;m.primaryAxis=X_AXIS;m.stepsRemaining=distance;
    m.delta[X_AXIS]=distance;m.setMoveOfAxis(X_AXIS);m.setPositiveDirectionForAxis(X_AXIS);
    m.delta[Y_AXIS]=mixed?distance/2:0;
    if(m.delta[Y_AXIS]){m.setMoveOfAxis(Y_AXIS);m.setPositiveDirectionForAxis(Y_AXIS);}
    positive[X_AXIS]=positive[Y_AXIS]=true;
    m.lookahead.accelerationPrim=accel;
    m.stepProfile.vMax=maximum;
    StepExecutor::directionOwner=StepExecutor::DirectionOwner::Queued;
    StepExecutor::queuedPrimarySteps=distance;
    StepExecutor::stepErrors[FOR_QUEUE].start(distance);
    queueOccupied=true;
    auto& clock=StepExecutor::stepClocks[FOR_QUEUE];
    uint16_t scale=0;
    Printer::digitCompensation.scale=scale;
    uint32_t previous=0;
    uint32_t delay;
    {InterruptProtectedBlock lock;HAL::allowInterrupts();delay=StepExecutor::startQueuedEnergy(m);}
    assert(pulses==0 && m.stepsRemaining==distance && clock.epochs==0);
    for(int32_t n=0;n<distance;++n){
        if(restart && n && n%7==0){
            // A re-arm must not consume geometry or a physical slot.
            // Full HAL pause/direct compare ownership is linked separately.
            const auto priorErrors=StepExecutor::stepErrors[FOR_QUEUE];
            const unsigned priorPulses=pulses;
            {InterruptProtectedBlock lock;HAL::allowInterrupts();delay=StepExecutor::startQueuedEnergy(m);}
            for(uint8_t a=0;a<4;++a)assert(priorErrors.value[a]==StepExecutor::stepErrors[FOR_QUEUE].value[a]);
            assert(pulses==priorPulses && m.stepsRemaining==distance-n);
            previous=0;++queueRestarts;
        }
        const uint32_t expected=queueExpected(previous,maximum,2*accel,distance-n,scale);
        assert(clock.ticks==expected && clock.peak==uint16_t(sqrt(double(expected))));
        assert(delay==queueExpectedPeriod(previous,expected,maximum,accel,scale));
        assert(queueOccupied);
        const uint16_t completedRate=clock.peak;
        scale=stable?(n<distance/3?0:n<2*distance/3?2048:0):(n%3==0?20480:n%3==1?2048:0);
        Printer::digitCompensation.scale=scale;
        {InterruptProtectedBlock lock;delay=uint32_t(StepExecutor::performMove<FOR_QUEUE>(&m));}
        assert(m.stepsRemaining==distance-n-1 && physical[X_AXIS]==101+n);
        assert(Printer::xyMotion.nominalSteps(X_AXIS)==physical[X_AXIS]);
        const int32_t y=(int32_t(n+1)*m.delta[Y_AXIS]+(distance-1)/2)/distance;
        assert(physical[Y_AXIS]==100+y && Printer::xyMotion.nominalSteps(Y_AXIS)==physical[Y_AXIS]);
        assert(!high[X_AXIS]&&!high[Y_AXIS]);
        assert(StepExecutor::queuedRate==(n+1==distance?0:completedRate));
        previous=expected;
        ++queueSlots;
    }
    assert(!queueOccupied && !clock.ticks && StepExecutor::queuedRate==0);
    Printer::digitCompensation.scale=0;
}
// A brake request cannot retroactively consume a different armed
// boundary. The first subsequent physical slot completes that arm;
// all following boundaries reduce energy exactly until stationary.
static void queueBrakeTrial(uint8_t primary,bool directRequest,int inject,bool negative){
    const uint8_t secondary=primary==X_AXIS?Y_AXIS:X_AXIS;
    reset(primary,negative?5000:100);armed=false;
    Printer::pause.running=true;
    PrintLine m{};
    m.dir=0;m.flags=0;m.primaryAxis=primary;m.stepsRemaining=160;
    m.delta[primary]=160;m.setMoveOfAxis(primary);
    if(!negative)m.setPositiveDirectionForAxis(primary);
    m.delta[secondary]=61;m.setMoveOfAxis(secondary);
    if(!negative)m.setPositiveDirectionForAxis(secondary);
    positive[primary]=positive[secondary]=!negative;
    const int32_t originPrimary=physical[primary],originSecondary=physical[secondary];
    m.lookahead.accelerationPrim=228570;m.stepProfile.vMax=5000;
    StepExecutor::directionOwner=StepExecutor::DirectionOwner::Queued;
    StepExecutor::queuedPrimarySteps=160;
    StepExecutor::stepErrors[FOR_QUEUE].start(160);
    queueOccupied=true;
    auto& clock=StepExecutor::stepClocks[FOR_QUEUE];
    Printer::digitCompensation.scale=0;
    {InterruptProtectedBlock lock;HAL::allowInterrupts();assert(StepExecutor::startQueuedEnergy(m));}
    int done=0;uint32_t previous=0;
    for(;done<inject;++done){
        const uint32_t end=clock.ticks;
        assert(end==queueExpected(previous,5000,457140,160-done,0));
        {InterruptProtectedBlock lock;assert(StepExecutor::performMove<FOR_QUEUE>(&m));}
        previous=end;
    }
    assert(StepExecutor::queuedRate>0);
    if(directRequest)PrintLine::direct.task=DIRECT_PREPARING_STOPPABLE;
    else Printer::pause.running=false;
    const uint32_t armedEnergy=clock.ticks;
    unsigned brakeSlots=0;
    const unsigned brakeBound=(armedEnergy+457140-1)/457140+1;
    while(queueOccupied && clock.epochs!=2){
        const uint32_t completedEnergy=clock.ticks;
        {InterruptProtectedBlock lock;assert(StepExecutor::performMove<FOR_QUEUE>(&m));}
        ++done;++brakeSlots;
        assert(brakeSlots<=brakeBound);
        if(queueOccupied){
            assert(StepExecutor::queuedRate==uint16_t(std::sqrt(double(completedEnergy))));
            assert(clock.ticks==(completedEnergy>457140?completedEnergy-457140:0));
        }
    }
    assert(StepExecutor::queuedRate==0 && clock.ticks==0);
    assert(queueOccupied==(done<160));
    assert(!high[primary]&&!high[secondary]);
    const int sign=negative?-1:1;
    assert(physical[primary]==originPrimary+sign*done);
    assert(physical[secondary]==originSecondary+sign*((done*61+79)/160));
    Printer::pause.running=true;PrintLine::direct.task=DIRECT_IDLE;
    if(queueOccupied){
        const auto oldErrors=StepExecutor::stepErrors[FOR_QUEUE];
        const unsigned oldPulses=pulses;
        {InterruptProtectedBlock lock;HAL::allowInterrupts();assert(StepExecutor::startQueuedEnergy(m));}
        assert(pulses==oldPulses && clock.epochs==0);
        for(unsigned axis=0;axis<4;++axis)assert(oldErrors.value[axis]==StepExecutor::stepErrors[FOR_QUEUE].value[axis]);
        while(queueOccupied){
            {InterruptProtectedBlock lock;assert(StepExecutor::performMove<FOR_QUEUE>(&m));}
            ++done;
        }
    }
    assert(done==160 && physical[primary]==originPrimary+sign*160 && physical[secondary]==originSecondary+sign*61);
}

// Compare every slot with the closed-form centered Bresenham phase.
// This also covers zero secondary travel, equal distances and both signs.
static void queueXYPhaseTrial(uint8_t primary, int sx, int sy, int n, int secondary) {
    reset(primary,100);armed=false;
    Printer::pause.running=true;
    PrintLine m{};
    m.dir=0;m.flags=0;m.primaryAxis=primary;m.stepsRemaining=n;
    for(uint8_t a:{X_AXIS,Y_AXIS}) {
        m.delta[a]=a==primary?n:secondary;
        if(m.delta[a])m.setMoveOfAxis(a);
        positive[a]=(a==X_AXIS?sx:sy)>0;
        if(positive[a] && m.delta[a])m.setPositiveDirectionForAxis(a);
    }
    m.lookahead.accelerationPrim=228570;m.stepProfile.vMax=5000;
    StepExecutor::directionOwner=StepExecutor::DirectionOwner::Queued;
    StepExecutor::queuedPrimarySteps=n;
    auto& errors=StepExecutor::stepErrors[FOR_QUEUE];
    errors.start(n);
    queueOccupied=true;Printer::digitCompensation.scale=0;
    {InterruptProtectedBlock lock;HAL::allowInterrupts();assert(StepExecutor::startQueuedEnergy(m));}
    for(int k=1;k<=n;++k) {
        {InterruptProtectedBlock lock;assert(StepExecutor::performMove<FOR_QUEUE>(&m));}
        assert(m.stepsRemaining==n-k && queueOccupied==(k<n));
        for(uint8_t a:{X_AXIS,Y_AXIS}) {
            const int d=a==primary?n:secondary;
            const int moved=(k*d+(n-1)/2)/n;
            assert(!high[a] && physical[a]==100+(a==X_AXIS?sx:sy)*moved);
            assert(errors.value[a]==n/2+moved*n-k*d);
        }
    }
}

// Exercise actual executor handoff (not GPIO/IRQ wall time). Two
// different primary coordinates, pressure reduction, missing readiness,
// blocked successor and a pause at the last admitted slot.
static void queueJoinTrial(bool ready,bool blocked,uint16_t scale,bool brake,int fault=0){
    reset(X_AXIS,100);armed=false;
    Printer::pause.running=true;PrintLine::direct.task=DIRECT_IDLE;
    PrintLine a{},b{};
    a.dir=b.dir=0;a.flags=b.flags=0;
    a.setQueueTaskId(QueueTask::None);b.setQueueTaskId(QueueTask::None);
    a.primaryAxis=X_AXIS;b.primaryAxis=Y_AXIS;
    a.stepsRemaining=24;b.stepsRemaining=48;
    a.delta[X_AXIS]=24;a.delta[Y_AXIS]=23;
    b.delta[X_AXIS]=46;b.delta[Y_AXIS]=48;
    for(auto* m:{&a,&b}){
        m->setMoveOfAxis(X_AXIS);m->setMoveOfAxis(Y_AXIS);
        m->setPositiveDirectionForAxis(X_AXIS);m->setPositiveDirectionForAxis(Y_AXIS);
        m->lookahead.accelerationPrim=100000;
        m->stepProfile.vMax=5000;
        m->markStepProfileReady();
    }
    a.stepProfile.vEnd=1800;b.stepProfile.vStart=2100;b.stepProfile.vEnd=0;
    if(blocked)b.block();
    positive[X_AXIS]=positive[Y_AXIS]=true;
    PrintLine::queue.next=&b;queueOccupied=true;candidateMotorReady=ready;
    StepExecutor::initializeQueuedPath(a);
    Printer::digitCompensation.scale=scale;
    auto& clock=StepExecutor::stepClocks[FOR_QUEUE];
    uint32_t delay;
    {InterruptProtectedBlock lock;HAL::allowInterrupts();delay=StepExecutor::startQueuedEnergy(a);}
    const uint64_t exit=ready&&!blocked?1800UL*1800:0;
    assert(StepExecutor::queuedExitEnergy==exit);
    uint64_t before=0;
    for(int n=0;n<24;++n){
        const uint64_t drop=200000;
        const uint64_t rate=scale?5000UL*1024/scale:5000;
        const uint64_t lo=before>drop?before-drop:0;
        const uint64_t hi=std::min({uint64_t(25000000),before+drop,exit+drop*(23-n)});
        const uint64_t expected=std::max(lo,std::min(hi,rate*rate));
        assert(clock.ticks==expected && clock.peak==uint16_t(sqrt(double(expected))));
        assert(delay==queueExpectedPeriod(before,expected,5000,100000,scale));
        if(brake&&n==23)Printer::pause.running=false;
        if(fault&&n==23){
            assert(exit&&clock.peak>0);
            Printer::expectMotionFault=true;
            if(fault==1)PrintLine::queue.next=nullptr;
            if(fault==2)b.block();
            if(fault==3)candidateMotorReady=false;
        }
        {InterruptProtectedBlock lock;delay=uint32_t(StepExecutor::performMove<FOR_QUEUE>(&a));}
        before=expected;
    }
    assert(a.stepsRemaining==0 && physical[X_AXIS]==124 && physical[Y_AXIS]==123);
    if(fault){
        assert(Printer::printJob.machineFaulted() && queueOccupied && b.stepsRemaining==48);
        // Latch must not retire the interrupted foreground's queue.
        assert(!high[X_AXIS]&&!high[Y_AXIS]);
        Printer::expectMotionFault=false;Printer::injectedFault=false;
        queueOccupied=false;PrintLine::queue.next=nullptr;candidateMotorReady=true;
        return;
    }
    const uint16_t entry=uint32_t(2100)*uint16_t(sqrt(double(before)))/1800;
    if(exit&&entry){
        assert(StepExecutor::queuedRate==entry && !StepExecutor::queuedExitEnergy);
        assert(b.stepsRemaining==48 && StepExecutor::queuedPrimarySteps==48);
        assert(clock.epochs==0);
        uint64_t energy=uint32_t(entry)*entry;
        for(int n=0;n<48;++n){
            const uint64_t drop=200000;
            const uint64_t rate=brake?0:(scale?5000UL*1024/scale:5000);
            const uint64_t lo=energy>drop?energy-drop:0;
            const uint64_t hi=std::min({uint64_t(25000000),energy+drop,drop*(47-n)});
            const uint64_t expected=std::max(lo,std::min(hi,rate*rate));
            assert(clock.ticks==expected);
            assert(delay==queueExpectedPeriod(energy,expected,5000,100000,scale));
            {InterruptProtectedBlock lock;delay=uint32_t(StepExecutor::performMove<FOR_QUEUE>(&b));}
            energy=expected;
            if(clock.epochs==2){
                assert(!energy && !StepExecutor::queuedRate);
                Printer::pause.running=true;
                {InterruptProtectedBlock lock;HAL::allowInterrupts();delay=StepExecutor::startQueuedEnergy(b);}
                energy=0;brake=false;
            }
        }
        assert(!queueOccupied && physical[X_AXIS]==170 && physical[Y_AXIS]==171);
    }else{
        assert(!StepExecutor::queuedRate && !StepExecutor::queuedExitEnergy && b.stepsRemaining==48);
        queueOccupied=false;
    }
    PrintLine::queue.next=nullptr;candidateMotorReady=true;Printer::pause.running=true;
    Printer::digitCompensation.scale=0;
}
// The stub requests one extra pulse for every eligible XY base step.
// Preserve the signed expectation only for archived executor snapshots.
static unsigned queueEPulses(bool negative){
#ifdef ECMP_DEPOSITION_ONLY
    return negative?1U:2U;
#else
    (void)negative;
    return 2U;
#endif
}
#ifdef CURRENT_SHARED_E_OWNER
static void queueLeasePublicationTrial(unsigned inject,bool negative){
    reset(X_AXIS,100);armed=false;
    PrintLine m{};m.dir=0;m.flags=0;m.primaryAxis=X_AXIS;m.stepsRemaining=8;
    m.delta[X_AXIS]=m.delta[E_AXIS]=8;
    m.setMoveOfAxis(X_AXIS);m.setMoveOfAxis(E_AXIS);
    m.setPositiveDirectionForAxis(X_AXIS);
    if(!negative)m.setPositiveDirectionForAxis(E_AXIS);
    positive[X_AXIS]=true;
    m.lookahead.accelerationPrim=228570;m.stepProfile.vMax=5000;
    StepExecutor::directionOwner=StepExecutor::DirectionOwner::Queued;
    StepExecutor::queuedPrimarySteps=8;
    StepExecutor::stepErrors[FOR_QUEUE].start(8);
    queueOccupied=true;Printer::digitCompensation.scale=0;
    {InterruptProtectedBlock lock;HAL::allowInterrupts();assert(StepExecutor::startQueuedEnergy(m));}
    HAL::leaseInjectAt=inject;HAL::leaseVisits=0;
    {InterruptProtectedBlock lock;assert(StepExecutor::performMove<FOR_QUEUE>(&m));}
    assert(HAL::leaseChecks>0);
    assert(HAL::leaseFault==bool(inject));
    auto& output=Printer::extrusionOutput;
    const unsigned pulses=inject?0U:queueEPulses(negative);
    assert(output.debt==(negative?-int(pulses):int(pulses)));
    assert(output.publications==pulses);
    assert(Printer::extrusionCompensation.base==unsigned(pulses==2));
    assert(Printer::extrusionCompensation.extra==unsigned(pulses==2));
    // No claim that this source fixture models terminal Timer1 arbitration:
    // it specifically tests the atomic E admission after an IRQ-open window.
    reset(X_AXIS,100);
}
#endif
static void queueSparseETrial(bool negative){
    reset(X_AXIS,100);armed=false;
    PrintLine m{};m.dir=0;m.flags=0;m.primaryAxis=X_AXIS;m.stepsRemaining=8;
    m.delta[X_AXIS]=8;m.delta[E_AXIS]=2;
    m.setMoveOfAxis(X_AXIS);m.setMoveOfAxis(E_AXIS);m.setPositiveDirectionForAxis(X_AXIS);
    if(!negative)m.setPositiveDirectionForAxis(E_AXIS);
    positive[X_AXIS]=true;
    m.lookahead.accelerationPrim=228570;m.stepProfile.vMax=5000;
    StepExecutor::directionOwner=StepExecutor::DirectionOwner::Queued;
    StepExecutor::queuedPrimarySteps=8;StepExecutor::stepErrors[FOR_QUEUE].start(8);
    queueOccupied=true;Printer::digitCompensation.scale=0;
    {InterruptProtectedBlock lock;HAL::allowInterrupts();assert(StepExecutor::startQueuedEnergy(m));}
    auto& output=Printer::extrusionOutput;
    auto slot=[&](){InterruptProtectedBlock lock;return StepExecutor::performMove<FOR_QUEUE>(&m);};
    const unsigned pulses=queueEPulses(negative);
    const int debt=negative?-int(pulses):int(pulses);
    for(int n=1;n<=4;++n){assert(slot());assert(m.stepsRemaining==8-n && physical[X_AXIS]==100+n);assert(output.debt==debt&&output.publications==pulses);}
    const auto phase=StepExecutor::stepErrors[FOR_QUEUE];const auto clock=StepExecutor::stepClocks[FOR_QUEUE];
    const auto rate=StepExecutor::queuedRate;const auto period=StepExecutor::stepIntervalTicks;
    for(int retry=0;retry<3;++retry){assert(slot());assert(m.stepsRemaining==4 && physical[X_AXIS]==104);assert(output.debt==debt&&output.publications==pulses);for(int a=0;a<4;++a)assert(StepExecutor::stepErrors[FOR_QUEUE].value[a]==phase.value[a]);assert(StepExecutor::stepClocks[FOR_QUEUE].ticks==clock.ticks&&StepExecutor::stepClocks[FOR_QUEUE].peak==clock.peak&&StepExecutor::queuedRate==rate&&StepExecutor::stepIntervalTicks==period);}
    // Explicit host-only physical-service credit, linked compare replay owns actual E pulses.
    output.debt=0;
    for(int n=5;n<=8;++n){assert(slot());assert(m.stepsRemaining==8-n&&physical[X_AXIS]==100+n);assert(output.debt==debt&&output.publications==2*pulses);}
    assert(queueOccupied); // final E suffix must finish before retirement
    output.debt=0;reset(X_AXIS,100);
}
static void queueCandidateReplay(){
    for(bool negative:{false,true})queueSparseETrial(negative);
    printf("Actual sparse E slot admission: both signs, three no-progress retries, final E suffix held PASS\n");
#ifdef CURRENT_SHARED_E_OWNER
    for(bool negative:{false,true})for(unsigned inject:{0U,1U,2U})
        queueLeasePublicationTrial(inject,negative);
    printf("Actual E publication: six normal/lease-expiry interleavings, no blocked E or ECMP publication PASS\n");
#endif
    for(bool ready:{false,true})for(bool blocked:{false,true})
        for(uint16_t scale:{uint16_t(0),uint16_t(10240)})
            for(bool brake:{false,true})queueJoinTrial(ready,blocked,scale,brake);
    printf("Actual queued successor reservation and attained-speed handoff: 16 cases PASS\n");
    for(int fault:{1,2,3})queueJoinTrial(true,false,0,false,fault);
    assert(Printer::motionFaults==3);
    printf("Actual lost/blocked/unready reserved successor: 3 terminal requests, no successor pulses PASS\n");
    for(uint16_t max:{uint16_t(1),uint16_t(9),uint16_t(192),uint16_t(5000),uint16_t(31250)})
      for(uint32_t accel:{uint32_t(62),uint32_t(100000),uint32_t(1023999999)})
        for(int32_t length:{1,2,7,32,63,257})
          for(bool mixed:{false,true})for(bool restart:{false,true})
            queueTrial(max,accel,length,mixed,restart);
    for(uint16_t rate:{uint16_t(192),uint16_t(1000),uint16_t(5000)})
        for(bool mixed:{false,true})queueTrial(rate,228570,600,mixed,false,true);
    printf("Actual exact steady-period reuse: six 600-slot traces with scale change and stop horizon PASS\n");
    unsigned lines=0,steps=0;
    for(uint8_t primary:{X_AXIS,Y_AXIS}) {
        for(int sx:{1,-1})for(int sy:{1,-1})
            for(int n=1;n<=64;++n)for(int secondary=0;secondary<=n;++secondary) {
                queueXYPhaseTrial(primary,sx,sy,n,secondary);
                ++lines;steps+=n;
            }
        for(bool direct:{false,true})for(bool negative:{false,true})
            for(int inject:{1,7,30,70,100,140,159})queueBrakeTrial(primary,direct,inject,negative);
    }
    assert(lines==17152 && steps==732160);
    printf("Actual queued XY phase: %u lines, %u slots PASS\n",lines,steps);
    printf("Actual queued pause/direct braking: 56 requests, exact armed prefix, zero speed and resumed geometry PASS\n");
    assert(queueSlots>10000 && queueRestarts);
    printf("Actual queued one-slot energy executor: %lu completed slots, %lu zero-progress re-arms PASS\n",
           queueSlots,queueRestarts);
}
int main(){
#ifdef RFX_PANEL_JOG_PROFILE
    // Panel clicks and released holds start and end at rest. Exercise the
    // shortest slot and the lowest representable rest-to-rest rate.
    for (uint8_t axis : {X_AXIS,Z_AXIS}) {
        for (int sign : {-1,1}) {
            for (int32_t distance : {1,2,160,600}) {
                for (uint16_t rate : {uint16_t(2),uint16_t(4000)}) {
                    constexpr uint32_t acceleration=128000;
                    const unsigned visits=trial(axis,false,sign,0,true,rate,0,acceleration,distance);
                    for (unsigned at : {1U,visits/2,visits})
                        trial(axis,false,sign,at,true,rate,0,acceleration,distance);
                }
            }
        }
    }
    trial(X_AXIS,false,1,0,true,1600,0,128000,4000,false,true);
#endif
    for(uint8_t a=0;a<3;++a)for(int sign:{1,-1})for(bool stoppable:{false,true}){
        const bool z=a==Z_AXIS;const uint16_t vmax=z?11520:15238,exit=z?192:990;const uint32_t accel=z?128000:228570;
        trial(a,false,sign,0,stoppable,vmax,exit,accel,600,true);
        unsigned count=trial(a,false,sign,0,stoppable,vmax,exit,accel,600);
        for(unsigned at=1;at<=count;++at)trial(a,false,sign,at,stoppable,vmax,exit,accel,600);
        count=trial(a,false,sign,0,stoppable,vmax,exit,accel,2000);
        for(unsigned at=1;at<=count;at+=23)trial(a,false,sign,at,stoppable,vmax,exit,accel,2000);
    }
    for(int sign:{1,-1})for(bool stoppable:{false,true}){
        const unsigned count=trial(X_AXIS,true,sign,0,stoppable,15238,990,228570,600);
        for(unsigned at=1;at<=count;++at)trial(X_AXIS,true,sign,at,stoppable,15238,990,228570,600);
    }
    for(int32_t length:{1,2,31,32,33,506,519})for(uint16_t vmax:{uint16_t(192),uint16_t(11520),uint16_t(31250)}){
        unsigned count=trial(X_AXIS,false,1,0,true,vmax,192,128000,length);
        for(unsigned at=1;at<=count;at+=7)trial(X_AXIS,false,1,at,true,vmax,192,128000,length);
    }
    queueCandidateReplay();
    assert(maxTail>32);
    printf("Actual direct energy reference: %lu cases, %lu checked compare boundaries, max observed tail %u primary steps PASS\n",cases,stepsChecked,maxTail);
}
