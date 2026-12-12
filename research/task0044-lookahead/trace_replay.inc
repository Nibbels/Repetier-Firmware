
// One isolated XY/E excerpt per process. Warm motors, ideal compare service,
// exact base ledger checks after drain. No real-time or device qualification.
static void trace() {
    unsigned limit,n,advance;
    float x0,y0,e0,carry;
    assert(std::scanf("%u%u%f%u%f%f%f",&limit,&n,&carry,&advance,&x0,&y0,&e0)==7 && n);
    primeMotionFixture=true;
    PrintLine::linesCount=0;
    PrintLine::replayQueuePublication=true;
    Printer::menuExtrusionFactor=1;
    Printer::zMotion.configureTravel(zStepsPerMm,200);
    Printer::zMotion.setHomed(true);
    Printer::setZAxisSteps(448,0.35f);
    Printer::zMotion.setMotorReference(448);
    Extruder::current->maxEJerk=EXT0_MAX_START_FEEDRATE;
    const float scale[]={XAXIS_STEPS_PER_MM,YAXIS_STEPS_PER_MM,0.f,256.f};
    const unsigned accel[]={MAX_ACCELERATION_UNITS_PER_SQ_SECOND_X,
                            MAX_ACCELERATION_UNITS_PER_SQ_SECOND_Y,0,EXT0_MAX_ACCELERATION};
    for (unsigned a : {X_AXIS,Y_AXIS,E_AXIS}) {
        Printer::setStepsPerMm(a,scale[a]);
        Printer::axisMMPerSteps_[a]=1.f/scale[a];
        const uint32_t steps=uint32_t(scale[a]*accel[a]);
        Printer::maxPrintAccelerationStepsPerSquareSecond[a]=steps;
        Printer::maxTravelAccelerationStepsPerSquareSecond[a]=steps;
    }
    const int32_t x0step=std::lround(x0*scale[X_AXIS]), y0step=std::lround(y0*scale[Y_AXIS]);
    Printer::setXAxisSteps(x0step,x0);
    Printer::setYAxisSteps(y0step,y0);
    Printer::xyMotion.setMotorSteps(X_AXIS,x0step);
    Printer::xyMotion.setMotorSteps(Y_AXIS,y0step);
    Printer::setEPositionMM(e0);
    Printer::extrusionPlanner.restoreStepRemainder(carry);
    Printer::extrusionOutput.setStepInterval(PhysicalEClock::prepareInterval(25.f,scale[E_AXIS]));
    motorWake.afterAsserted(0x1f,0);
    motorWake.service(27);
    clockMs=27;
    Printer::extrusionOutput.postponeRelaxation();
    Printer::extrusionOutput.setAdvanceEnabled(advance!=0);
    Extruder::current->advanceL=advance;
    auto& ring=PrintLine::queue;
    // Simulate sufficient prior occupancy for admission only. Remove all
    // placeholders before the first timer service. Start and end at rest.
    for (unsigned i=0;i<MOVE_CACHE_LOW;++i) ring.publishTask(QueueTask::Pause);
    unsigned slots=0,grid=0,packed=0,pairs=0,omitted=0,zeroE=0,leadChanges=0;
    int32_t e=0;
    auto consume=[&] {
        assert(ring.count());
        auto& m=ring.slot(ring.readIndex());
        if (m.queueTaskId()==QueueTask::Pause) {
            assert(!timer1Calls);
            ring.activateFront();
            ring.retireFront();
            HAL::allowInterrupts();
            return;
        }
        assert(m.isStepProfileReady() && !m.isWarmUp() && !m.isZMove());
        assert(!m.isENegativeMove() && m.queueTaskId()==QueueTask::None);
        ++slots;
        const bool repeat=m.flags & FLAG_REPEAT;
        packed+=repeat;
        if (m.joinFlags & FLAG_JOIN_GRID) ++grid;
        else if (m.stepProfile.vEnd) ++pairs;
        e+=m.delta[E_AXIS]*(1+repeat);
        if (!m.delta[E_AXIS]) zeroE+=1+repeat;
        const auto count=ring.count();
        while (ring.count()==count) {
            const auto prior=Printer::extrusionOutput.leadSteps_;
            primeTimerTick();
            leadChanges+=prior!=Printer::extrusionOutput.leadSteps_;
        }
        assert(ring.count()==count-1);
    };
    float lastE=e0;
    int32_t x=x0step, y=y0step;
    for (unsigned i=0;i<n;++i) {
        if (ring.count()==MoveQueue::capacity) consume();
        GCode c;
        assert(std::scanf("%f%f%f%f",&c.X,&c.Y,&c.E,&c.F)==4);
        x=std::lround(c.X*scale[X_AXIS]);
        y=std::lround(c.Y*scale[Y_AXIS]);
        lastE=c.E;
        if (!Printer::queueGCodeCoordinates(&c)) ++omitted;
        assert(Printer::moveTarget.machineMM(E_AXIS)==lastE);
        assert(Printer::cartesianPlanner.lastQueuedSteps(X_AXIS)==x);
        assert(Printer::cartesianPlanner.lastQueuedSteps(Y_AXIS)==y);
    }
    while (ring.count()) consume();
    const auto motionTicks=elapsedCpu;
    drainAll();
    assert(n==slots+packed+omitted);
    expectPosition(x,y,0,0);
    assert(xyPulseBalance[X_AXIS]==x-x0step && xyPulseBalance[Y_AXIS]==y-y0step);
    assert(xyPulseRise[X_AXIS]==xyPulseFall[X_AXIS] && xyPulseRise[Y_AXIS]==xyPulseFall[Y_AXIS]);
    assert(std::fabs(e+Printer::extrusionPlanner.stepRemainder()-((lastE-e0)*scale[E_AXIS]+carry))<0.001f);
    const auto& tool=*Extruder::current;
    assert(e==tool.deliveredSteps && int(tool.forwardPulses)-int(tool.reversePulses)==e);
    assert(Extruder::stepPulses==Extruder::trailingEdges);
    assert(advance || (!peakLead && !tool.reversePulses));
    std::printf("lt%u G1 %u carry %.2f L%u omitted %u packed %u grid %u pair %u "
                "rest %u zeroE %u E %d peakLead %d changes %u forward %u reverse %u ticks %llu\n",
                limit,n,carry,advance,omitted,packed,grid,pairs,slots-grid-pairs,zeroE,
                int(e),peakLead,leadChanges,tool.forwardPulses,tool.reversePulses,
                (unsigned long long)motionTicks);
}
