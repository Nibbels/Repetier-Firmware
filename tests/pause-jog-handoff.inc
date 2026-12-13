// The panel movement fixture covers the direct-slot owner. Drive its two
// externally visible steps here: braking tail, then foreground accounting.
void overlappingJog() {
    const long x = Printer::directCurrentSteps[X_AXIS];
    const long y = Printer::directCurrentSteps[Y_AXIS];
    const long z = Printer::directCurrentSteps[Z_AXIS];
    Printer::pause.request(PrintPause::Destination::Park);
    Printer::pause.serviceMotion();
    PrintLine::direct.task = DIRECT_RUNNING;
    assert(!Printer::pause.resume() && !Printer::canStartPanelJog());

    Printer::pause.serviceStandby(clockMs + EXTRUDER_CURRENT_PAUSE_DELAY + 1);
    assert(Printer::pause.isSettled() && !Printer::pause.isWarmPause());
    Printer::jogOwnsDirect = true;
    PrintLine::direct.task = DIRECT_RUNNING_STOPPABLE;
    Printer::directCurrentSteps[X_AXIS] += 350;
    Printer::directCurrentSteps[Y_AXIS] -= 170;
    const long e = Printer::directCurrentSteps[E_AXIS];
    Printer::pause.extrudeManually(8);
    assert(Printer::directCurrentSteps[E_AXIS] == e && !Printer::pause.manualExtrusionActive());

    unsigned polls = 0;
    duringPeriodicActions = [&] {
        assert(Printer::jogReleased && !Printer::canStartPanelJog());
        if (++polls == 1)
            assert(PrintLine::directMoveActive());
        else {
            assert(polls == 2 && !PrintLine::directMoveActive());
            Printer::jogOwnsDirect = false;
        }
    };
    duringHeatWait = [] {
        assert(!Printer::jogOwnsDirect && !PrintLine::directMoveActive());
        assert(!Printer::canStartPanelJog() && !Printer::pause.resume());
    };
    assert(Printer::pause.resume() && Printer::pause.isWarmPause());
    duringHeatWait = nullptr;
    duringPeriodicActions = nullptr;
    assert(polls == 2 && PrintLine::stopRequests == 1);
    // The fixture emitted another 32 Z steps while braking. Play must
    // return from the actual physical endpoint on all axes.
    assert(Printer::pause.resume() && Printer::pause.allowsQueueAdvance());
    assert(Printer::directCurrentSteps[X_AXIS] == x && Printer::directCurrentSteps[Y_AXIS] == y);
    assert(Printer::directCurrentSteps[Z_AXIS] == z && Printer::directCurrentSteps[E_AXIS] == 0);
}

void tickAdvanceInterrupt();

void stopManualExtrusionAtPlay(bool advance) {
    auto& pause = Printer::pause;
    const int32_t travelBefore = pause.manualTravelStepsLocked();
    const auto motor = [&] {
        return advance ? long(Extruder::current->deliveredSteps) : Printer::directCurrentSteps[E_AXIS];
    };
    pause.request(PrintPause::Destination::Park);
    pause.serviceMotion();
    const long parkedE = motor();
    // The test slot remains in flight after admission. The plant delivers
    // only its three-step tail below, rather than the whole 100-step request.
    clipReturn[E_AXIS] = true;
    duringMove = [](long, long, long, long e) {
        assert(!e && Printer::pause.manualExtrusionActive());
        PrintLine::direct.task = DIRECT_RUNNING;
    };
    pause.extrudeManually(100);
    duringMove = nullptr;
    clipReturn[E_AXIS] = false;
    assert(PrintLine::directMoveActive() && motor() == parkedE);
    assert(pause.manualTravelStepsLocked() == travelBefore);

    bool braked = false;
    duringPeriodicActions = [&] {
        if (!braked) {
            assert(PrintLine::direct.task == DIRECT_RUNNING_STOPPING);
            assert(pause.manualExtrusionActive() && !pause.isReheating() && !Printer::canStartPanelJog());
            PrintLine::direct.task = DIRECT_IDLE;
            Printer::offsetRelativeStepsCoordinates(0, 0, 0, 3);
            braked = true;
        }
        if (advance)
            tickAdvanceInterrupt();
        assert(pause.manualTravelStepsLocked() - travelBefore == motor() - parkedE);
    };
    assert(pause.resume() && pause.allowsQueueAdvance());
    duringPeriodicActions = nullptr;
    assert(braked && !pause.manualExtrusionActive() && !Printer::extrusionOutput.pendingSteps());
    assert(motor() == parkedE + 3);
    // The prefix above was observed before Play closed Move. Successful
    // return also cancels the pause context and resets its display origin.
    assert(pause.manualTravelStepsLocked() == 0);
}

