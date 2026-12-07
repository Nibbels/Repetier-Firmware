void handleStartStandby(millis_t uTime) {
#if (MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2) && X45_IS_CASE_FAN
    CaseFan::service();
#endif

    if (Printer::blockAll || Printer::printJob.emergencyLocked()) return;

    if (!Printer::pause.isPaused() && !Printer::startLine.active()) {
        const auto idleTransition = Printer::idleStatus.poll(uTime);
        // Preserve the existing coupling: a future status start also skips
        // this visit's inactivity processing. Changing it needs a separate policy review.
        if (idleTransition == IdleStatus::Transition::Deferred)
            return;
        if (idleTransition == IdleStatus::Transition::Ready && !PrintLine::hasLines() && !PrintLine::directMoveActive()) {
            Printer::printJob.finishPrintMotion();
            showIdle();
        }
    }

    const auto active = [] {
        return PrintLine::hasLines() || PrintLine::directMoveActive()
            || Printer::printJob.isBusy() || Printer::printJob.commandsBlocked()
            || Printer::pause.blocksCalibration() || Printer::startLine.active()
            || isAnyScanRunning() || TemperatureController::autotuneActive()
            || GCodeInput::flashScriptActive();
    };
    // Prior services can record a newer timestamp. Always sample afterwards.
    millis_t now = HAL::timeInMilliseconds();
    if (active()) {
        Printer::inactivity.recordActivity(now);
        return;
    }
    if (!Printer::heatingInhibited() && Printer::inactivity.heatTimeoutExpired(now)) {
        for (uint8_t channel = 0; channel < NUM_TEMPERATURE_LOOPS; ++channel) {
            if (tempController[channel]->targetTemperatureC == 0 && !HAL::outputDuty(channel))
                continue;
            if (channel == NUM_EXTRUDER) Extruder::setHeatedBedTemperature(0);
            else Extruder::setTemperatureForExtruder(0, channel);
            if (Printer::blockAll || Printer::printJob.emergencyLocked()) return;
            now = HAL::timeInMilliseconds();
            if (active()) {
                Printer::inactivity.recordActivity(now);
                return;
            }
            // A reentrant accepted heating request must get a fresh period.
            if (Printer::heatingInhibited() || !Printer::inactivity.heatTimeoutExpired(now)) break;
        }
    }
    // No idle path sets this full-off latch any more. Keep the existing
    // mechanical-stop owner until its complete consumer audit is approved.
    Printer::setAllSwitchedOff(false);
    if (Printer::inactivity.stepperTimeoutExpired(now) && !Printer::areAllSteppersDisabled()) {
        Printer::disableAllSteppersNow();
        Commands::setFanSpeed((uint8_t)0);
    }
}
