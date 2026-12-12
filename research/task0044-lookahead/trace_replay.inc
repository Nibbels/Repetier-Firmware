
uint64_t diagonalRefillTicks() { return elapsedCpu; }
bool diagonalRefillTrace() { return std::getenv("RFX_DIAG_TRACE") != nullptr; }

// One isolated XY/E excerpt per process. Warm motors, ideal compare service,
// exact base ledger checks after drain. No real-time or device qualification.
static void trace(bool paced, bool diagonal=false) {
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
    unsigned interval=0,burst=0,pause=0;
    if (diagonal) {
        assert(std::scanf("%u%u%u",&interval,&burst,&pause)==3 && burst);
        paced=interval || pause;
    } else if (paced) assert(std::scanf("%u%u%u",&interval,&burst,&pause)==3 && burst);
    const auto* arrivals=diagonal ? std::getenv("RFX_DIAG_ARRIVALS") : nullptr;
    const bool jitter=arrivals && !std::strcmp(arrivals,"jitter");
    const bool irregular=arrivals && !std::strcmp(arrivals,"irregular");
    const bool bursts=arrivals && !std::strcmp(arrivals,"burst");
    assert(!arrivals || jitter || irregular || bursts || !std::strcmp(arrivals,"absolute"));
    const bool traceRefill=diagonal && diagonalRefillTrace();
    uint32_t jitterState=1;
    uint64_t due=0;
    unsigned slots=0,grid=0,packed=0,pairs=0,omitted=0,zeroE=0,leadChanges=0;
    unsigned empty=0,warmups=0,previousRate=0,low=UINT16_MAX,high=0,samples=0;
    unsigned stops=0,valleys=0;
    bool falling=false;
    uint64_t variation=0,idleTicks=0;
    unsigned interiorReverse=0, interiorLow=UINT16_MAX, interiorHigh=0;
    unsigned dips=0, lastRate=0, lastReverse=0;
    bool descending=false;
    // Independent logical G1 boundaries, also within a shared slot.
    // Measure length of the rounded XY chord per elapsed timer interval
    // and over every sliding window of eight complete commands.
    unsigned retired=0, primaryPulses=0, chordX=0, chordY=0;
    uint64_t previousTick=0, windowTicks[8]={};
    double windowLength[8]={}, xyLow=1e9, xyHigh=0, eightLow=1e9, eightHigh=0;
    int32_t e=0;
    const bool observeLead=std::getenv("RFX_DIAG_LEAD") != nullptr;
    unsigned mirrored=0, mirrorChanges=0;
    unsigned joins=0, heldPositive=0, changed=0, switches=0, switchChanges=0;
    auto tick=[&] {
        const auto count=ring.count();
        auto& m=ring.slot(ring.readIndex());
        if (count) {
            assert(m.queueTaskId()==QueueTask::None && m.isStepProfileReady());
            assert((paced && m.isWarmUp()) || (!m.isWarmUp() && !m.isZMove() && !m.isENegativeMove()));
        }
        const auto prior=Printer::extrusionOutput.leadSteps_;
        const auto rises=xyPulseRise[X_AXIS];
        const auto risesY=xyPulseRise[Y_AXIS];
        if (!count) idleTicks+=nextTimer1;
        primeTimerTick();
        leadChanges+=prior!=Printer::extrusionOutput.leadSteps_;
        if (diagonal) {
            // Fixed middle 60% in accepted G1 space. Attribute the actual
            // E pulse to its service time, even if its cause is earlier.
            const unsigned reverse=Extruder::current->reversePulses;
            if (retired>=n/5 && retired<n-n/5) {
                interiorReverse+=reverse-lastReverse;
                if (xyPulseRise[X_AXIS]!=rises || xyPulseRise[Y_AXIS]!=risesY) {
                    const unsigned rate=StepExecutor::queuedRate;
                    interiorLow=std::min(interiorLow,rate);
                    interiorHigh=std::max(interiorHigh,rate);
                    if (rate!=lastRate) {
                        if (descending && rate>lastRate) ++dips;
                        descending=rate<lastRate;
                        lastRate=rate;
                    }
                }
            }
            if (reverse!=lastReverse && std::getenv("RFX_DIAG_REVERSE"))
                std::fprintf(stderr,"E- tag=%u retired=%u pulses=%u ticks=%llu\n",
                             limit,retired,reverse-lastReverse,(unsigned long long)elapsedCpu);
            lastReverse=reverse;
            const unsigned dx=xyPulseRise[X_AXIS]-rises, dy=xyPulseRise[Y_AXIS]-risesY;
            if (dx || dy) {
                assert(count && dx<=1 && dy<=1 && (m.primaryAxis==X_AXIS ? dx : dy));
                chordX+=dx;
                chordY+=dy;
                if (++primaryPulses==unsigned(m.delta[m.primaryAxis])) {
                    assert(chordX==unsigned(m.delta[X_AXIS]) && chordY==unsigned(m.delta[Y_AXIS]));
                    const double x=chordX/double(scale[X_AXIS]), y=chordY/double(scale[Y_AXIS]);
                    const double length=std::sqrt(x*x+y*y);
                    assert(elapsedCpu>previousTick);
                    const auto duration=elapsedCpu-previousTick;
                    if (traceRefill)
                        std::fprintf(stderr,"xy tag=%u g1=%u tick=%llu duration=%llu x=%u y=%u queue=%u\n",
                            limit,retired+1,(unsigned long long)elapsedCpu,(unsigned long long)duration,
                            chordX,chordY,unsigned(count));
                    windowLength[retired%8]=length;
                    windowTicks[retired%8]=duration;
                    if (retired>=n/5 && retired<n-n/5) {
                        const double v=length*F_CPU/duration;
                        xyLow=std::min(v,xyLow);
                        xyHigh=std::max(v,xyHigh);
                        if (retired>=n/5+7) {
                            double travel=0;
                            uint64_t total=0;
                            for (unsigned j=0;j<8;++j) {
                                travel+=windowLength[j];
                                total+=windowTicks[j];
                            }
                            const double avg=travel*F_CPU/total;
                            eightLow=std::min(avg,eightLow);
                            eightHigh=std::max(avg,eightHigh);
                        }
                    }
                    previousTick=elapsedCpu;
                    primaryPulses=chordX=chordY=0;
                    ++retired;
                }
            }
        }
        if (!diagonal && paced && xyPulseRise[X_AXIS]!=rises) {
            assert(xyPulseRise[X_AXIS]==rises+1);
            // Completed primary rate, not the clock's next prepared root.
            // Compare the same 5..45 mm X interval for all paced strokes.
            const float distance=xyPulseRise[X_AXIS]/scale[X_AXIS];
            if (distance>=5.f && distance<=45.f) {
                const unsigned rate=StepExecutor::queuedRate;
                if (!rate) ++stops;
                if (samples && previousRate!=rate) {
                    variation+=std::abs(int(rate)-int(previousRate));
                    if (falling && rate>previousRate) ++valleys;
                    falling=rate<previousRate;
                }
                ++samples;
                previousRate=rate;
                low=std::min(low,rate);
                high=std::max(high,rate);
            }
        }
        if (ring.count()==count) return;
        // Only the foreground can reuse the retired slot. Read its immutable
        // geometry here, before the next G1 publication.
        assert(count && ring.count()==count-1);
        if (!ring.count()) {
            assert(!StepExecutor::queuedRate);
            ++empty;
        }
        if (m.isWarmUp()) { ++warmups; return; }
        // Observe the *net* change across the retiring Timer1 invocation.
        // Repeated G1 within one slot are not separate slot transitions.
        if (observeLead && ring.count() && StepExecutor::queuedRate) {
            const auto& next=ring.slot(ring.readIndex());
            const bool switched=m.primaryAxis!=next.primaryAxis;
            const bool different=prior!=Printer::extrusionOutput.leadSteps_;
            const bool mirror=switched && m.delta[X_AXIS]==next.delta[Y_AXIS] &&
                              m.delta[Y_AXIS]==next.delta[X_AXIS];
            if (switched && !mirror && !paced)
                assert(m.delta[X_AXIS]==m.delta[Y_AXIS] || next.delta[X_AXIS]==next.delta[Y_AXIS]);
            mirrored+=mirror;
            mirrorChanges+=mirror && different;
            ++joins;
            heldPositive+=!different && prior>0;
            changed+=different;
            switches+=switched;
            switchChanges+=switched && different;
        }
        ++slots;
        const bool repeat=m.flags & FLAG_REPEAT;
        packed+=repeat;
        if (m.joinFlags & FLAG_JOIN_GRID) ++grid;
        else if (m.stepProfile.vEnd) ++pairs;
        e+=m.delta[E_AXIS]*(1+repeat);
        if (!m.delta[E_AXIS]) zeroE+=1+repeat;
    };
    auto removePlaceholder=[&] {
        assert(!timer1Calls && ring.count());
        assert(ring.slot(ring.readIndex()).queueTaskId()==QueueTask::Pause);
        ring.activateFront();
        ring.retireFront();
        HAL::allowInterrupts();
    };
    float lastE=e0;
    int32_t x=x0step, y=y0step;
    for (unsigned i=0;i<n;++i) {
        while (ring.count() && ring.slot(ring.readIndex()).queueTaskId()==QueueTask::Pause
               && (ring.count()==MoveQueue::capacity || (paced && i>=20))) removePlaceholder();
        // The legacy stream paces after acceptance. An absolute stream keeps
        // the intended arrival fixed while eligibility waits for ring space.
        if (paced && i>=20) {
            int64_t gap=int64_t(interval)+(i%burst?0:pause);
            if (jitter) gap+=i%2 ? 250 : -250;
            if (irregular) {
                jitterState=jitterState*1664525U+1013904223U;
                gap+=int((jitterState>>16)%501)-250;
            }
            if (bursts) {
                const unsigned phase=(i-20)%23;
                gap+=phase==0 ? 900 : (phase<=3 ? -300 : 0);
            }
            assert(gap>=0);
            due=(arrivals ? due : elapsedCpu)+uint64_t(gap)*(F_CPU/1000000);
            if (due>=elapsedCpu) {
                while (elapsedCpu+nextTimer1<=due) tick(); // timer wins ties
                const uint32_t partial=uint32_t(due-elapsedCpu);
                if (!ring.count()) idleTicks+=partial;
                serviceEUntil(partial);
                nextTimer1-=partial;
            }
        }
        while (ring.count()==MoveQueue::capacity) tick();
        GCode c;
        assert(std::scanf("%f%f%f%f",&c.X,&c.Y,&c.E,&c.F)==4);
        x=std::lround(c.X*scale[X_AXIS]);
        y=std::lround(c.Y*scale[Y_AXIS]);
        lastE=c.E;
        const unsigned calls=timer1Calls;
        if (traceRefill)
            std::fprintf(stderr,"admit tag=%u g1=%u due=%llu tick=%llu ms=%u queue=%u\n",
                limit,i+1,(unsigned long long)due,(unsigned long long)elapsedCpu,
                unsigned(clockMs),unsigned(ring.count()));
        if (!Printer::queueGCodeCoordinates(&c)) ++omitted;
        assert(calls==timer1Calls);
        assert(Printer::moveTarget.machineMM(E_AXIS)==lastE);
        assert(Printer::cartesianPlanner.lastQueuedSteps(X_AXIS)==x);
        assert(Printer::cartesianPlanner.lastQueuedSteps(Y_AXIS)==y);
    }
    while (ring.count() && ring.slot(ring.readIndex()).queueTaskId()==QueueTask::Pause) removePlaceholder();
    while (ring.count()) tick();
    const auto motionTicks=elapsedCpu;
    if (observeLead)
        std::printf("joins %u heldPositive %u changed %u switches %u switchChanges %u mirrored %u mirrorChanges %u\n",
                    joins,heldPositive,changed,switches,switchChanges,mirrored,mirrorChanges);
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
    if (diagonal) {
        assert(!StepExecutor::queuedRate && empty && interiorLow<=interiorHigh);
        if (tool.reversePulses!=lastReverse && std::getenv("RFX_DIAG_REVERSE"))
            std::fprintf(stderr,"E- tag=%u drain pulses=%u\n",limit,tool.reversePulses-lastReverse);
        assert(retired==n && !primaryPulses && xyLow<=eightLow+1e-8 &&
               eightLow<=eightHigh && eightHigh<=xyHigh+1e-8);
        std::printf("diag %u %u %u %u %u %u %u %u %u %u %u %u %u %u %d %llu %.0f %.0f %.0f %.0f\n",
            limit,advance,interval,omitted,packed,grid,pairs,empty-1,interiorLow,interiorHigh,
            dips,interiorReverse,tool.forwardPulses,tool.reversePulses,int(e),
            (unsigned long long)motionTicks,1e6*xyLow,1e6*xyHigh,1e6*eightLow,1e6*eightHigh);
        return;
    }
    if (paced) {
        assert(samples && empty && n==1000 && !omitted && !xyPulseRise[Y_AXIS]);
        assert(!StepExecutor::queuedRate);
        if (!limit) assert(xyPulseRise[X_AXIS]==7619 && e==512);
        else assert(limit==1); // mixed_refill.py checks both absolute endpoints
        std::printf("pace %u %u %u %u %u %u %u %u %llu %u %u %u %u %llu %u %d %u %u %llu %llu\n",
            MoveQueue::capacity,advance,interval,burst,pause,samples,low,high,
            (unsigned long long)variation,valleys,stops,empty-1,warmups,(unsigned long long)idleTicks,
            xyPulseRise[X_AXIS],int(e),tool.forwardPulses,tool.reversePulses,
            (unsigned long long)motionTicks,(unsigned long long)elapsedCpu);
        return;
    }
    std::printf("lt%u G1 %u carry %.2f L%u omitted %u packed %u grid %u pair %u "
                "rest %u zeroE %u E %d peakLead %d changes %u forward %u reverse %u ticks %llu\n",
                limit,n,carry,advance,omitted,packed,grid,pairs,slots-grid-pairs,zeroE,
                int(e),peakLead,leadChanges,tool.forwardPulses,tool.reversePulses,
                (unsigned long long)motionTicks);
}
