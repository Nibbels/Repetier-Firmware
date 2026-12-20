// Exercise the real masked setter at both signed debt limits. A fractional
// target projects the old lead onto [floor,ceil] only without a forward
// balance. The nominal balance must never move, even at full release.
{
    const uint8_t mask=EXTRUDER_TIMSK;
    EXTRUDER_TIMSK |= _BV(EXTRUDER_OCIE);
    for (int32_t old : {0,1,2,3,4,16382,16383})
    for (int32_t residual : {-32767,-16383,-4,-1,0,1,4,16384})
    for (uint32_t floor : {0UL,1UL,2UL,3UL,16382UL,16383UL})
    for (uint32_t frac : {0UL,1UL,32768UL,65535UL}) {
        ExtrusionOutput sample;
        sample.setLeadSteps(old);
        sample.addSteps(residual);
        const int32_t high=int32_t(floor)+(frac!=0 && old+residual<=0);
        const int32_t target=old>high ? high : old<int32_t(floor) ? int32_t(floor) : old;
        sample.trackLead((floor<<16)|frac);
        assert(sample.nominalBalanceLocked()==residual && target<=16383);
        assert(sample.pendingSteps()==residual+target);
        sample.trackLead(0);
        assert(sample.nominalBalanceLocked()==residual && sample.pendingSteps()==residual);
    }
    EXTRUDER_TIMSK=mask;
}
// Decoded G1 to modal target to queue. Retirement is synthetic.
// task0044-grid.cpp covers the executor and the individual brake cuts.
auto& ring=PrintLine::queue;
PrintLine::replayQueuePublication=true;
Printer::setStepsPerMm(X_AXIS,128);
Printer::setStepsPerMm(E_AXIS,256);
Printer::axisMMPerSteps_[X_AXIS]=1.f/128;
Printer::axisMMPerSteps_[E_AXIS]=1.f/256;
Printer::menuExtrusionFactor=1;
Printer::extrusionOutput.setAdvanceEnabled(true);
Extruder::current->advanceL=35;
const auto resetPath = [&] {
    ring.clear();
    for (unsigned a=0;a<4;++a) {
        Printer::moveTarget.setMachineMM(a,0);
        if (a<3) Printer::cartesianPlanner.setAxisSteps(a,0);
    }
    Printer::extrusionPlanner.setLogicalPosition({0,0});
    Printer::extrusionPlanner.restoreStepRemainder(0);
};
for (unsigned path=0; path<3; ++path) {
    resetPath();
    unsigned x=0,e=0,sent=0,done=0,peak=0,grid=0,packed=0;
    constexpr unsigned commands=1024;
    while (done<commands) {
        while (sent<commands && ring.count()<MoveQueue::capacity) {
            x+=16-(path==2 ? sent%2 : 0);
            if (path) e+=2;
            GCode command;
            command.X=float(x)/128;
            if (path) command.E=float(e)/256;
            command.F=6000;
            assert(Printer::queueGCodeCoordinates(&command));
            ++sent;
            if (sent-done>peak) peak=sent-done;
        }
        assert(ring.count());
        auto* m=ring.activateFront();
        if (!m->isWarmUp()) {
            assert(m->queueTaskId()==QueueTask::None && m->isStepProfileReady());
            const bool twice=m->flags & FLAG_REPEAT;
            if (twice) ++packed;
            if (m->joinFlags & FLAG_JOIN_GRID) ++grid;
            for (unsigned copy=0;copy<=unsigned(twice);++copy) {
                assert(m->delta[X_AXIS]==16-int(path==2 ? done%2 : 0));
                assert(m->delta[E_AXIS]==(path ? 2 : 0));
                assert(done<sent);
                ++done;
            }
        }
        ring.retireFront();
        HAL::allowInterrupts();
    }
    assert(sent==commands && !ring.count());
    assert(Printer::cartesianPlanner.lastQueuedSteps(X_AXIS)==int32_t(x));
    assert(Printer::extrusionPlanner.stepRemainder()==0);
    std::printf("G1 stream %u: %u accepted, peak %u, %u packed, %u grid\n",
                path,sent,peak,packed,grid);
    if (path!=2) assert(peak==2*MoveQueue::capacity-1 && grid && packed);
    else assert(peak==MoveQueue::capacity && !packed && grid);
}

