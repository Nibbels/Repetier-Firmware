// The panel movement fixture covers the direct-slot owner. Drive its two
// externally visible steps here: braking tail, then foreground accounting.
void overlappingJog() {
    const long x = Printer::directCurrentSteps[X_AXIS];
    const long y = Printer::directCurrentSteps[Y_AXIS];
    const long z = Printer::directCurrentSteps[Z_AXIS];
    Printer::pause.request(PrintPause::Destination::Park);
    Printer::pause.serviceMotion();
    PrintLine::direct.task = DIRECT_RUNNING;
    assert(!Printer::pause.resume() && !Printer::pause.allowsManualMove());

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
        assert(Printer::jogReleased && !Printer::pause.allowsManualMove());
        if (++polls == 1)
            assert(PrintLine::directMoveActive());
        else {
            assert(polls == 2 && !PrintLine::directMoveActive());
            Printer::jogOwnsDirect = false;
        }
    };
    duringHeatWait = [] {
        assert(!Printer::jogOwnsDirect && !PrintLine::directMoveActive());
        assert(!Printer::pause.allowsManualMove() && !Printer::pause.resume());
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

    bool braked = false;
    duringPeriodicActions = [&] {
        if (!braked) {
            assert(PrintLine::direct.task == DIRECT_RUNNING_STOPPING);
            assert(pause.manualExtrusionActive() && !pause.isReheating() && !pause.allowsManualMove());
            PrintLine::direct.task = DIRECT_IDLE;
            Printer::offsetRelativeStepsCoordinates(0, 0, 0, 3);
            braked = true;
        }
        if (advance)
            tickAdvanceInterrupt();
    };
    assert(pause.resume() && pause.allowsQueueAdvance());
    duringPeriodicActions = nullptr;
    assert(braked && !pause.manualExtrusionActive() && !Printer::extrusionOutput.pendingSteps());
    assert(motor() == parkedE + 3);
}
