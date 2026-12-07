void handleStartStandby(millis_t uTime) {
#if (MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2) && X45_IS_CASE_FAN
    CaseFan::service();
#endif
    if (Printer::printJob.emergencyLocked())
        return;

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

    /**
     * Check independent motor and heater inactivity thresholds
     */
    // A preceding service may have recorded activity after the initial clock sample.
    const millis_t inactivityTime = HAL::timeInMilliseconds();
    if (PrintLine::hasLines() || PrintLine::directMoveActive() || Printer::printJob.isBusy() || Printer::pause.blocksCalibration()) {
        Printer::inactivity.recordActivity(inactivityTime);
    } else {
        if (Printer::inactivity.heatTimeoutExpired(inactivityTime)) {
            // Autotune owns its power independently of normal targets.
            // Normal idle expiry never disables motion or auxiliary outputs.
            if (!Printer::heatingInhibited() && !TemperatureController::autotuneActive()) {
                for (uint8_t tool = 0; tool < NUM_EXTRUDER; ++tool) {
                    if (tempController[tool]->targetTemperatureC != 0 || HAL::outputDuty(tool)) {
                        Extruder::setTemperatureForExtruder(0, tool);
                        if (Printer::printJob.emergencyLocked()) return;
                    }
                }
                if (heatedBedController.targetTemperatureC != 0 || HAL::outputDuty(NUM_EXTRUDER))
                    Extruder::setHeatedBedTemperature(0);
            }
        } else {
            // Retain the former full-off latch lifecycle for mechanical stop.
            Printer::setAllSwitchedOff(false);
        }

        if (Printer::printJob.emergencyLocked()) return;
        if (Printer::inactivity.stepperTimeoutExpired(inactivityTime) && !Printer::areAllSteppersDisabled()) {
            Printer::disableAllSteppersNow();
            Commands::setFanSpeed((uint8_t)0);
        }
    }
}