// Equal distances in the G-code do not imply equal integer deltas.
// Fill to capacity, retire one physical slot, then refill. Count each
// logical boundary once, keeping a shared slot separate from a grid exit.
const auto metric = [&](unsigned um, bool slope, unsigned eScale, double filamentPerMM,
                        unsigned advance, unsigned feed, unsigned jerk) {
    resetPath();
    Printer::extrusionOutput.postponeRelaxation(); // identical warm start, no warmup tasks
    Printer::extrusionOutput.setAdvanceEnabled(advance!=0);
    Extruder::current->advanceL=advance;
    Extruder::current->maxEJerk=jerk;
    const float scale[]={XYAXIS_STEPS_PER_MM,XYAXIS_STEPS_PER_MM,Printer::stepsPerMm(Z_AXIS),float(eScale)};
    const unsigned accel[]={MAX_ACCELERATION_UNITS_PER_SQ_SECOND_X,
                            MAX_ACCELERATION_UNITS_PER_SQ_SECOND_Y,0,EXT0_MAX_ACCELERATION};
    for (unsigned a : {X_AXIS,Y_AXIS,E_AXIS}) {
        Printer::setStepsPerMm(a,scale[a]);
        Printer::axisMMPerSteps_[a]=1.f/scale[a];
        const uint32_t steps=uint32_t(scale[a]*accel[a]);
        Printer::maxPrintAccelerationStepsPerSquareSecond[a]=steps;
        Printer::maxTravelAccelerationStepsPerSquareSecond[a]=steps;
    }
    const auto target = [&](unsigned i) {
        const double mm=double(i*um)/1000;
        GCode c;
        c.X=float(slope ? mm*3/5 : mm);
        c.Y=float(slope ? mm*4/5 : 0);
        c.E=float(mm*filamentPerMM);
        if (i==1) c.F=feed*60;
        return c;
    };
    const unsigned n=std::min(1000u,100000u/um);
    unsigned sent=0,done=0,peak=0,packed=0,grid=0,paired=0,zeroE=0;
    unsigned maskChanges=0,bridged=0;
    unsigned positiveRun=0,longestPositive=0;
    // After priming, collect the published braking ceiling at the first
    // slot about to retire. Exclude both fill and drain, and distinguish
    // internal repeat seams from actual inter-slot exits.
    const bool reference=um==50 && !slope && eScale==256 && filamentPerMM==0.04
        && advance==0 && feed==100 && jerk==12;
    uint32_t minimumExit=UINT32_MAX,maximumExit=0;
    unsigned measured=0;
    uint16_t fastestPair=0;
    int32_t x=0,y=0,e=0;
    while (done<n) {
        while (sent<n && ring.count()<MoveQueue::capacity) {
            auto c=target(++sent);
            assert(Printer::queueGCodeCoordinates(&c));
            peak=std::max(peak,sent-done);
        }
        assert(ring.count());
        const auto& m=*ring.activateFront();
        assert(!m.isWarmUp() && m.queueTaskId()==QueueTask::None && m.isStepProfileReady());
        const bool repeat=m.flags & FLAG_REPEAT;
        packed+=repeat;
        if (m.joinFlags & FLAG_JOIN_GRID) {
            assert(m.stepProfile.vEnd && m.lookahead.gridExit());
            if (reference && done>=100 && sent<n) {
                minimumExit=std::min(minimumExit,m.lookahead.gridExit());
                maximumExit=std::max(maximumExit,m.lookahead.gridExit());
                ++measured;
            }
            const auto* next=ring.following();
            assert(next);
            // At equal primary rate, verify the physical component
            // jump from integer pulses rather than the planner floats.
            const auto v=std::min(m.stepProfile.vMax,next->stepProfile.vMax);
            assert(m.primaryAxis==next->primaryAxis && m.primaryAxis<=Y_AXIS);
            double xy=0;
            for (unsigned k : {X_AXIS,Y_AXIS}) {
                const double a=double(m.delta[k])/m.delta[m.primaryAxis];
                const double b=double(next->delta[k])/next->delta[next->primaryAxis];
                xy+=(std::fabs(a-b)*v+3)/scale[k];
            }
            assert(xy<=Printer::xyJerkLimit()+1e-6);
            if (m.isEMove()!=next->isEMove()) {
                ++bridged;
                assert(m.stepProfile.advanceL==next->stepProfile.advanceL);
                assert(m.primaryAxis==next->primaryAxis && m.primaryAxis<=Y_AXIS);
                const double a=double(m.delta[E_AXIS])/m.delta[m.primaryAxis];
                const double b=double(next->delta[E_AXIS])/next->delta[m.primaryAxis];
                const auto rate=std::min(m.stepProfile.vMax,next->stepProfile.vMax);
                assert(std::fabs(a-b)*rate+3<=jerk*eScale);
            }
            ++grid;
        } else if (m.stepProfile.vEnd) {
            ++paired;
            fastestPair=std::max(fastestPair,m.stepProfile.vEnd);
            assert(ring.following());
            maskChanges+=m.isEMove()!=ring.following()->isEMove();
        }
        assert(bool(m.joinFlags & FLAG_JOIN_EXTRUDING)==(filamentPerMM>0));
        assert(!m.isXNegativeMove() && !m.isYNegativeMove() && !m.isZMove() && !m.isENegativeMove());
        for (unsigned copy=0; copy<=unsigned(repeat); ++copy) {
            assert(done<sent);
            const auto c=target(++done);
            x+=m.delta[X_AXIS];
            y+=m.delta[Y_AXIS];
            e+=m.delta[E_AXIS];
            zeroE+=m.delta[E_AXIS]==0;
            // A logical deposit and a slot carrying a positive base step
            // are distinct. Task0043 checks the latter on every activation.
            assert(m.isEPositiveMove()==(m.delta[E_AXIS]>0));
            positiveRun=m.isEPositiveMove() ? positiveRun+1 : 0;
            longestPositive=std::max(longestPositive,positiveRun);
            assert(x==std::lround(c.X*scale[X_AXIS]) && y==std::lround(c.Y*scale[Y_AXIS]));
            // Independent cumulative E demand, including fractional base-step carry.
            assert(e==std::lround(double(c.E)*eScale));
        }
        ring.retireFront();
        HAL::allowInterrupts();
    }
    // The first two slots were already protected on append. All other
    // internal boundaries must retain a positive planned connection.
    assert(sent==done && !ring.count() && packed+grid+paired==n-3);
    assert(x==Printer::cartesianPlanner.lastQueuedSteps(X_AXIS));
    assert(y==Printer::cartesianPlanner.lastQueuedSteps(Y_AXIS));
    assert(std::fabs(e+double(Printer::extrusionPlanner.stepRemainder())-double(target(n).E)*eScale)<0.001);
    if (um==50 && !slope && eScale==256 && filamentPerMM==0.04) {
        assert(zeroE==488 && e==512 && longestPositive==2);
        assert(bridged+maskChanges==974);
    }
    std::printf("metric %u um %s E%u ratio %.8f L%u V%u J%u bridged %u: %u G1 peak %u shared %u grid %u pair %u "
                "(E-mask changes %u, max exit %u steps/s) zeroE %u longestE %u XYZ/E %d %d 0 %d\n",
                um,slope ? "3:4" : "X",eScale,filamentPerMM,advance,feed,jerk,bridged,n,peak,packed,grid,paired,
                maskChanges,unsigned(fastestPair),zeroE,longestPositive,x,y,e);
    if (reference) {
        assert(measured>800 && !paired && minimumExit>0 && minimumExit<=maximumExit);
        std::printf("depth %u slots peak %u G1, %u exits, braking ceiling %.3f..%.3f mm/s\n",
                    unsigned(MoveQueue::capacity),peak,measured,
                    std::sqrt(double(minimumExit))/scale[X_AXIS],
                    std::sqrt(double(maximumExit))/scale[X_AXIS]);
    }
    return paired;
};
for (unsigned um : {10u,25u,50u,75u,100u,200u,500u})
for (bool slope : {false,true}) {
    metric(um,slope,256,0,0,100,6);
    for (unsigned eScale : {256u,280u})
        // Off, provisional factory value, historical range, controls.
        for (unsigned advance : {0u,20u,24u,25u,26u,27u,28u,29u,30u,31u,32u,35u,40u}) {
            metric(um,slope,eScale,0.04,advance,100,6);
            for (unsigned speed : {20u,60u,100u}) {
                const auto pairs=metric(um,slope,eScale,0.04,advance,speed,EXT0_MAX_START_FEEDRATE);
                // Every 50 um command uses the same unrounded axis basis
                // even though integer X alternates 7/8 and E alternates 0/1.
                if (!slope && um==50) assert(pairs==0);
            }
        }
}
// Exact half-step and one-step controls on the same straight 50 µm path.
for (unsigned advance : {0u,35u}) {
    assert(metric(50,false,256,1.0/25.6,advance,100,6)>900);
    assert(!metric(50,false,256,1.0/12.8,advance,100,6));
}
assert(!metric(50,false,256,0.04,0,60,6));