void assertIdlePanelEOwnership() {
    assert(!PrintLine::directMoveActive() && Printer::pause.blocksCalibration());
    assert(!Printer::canStartPanelJog());
    clockMs += 5;
    // The heat preference now has a five-minute minimum and M84 uses
    // seconds. Age the activity timestamp, not the simulated plant clock,
    // so both real deadlines have expired before this active-owner visit.
    auto& inactivity = Printer::inactivity;
    inactivity.recordActivity(clockMs - uint32_t(300001));
    assert(inactivity.heatTimeoutExpired(clockMs) && inactivity.stepperTimeoutExpired(clockMs));
    handleStartStandby(clockMs);
    assert(!inactivity.heatTimeoutExpired(clockMs));
    assert(!inactivity.stepperTimeoutExpired(clockMs) && motorShutdowns == 0);
}

void panelExtrusionOwnership() {
    auto& output = Printer::extrusionOutput;
    auto& timeout = Printer::inactivity;
    const long e = Printer::directCurrentSteps[E_AXIS];
    const auto pulses = Extruder::stepPulses;
    assert(Printer::printJob.isPrinting());
    PrintLine::linesCount = 1;
    extrudeFromPanel();
    PrintLine::linesCount = 0; // Between host refill packets the job still owns the printer.
    extrudeFromPanel(UI_ACTION_RF_EXTRUDER_RETRACT);
    uid.menuLevel = 0;
    uid.menuPos[0] = 1;
    extrudeFromPanel();
    assert(Commands::panelFeedrateRequest == Printer::feedrateMultiplier() + 1);
    extrudeFromPanel(UI_ACTION_RF_EXTRUDER_RETRACT);
    assert(Commands::panelFeedrateRequest == Printer::feedrateMultiplier() - 1);
    uid.menuLevel = 1;
    Printer::printJob.finishPrintMotion();
    GCode homing;
    hostFrame = &homing; // An active homing/heating frame can pump this same UI.
    extrudeFromPanel();
    assert(Printer::directCurrentSteps[E_AXIS] == e && Extruder::stepPulses == pulses);
    hostFrame = nullptr;

    // CU-068: manual E at idle is not a logical-coordinate operation.
    Printer::setEPositionMM(42.5f, 0.000125f);
    Printer::extrusionPlanner.restoreStepRemainder(0.25f);
    const auto ecmpCarry = ExtrusionCompensation::prepareRatio(0.375f);
    Printer::extrusionCompensation.restoreRemainderUnits(ecmpCarry);
    const auto eMode = Printer::gcodeModes.relativeE();
    const auto travelBefore = Printer::pause.manualTravelStepsLocked();
    assert(travelBefore == 0);
    const auto motorBefore = Extruder::current->deliveredSteps;
    output.setAdvanceEnabled(true);
    assert(timeout.setHeatPreference(1)); // 300 s
    assert(timeout.setStepperTimeoutSeconds(1)); // volatile M84 seconds
    bool lastPulse = false;
    duringMove = [](long, long, long, long steps) {
        assert(steps == Printer::manualExtrusionSteps() && Printer::extrusionOutput.pendingSteps() == steps);
        assert(Printer::pause.manualTravelStepsLocked() == 0);
        assertIdlePanelEOwnership(); // Before the first foreground drain().
    };
    duringPeriodicActions = [&] {
        assert(output.pendingSteps() > 0);
        assertIdlePanelEOwnership();
        if (output.pendingSteps() == 1) {
            hostFrame = &homing; // FIFO receives a new command while the last pulse is due.
            lastPulse = true;
        }
        fireAdvanceCompare();
        assert(Printer::pause.manualTravelStepsLocked() - travelBefore ==
               Extruder::current->deliveredSteps - motorBefore);
    };
    extrudeFromPanel();
    duringMove = nullptr;
    duringPeriodicActions = nullptr;
    assert(lastPulse && !output.pendingSteps() && !Printer::pause.blocksCalibration());
    assert(Extruder::stepPulses == pulses + Printer::manualExtrusionSteps());
    assert(Printer::pause.manualTravelStepsLocked() == travelBefore + Printer::manualExtrusionSteps());
    assert(Printer::moveTarget.machineMM(E_AXIS) == 42.5f);
    assert(Printer::moveTarget.remainderMM(E_AXIS) == 0.000125f);
    assert(Printer::extrusionPlanner.stepRemainder() == 0.25f);
    assert(Printer::extrusionCompensation.remainderUnits() == ecmpCarry);
    assert(Printer::gcodeModes.relativeE() == eMode);
    // Preview the next host E coordinate through the actual modal staging
    // and quantizer, without publishing motion or resetting the idle timer.
    // The widened sum is an independent oracle for this small exact domain.
    auto preview = [&](float value, bool relative, int32_t steps, float carry) {
        MoveTarget draft = Printer::moveTarget;
        assert(stageModalCoordinate(draft,E_AXIS,value,relative));
        const float mm = draft.machineMM(E_AXIS), remainder = draft.remainderMM(E_AXIS);
        const double expected = relative ? double(42.5f)+double(0.000125f)+double(value) : double(value);
        assert(double(mm)+double(remainder)==expected);
        ExtrusionPlanner::Prepared next{};
        assert(Printer::extrusionPlanner.prepareSteps({mm,remainder},1.0f,280.0f,next));
        assert(next.steps==steps && next.remainder==carry);
    };
    preview(43.0f,false,140,0.214996337890625f);
    preview(0.25f,true,70,0.25f);
    preview(-0.25f,true,-70,0.25f);
    preview(0.0f,true,0,0.25f);
    assert(Printer::moveTarget.machineMM(E_AXIS)==42.5f);
    assert(Printer::moveTarget.remainderMM(E_AXIS)==0.000125f);
    assert(Printer::extrusionPlanner.stepRemainder()==0.25f);
    assert(!Printer::canStartPanelJog());
    hostFrame = nullptr;
    assert(Printer::canStartPanelJog());

    // The same observer follows negative filament pulses and does not count
    // debt canceled by a DMS inhibit. The physical pulse ledger is the oracle.
    const auto exercise = [&](int action, unsigned stopAfter) {
        const auto origin = Printer::pause.manualTravelStepsLocked();
        const auto physical = Extruder::current->deliveredSteps;
        duringPeriodicActions = [&] {
            fireAdvanceCompare();
            const auto displacement = Extruder::current->deliveredSteps - physical;
            assert(Printer::pause.manualTravelStepsLocked() - origin == displacement);
            if (stopAfter && static_cast<unsigned>(std::abs(displacement)) >= stopAfter) {
                const int16_t discarded = output.inhibit(ExtrusionOutput::Inhibit::Pressure);
                Printer::pause.discardPendingExtrusion(discarded);
                assert(Printer::pause.manualTravelStepsLocked() - origin == displacement);
            }
        };
        extrudeFromPanel(action);
        duringPeriodicActions = nullptr;
        assert(Printer::pause.manualTravelStepsLocked() - origin ==
               Extruder::current->deliveredSteps - physical);
        output.allow(ExtrusionOutput::Inhibit::Pressure);
    };
    exercise(UI_ACTION_RF_EXTRUDER_RETRACT, 0);
    exercise(UI_ACTION_RF_EXTRUDER_OUTPUT, 3);
    // Idle admission can inherit an Advance suffix after the previous
    // queued path released its lead. Both signs, including cancellation
    // against the new gesture, must match emitted pulses rather than the
    // freshly requested nominal distance.
    for (int16_t suffix : {int16_t(3), int16_t(-3)}) {
        const auto origin = Printer::pause.manualTravelStepsLocked();
        output.addSteps(suffix);
        exercise(UI_ACTION_RF_EXTRUDER_OUTPUT, 0);
        assert(Printer::pause.manualTravelStepsLocked() - origin == Printer::manualExtrusionSteps() + suffix);
        output.addSteps(suffix);
        exercise(UI_ACTION_RF_EXTRUDER_OUTPUT, 2);
    }
    const auto blockedTravel = Printer::pause.manualTravelStepsLocked();
    sample(EMERGENCY_STOP_DIGITS_MAX + 1, 2 * expectedStopSamples);
    exercise(UI_ACTION_RF_EXTRUDER_OUTPUT, 0);
    assert(Printer::pause.manualTravelStepsLocked() == blockedTravel);
    sample(0, 2 * expectedStopSamples);

    // A terminal transaction may discard its pending debt before cancel.
    // Move closes then; cancellation invalidates the observer instead of
    // interpreting discarded debt as emitted pulses or reviving an old frame.
    bool canceled = false;
    duringPeriodicActions = [&] {
        fireAdvanceCompare();
        output.inhibit(ExtrusionOutput::Inhibit::Emergency);
        Printer::pause.cancelLocked();
        assert(Printer::printJob.beginMechanicalStop());
        canceled = true;
    };
    extrudeFromPanel();
    duringPeriodicActions = nullptr;
    assert(canceled && Printer::pause.manualTravelStepsLocked() == 0);
    assert(!Printer::pause.blocksCalibration());
    Printer::printJob=PrintJob{};
    output.allow(ExtrusionOutput::Inhibit::Emergency);
    assert(Printer::moveTarget.machineMM(E_AXIS)==42.5f);
    assert(Printer::moveTarget.remainderMM(E_AXIS)==0.000125f);
    assert(Printer::extrusionPlanner.stepRemainder()==0.25f);
    assert(timeout.setHeatPreference(0));
    clockMs += 1001; // strict > 1 s after the last active visit
    assert(timeout.stepperTimeoutExpired(clockMs));
    handleStartStandby(clockMs);
    assert(motorShutdowns == 1);
}
