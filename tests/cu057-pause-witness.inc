// Actual PrintPause and wait functions from the maintained lifecycle replay.
// ADC/PID are intentionally simulated in this fixture; the separate CU057
// thermal witnesses execute the actual conversion, PID, grants and scheduler.
// Characterizes the old behavior, not acceptance of a proposed fix.
void cu057PauseTargetLost() {
    auto& t0 = extruder[0].tempControl;
    Extruder::setTemperatureForExtruder(200.0f, 0);
#if NUM_EXTRUDER > 1
    Extruder::setTemperatureForExtruder(0.0f, 1);
#endif
    const auto y = Printer::directCurrentSteps[Y_AXIS];
    const auto z = Printer::directCurrentSteps[Z_AXIS];
    Printer::pause.request(PrintPause::Destination::Park);
    Printer::pause.serviceMotion();
    assert(Printer::pause.isWarmPause());
    const auto parkedY = Printer::directCurrentSteps[Y_AXIS];
    const auto parkedZ = Printer::directCurrentSteps[Z_AXIS];
    const auto parkedE = Printer::directCurrentSteps[E_AXIS];
    clockMs += EXTRUDER_CURRENT_PAUSE_DELAY + 1;
    Printer::pause.serviceStandby(clockMs);
    assert(Printer::pause.isSettled() && !Printer::pause.isWarmPause());
    assert(t0.targetTemperatureC == 100.0f && t0.paused == 100);
    t0.currentTemperatureC = 100.0f;
    unsigned ticks = 0;
    thermalWaitTick = [&] {
        assert(++ticks == 1);
        assert(Printer::pause.isReheating() && !Printer::pause.allowsQueueAdvance());
        assert(t0.targetTemperatureC == 200.0f && t0.paused == 0);
        // Operator-style off during service-first PauseResume. No terminal
        // stop is injected, so this is not the existing abort-during-heat case.
        Extruder::setTemperatureForExtruder(0.0f, 0);
    };
    uid.pressPlay();
    thermalWaitTick = nullptr;
    assert(ticks == 1 && t0.targetTemperatureC == 0 && t0.currentTemperatureC == 100.0f);
    assert(!Printer::printJob.commandsBlocked());
    // Old path marks a warm settled pause even though reheat never reached
    // the original 200 C target. The UI macro is a stub in this fixture.
    assert(Printer::pause.isWarmPause() && !Printer::pause.allowsQueueAdvance());
    assert(Printer::directCurrentSteps[Y_AXIS] == parkedY);
    assert(Printer::directCurrentSteps[Z_AXIS] == parkedZ);
    assert(Printer::directCurrentSteps[E_AXIS] == parkedE);
    uid.pressPlay();
    // The second Play now has no saved standby delta, thus takes the
    // ordinary ReturnRequested path, despite the unfulfilled request.
    assert(Printer::pause.allowsQueueAdvance() && !Printer::printJob.commandsBlocked());
    assert(Printer::directCurrentSteps[Y_AXIS] == y);
    assert(Printer::directCurrentSteps[Z_AXIS] == z);
    assert(t0.targetTemperatureC == 0);
    std::printf("CU057 pause target lost: first Play warm-settled without target, second Play queue allowed\n");
}