// RF2000v2 server trace N15..270. After the initial X reversal each
// 1/16 mm segment has one E step. The rounded X delta alternates between
// 9 and 10. L20 gives floor(65536 * 0.020 / (152.38 / 16)) = 137.
{
    resetPath();
    Printer::extrusionOutput.postponeRelaxation();
    Printer::extrusionOutput.setAdvanceEnabled(true);
    Extruder::current->advanceL=20;
    assert(Printer::stepsPerMm(X_AXIS)==152.38f && Printer::stepsPerMm(E_AXIS)==256.f);
    Printer::moveTarget.setMachineMM(X_AXIS,1432.f/152.38f);
    Printer::cartesianPlanner.setAxisSteps(X_AXIS,1432);
    unsigned nine=0,ten=0;
    for (unsigned i=1;i<=256;++i) {
        GCode c;
        c.X=float(i)/16;
        c.E=float(i)/256;
        c.F=4500;
        assert(Printer::queueGCodeCoordinates(&c));
        auto& m=*ring.activateFront();
        assert(m.isEPositiveMove() && m.delta[E_AXIS]==1);
        assert(Printer::extrusionPlanner.stepRemainder()==0);
        if (i==1) {
            assert(m.isXNegativeMove() && m.delta[X_AXIS]==1422 && m.stepProfile.advanceL==0);
        } else {
            assert(m.isPositiveMoveOfAxis(X_AXIS) && m.stepProfile.advanceL==137);
            nine+=m.delta[X_AXIS]==9;
            ten+=m.delta[X_AXIS]==10;
        }
        ring.retireFront();
        HAL::allowInterrupts();
    }
    assert(nine==122 && ten==133 && Printer::cartesianPlanner.lastQueuedSteps(X_AXIS)==2438);
}

// Check the gain itself against independent exact binary fractions.
// Suppress neither a real tiny extrusion nor the fractional E carry.
Printer::extrusionOutput.setAdvanceEnabled(true);
Extruder::current->advanceL=125; // Q16 multiplier = 8192
for (unsigned axis : {X_AXIS,Y_AXIS}) {
    Printer::setStepsPerMm(axis,128);
    Printer::axisMMPerSteps_[axis]=1.f/128;
}
for (unsigned axis : {X_AXIS,Y_AXIS})
for (int sign : {-1,1}) {
    const auto check=[&](float requested, float material, unsigned gain, int secondary=-1) {
        resetPath();
        Printer::extrusionOutput.postponeRelaxation();
        Printer::moveTarget.setMachineMM(axis,10.f);
        Printer::cartesianPlanner.setAxisSteps(axis,1280);
        MoveTarget draft=Printer::moveTarget;
        draft.setMachineMM(axis,10.f+sign*requested/128);
        draft.setMachineMM(E_AXIS,material/256);
        // A sub-step secondary change is still a change to the path.
        if (secondary>=0) draft.setMachineMM(secondary,0.125f*Printer::mmPerStep(secondary));
        assert(PrintLine::prepareQueueMoveActual(draft,QueueMoveMode::Ordinary,true,20,false,0,true)
               ==QueueMoveResult::Published);
        auto& m=ring.slot(ring.readIndex());
        assert(m.isPositiveMoveOfAxis(axis)==(sign>0));
        assert(m.stepProfile.advanceL==gain && m.joinFlags & FLAG_JOIN_EXTRUDING);
        assert(float(m.delta[E_AXIS])+Printer::extrusionPlanner.stepRemainder()==material);
    };
    check(7.625f,0.5f,537);   // floor(4096 / 7.625)
    check(7.625f,0.5f,512,axis==X_AXIS ? Y_AXIS : X_AXIS);
    check(7.625f,0.5f,512,Z_AXIS);
    // Both neighbours still round to one physical E step. Only the
    // requested amount at or below one uses unrounded XY geometry.
    check(7.625f,std::nextafter(1.f,0.f),1074);
    check(7.625f,1.f,1074);   // floor(8192 / 7.625)
    check(7.625f,std::nextafter(1.f,2.f),1024);
    check(7.625f,1.f,1024,axis==X_AXIS ? Y_AXIS : X_AXIS);
    check(7.625f,1.f,1024,Z_AXIS);
    check(1.625f,1.f,4096);
    check(7.9375f,1.f,1024);
    check(1.625f,0.5f,2048);  // > 1/8 relative gain change
    check(7.9375f,0.5f,512);  // < 1% jitter around eight steps
}

// Feed admission at 2 ms per eight steps across the 32-bit ms wrap.
// The first fourteen slots are protected pacing-fixture placeholders. Observe
// only the new slot: an old target must never be rewritten on arrival.
resetPath();
Printer::extrusionOutput.postponeRelaxation();
for (unsigned i=0;i<14;++i) ring.publishTask(QueueTask::Pause);
clockMs=UINT32_MAX-10;
const auto timed=[&](unsigned i, unsigned delay, unsigned axis) -> uint16_t {
    // Hold physical occupancy near 14 in every depth experiment so
    // neither the low-fill bias nor a full-ring release affects this rate.
    if (ring.count()>=15) {
        ring.activateFront();
        ring.retireFront();
        HAL::allowInterrupts();
    }
    clockMs+=delay;
    GCode c;
    if (axis==X_AXIS) c.X=float(i)*8/128;
    else c.Y=float(i)*8/128;
    c.F=6000;
    assert(Printer::queueGCodeCoordinates(&c));
    unsigned tail=(ring.writeIndex()+MoveQueue::capacity-1)%MoveQueue::capacity;
    return ring.slot(tail).stepProfile.vMax;
};
for (unsigned i=1;i<=9;++i) assert(timed(i,2,X_AXIS)>4000);
assert(timed(10,2,X_AXIS)==4000);
assert(timed(11,9,X_AXIS)==4000); // Delayed supply must not raise the ceiling.
for (unsigned i=12;i<=17;++i) assert(timed(i,2,X_AXIS)==4000);
// Eight intervals cover 23 ms. 64,000 / 23 = 2782, close one quarter
// of the deficit. The next 16 ms sample recovers only one eighth.
for (unsigned i=18;i<=25;++i) assert(timed(i,2,X_AXIS)==3696);
assert(timed(26,2,X_AXIS)==3734);
// Keep the first published move after expiry uncapped by stale supply.
assert(timed(27,1001,X_AXIS)>4000);
for (unsigned i=28;i<=35;++i) assert(timed(i,2,X_AXIS)>4000);
assert(timed(36,2,X_AXIS)==4000);
assert(timed(1,2,Y_AXIS)>4000); // a different primary starts a new sample
