#include "Repetier.h"
#include "StepExecutor.h"

namespace {
constexpr millis_t standbyDelayMs = EXTRUDER_CURRENT_PAUSE_DELAY < 30000 ? 30000 : EXTRUDER_CURRENT_PAUSE_DELAY;
constexpr millis_t reheatGraceMs = 240000;
}

PrintPause Printer::pause;

bool PrintPause::acceptsPauseRequest() const {
    return allowsQueueAdvance() && !Printer::printJob.commandsBlocked() && !Printer::printJob.machineFaulted() && !isAnyScanRunning();
}

void PrintPause::request(Destination destination) {
    InterruptProtectedBlock noInts;
    if (!acceptsPauseRequest())
        return;

    Printer::senseOffsetControl.revokeObservationLocked();
    phase_ = destination == Destination::Park ? Phase::RetractAndParkRequested : Phase::RetractRequested;
}

void PrintPause::queueRequest(Destination destination) {
    while (PrintLine::queuedMoveCount() >= MoveQueue::capacity) {
        if (!acceptsPauseRequest())
            return;
        Commands::checkForPeriodicalActions(Processing);
    }

    {
        InterruptProtectedBlock noInts;
        if (!acceptsPauseRequest())
            return;
        PrintLine::queueTask(destination == Destination::Park ? QueueTask::PauseAndPark : QueueTask::Pause);
    }

    // Another pause can take effect while the request waits for its place in the queue.
    while (acceptsPauseRequest() && (PrintLine::hasLines() || Printer::needsCMPwait()))
        Commands::checkForPeriodicalActions(Processing);
}

void PrintPause::pressPause() {
    // Calibration owns its own stop/abort state; a print pause cannot freeze it.
    if (isAnyScanRunning())
        return;
    if (allowsQueueAdvance()) {
        if (!PrintLine::hasLines()) {
            Com::printFLN(PSTR("Cannot pause: no queued motion"));
            showError(ui_text_pause, ui_text_operation_denied);
            return;
        }
        if (!Printer::areAxisHomed()) {
            Com::printFLN(PSTR("Cannot pause: home axes first"));
            showError(ui_text_pause, ui_text_home_unknown);
            return;
        }

        Com::printFLN(PSTR("Pausing print"));
        request(Destination::InPlace);
        waitUntilSettled();
        return;
    }

    if (!isSettled() || Printer::printJob.machineFaulted())
        return;

    if (!parked_) {
        phase_ = Phase::ParkRequested;
        Com::printFLN(PSTR("Moving to pause position"));
        waitUntilSettled();
        return;
    }

    if (isWarmPause()) {
        const millis_t now = HAL::timeInMilliseconds();
        Printer::idleStatus.schedule(now + 30000);
        standbyAt_ = now;
        UI_STATUS_UPD(UI_TEXT_COOLING_DOWN);
    }
}

bool PrintPause::resume() {
    const bool manualE = phase_ == Phase::ManualExtrusion || phase_ == Phase::StandbyManualExtrusion;
    const Phase stopping = manualE ? Phase::FinishingManualExtrusion : Phase::SettlingExtrusion;
    {
        InterruptProtectedBlock noInts;
        if ((!isSettled() && !manualE) || Printer::printJob.machineFaulted())
            return false;

        if (Printer::panelJogActive())
            Printer::releasePanelJog();
        else if (manualE || PrintLine::hasStoppableDirectMove())
            PrintLine::stopDirectMove();
        else if (PrintLine::directMoveActive())
            return false;

        // Keep counting a hand extrusion through its brake tail and COMPA drain.
        phase_ = stopping;
    }
    if (!finishExtrusion(stopping))
        return true;
    if (manualE)
        finishManualExtrusion();
    phase_ = Phase::Reheating;

    Printer::idleStatus.cancel();
    UI_STATUS_UPD(UI_TEXT_CONTINUING);
    uid.exitmenu();

    Drv8711::setExtruderStandby(false);
    const auto intent = prepareTemperatureRestore();
    const auto result = restoreExtruderTemperatures(intent);
    if (!isReheating() || Printer::printJob.machineFaulted() || Printer::printJob.externalChangesBlocked())
        return true; // Stop/terminal owner may already have taken over.

    if (result == RestoreResult::Satisfied && intent == RestoreIntent::NewTargets) {
        // A first Play restores the temperature. A second Play verifies it
        // again before returning to print.
        const millis_t now = HAL::timeInMilliseconds();
        UI_STATUS_UPD(UI_TEXT_CONTINUING_READY);
        Printer::idleStatus.schedule(now + 30000);
        settle(now, reheatGraceMs);
    } else if (result == RestoreResult::NotRequired || result == RestoreResult::Satisfied) {
        phase_ = Phase::ReturnRequested;
        waitUntilSettled();
    } else {
        // A previous individual wait may have scheduled idle Ready. Neither
        // that nor the absence of a saved drop authorizes returning to print.
        Printer::idleStatus.cancel();
        UI_STATUS_UPD(UI_TEXT_PAUSED);
        settle(HAL::timeInMilliseconds());
        showWarning(ui_text_pause, ui_text_operation_denied);
    }
    return true;
}

void PrintPause::cancel() {
    {
        InterruptProtectedBlock lock;
        cancelLocked();
    }
    // A terminal stop retains holding torque until reboot.
    if (!Printer::printJob.machineFaulted())
        Drv8711::setExtruderStandby(false);
}

void PrintPause::cancelLocked() {
    // A pause that ended between samples still invalidates the old DMS window.
    Printer::senseOffsetControl.revokeObservationLocked();
    parked_ = false;
    // The terminal/stop page closes Move. Invalidate its observation before
    // the return ledger is cleared, including a reentrant idle-E wait frame.
    manualTravelActive_ = false;
    manualTravelSteps_ = 0;
    extruderReturnSteps_ = 0;
    for (auto& state : temperatureRestore_)
        state = 0;
    phase_ = Phase::Running;
}

void PrintPause::serviceMotion() {
    // A canceled phase can return to Running while a transition still
    // owns a foreground wait frame. Do not start a second transition
    // until the first has unwound; periodic thermal service still runs.
    if (servicingMotion_ || !isPaused() || isAnyScanRunning() ||
        PrintLine::directMoveActive() || Printer::printJob.machineFaulted() || StepExecutor::queuedMotionMoving())
        return;
    servicingMotion_ = true;
    dispatchPendingMotion();
    servicingMotion_ = false;
}

__attribute__((noinline)) void PrintPause::dispatchPendingMotion() {
    switch (phase_) {
    case Phase::RetractRequested:
        retract(Destination::InPlace);
        break;
    case Phase::RetractAndParkRequested:
        retract(Destination::Park);
        break;
    case Phase::ParkRequested:
        park();
        break;
    case Phase::ReturnRequested:
        returnToPrint();
        break;
    case Phase::ManualExtrusion:
    case Phase::StandbyManualExtrusion: {
        InterruptProtectedBlock lock;
        if (Printer::extrusionOutput.drain()) {
            finishManualExtrusion();
            phase_ = phase_ == Phase::ManualExtrusion ? Phase::Paused : Phase::Standby;
        }
        break;
    }
    default:
        break;
    }
}

void PrintPause::serviceStandby(uint32_t now) {
    if (!isWarmPause() || static_cast<int32_t>(now - standbyAt_) <= 0)
        return;

    Drv8711::setExtruderStandby(true);
    Com::printFLN(PSTR("Pause: cooling down"));
    for (uint8_t i = 0; i < NUM_EXTRUDER; ++i) {
        auto& state = temperatureRestore_[i];
        const uint8_t previous = state;
        if (previous && previous <= maxStandbyDropC)
            continue; // Already lowered in this pause (including repark).
        const float target = extruder[i].tempControl.targetTemperatureC;
        const uint8_t drop = static_cast<uint8_t>(RMath::clamp(target, 0.0f, float(maxStandbyDropC)));
        const bool accepted = Extruder::setTemperatureForExtruder(target - drop, i,
            TemperatureController::TargetRequest::Pause);
        if (!isWarmPause())
            return;
        const bool cancelled = Printer::printJob.machineFaulted() || Printer::printJob.externalChangesBlocked();
        // Cooling a previously failed target must not recreate a restore right.
        // An unused/off hotend with no obligation remains unused.
        if (previous != restoreFailed && (drop || previous == verifyTarget))
            state = accepted && drop && !cancelled && state != restoreFailed ? drop : restoreFailed;
        if (cancelled)
            return;
    }
    phase_ = Phase::Standby;
}

void PrintPause::hotendTargetChanged(uint8_t channel, HotendTargetChange change) {
    if (channel >= NUM_EXTRUDER)
        return;
    auto& state = temperatureRestore_[channel];
    if (!state)
        return;
    if (change == HotendTargetChange::Invalidated)
        state = restoreFailed;
    else if (state <= maxStandbyDropC)
        state = 0; // Deliberate external override before restoration.
    else
        state = change == HotendTargetChange::AcceptedActive ? verifyTarget : restoreFailed;
}

bool PrintPause::hasRestoreFailure() const {
    for (uint8_t state : temperatureRestore_)
        if (state == restoreFailed)
            return true;
    return false;
}

PrintPause::RestoreIntent PrintPause::prepareTemperatureRestore() {
    if (!isReheating() || Printer::printJob.machineFaulted() || Printer::printJob.externalChangesBlocked())
        return RestoreIntent::Cancelled;
    // Do not start another automatic restore while a known failed obligation
    // remains unresolved. A previously required active target must still exist.
    for (uint8_t i = 0; i < NUM_EXTRUDER; ++i)
        if (restoreCheckRequired(i) && !extruder[i].tempControl.heatingRequested())
            temperatureRestore_[i] = restoreFailed;
    if (hasRestoreFailure())
        return RestoreIntent::Failed;

    bool restored = false;
    bool verify = false;
    for (uint8_t i = 0; i < NUM_EXTRUDER; ++i) {
        auto& state = temperatureRestore_[i];
        if (!state)
            continue;
        if (state == verifyTarget) {
            verify = true;
            continue;
        }
        if (state > maxStandbyDropC)
            return RestoreIntent::Failed;
        auto& heater = extruder[i].tempControl;
        const float requested = heater.targetTemperatureC + state;
        const bool accepted = Extruder::setTemperatureForExtruder(requested, i,
            TemperatureController::TargetRequest::Pause);
        if (!isReheating() || Printer::printJob.machineFaulted() || Printer::printJob.externalChangesBlocked())
            return RestoreIntent::Cancelled;
        if (!accepted || state == restoreFailed) {
            state = restoreFailed;
            return RestoreIntent::Failed;
        }
        state = heater.heatingRequested() ? verifyTarget : 0;
        restored = true;
    }
    if (hasRestoreFailure())
        return RestoreIntent::Failed;
    if (!restored && !verify)
        return RestoreIntent::NotRequired;
    // Preserve the old all-active-hotends wait contract, also across the
    // second Play. Admission here is not a temperature-ready observation.
    for (uint8_t i = 0; i < NUM_EXTRUDER; ++i)
        if (extruder[i].tempControl.heatingRequested())
            temperatureRestore_[i] = verifyTarget;
    return restored ? RestoreIntent::NewTargets : RestoreIntent::VerifyTargets;
}

int32_t PrintPause::limitZJog(int32_t steps) const {
    if (steps >= 0 || allowsQueueAdvance())
        return steps;

    const int32_t remaining = stepsToReturn(Z_AXIS);
    if (remaining >= 0)
        return 0;
    return steps < remaining ? remaining : steps;
}

void PrintPause::extrudeManually(int32_t steps) {
    if (!steps || !Printer::canStartPanelJog())
        return;

    {
        InterruptProtectedBlock lock;
        returnBeforeJog_ = extruderReturnSteps_;
        // The last queued boundary has released its Advance lead; direct
        // profiles have no lead. A signed pending suffix may still remain
        // (including a lone reversal). Its actual output belongs to the
        // physical displacement observed during this panel gesture too.
        manualPendingBefore_ = Printer::extrusionOutput.pendingSteps();
        manualTravelActive_ = true;
    }
    if (!isSettled()) {
        // Keep the idle machine through Timer1 completion and the final COMPA pulse.
        servicingMotion_ = true;
        Printer::offsetRelativeStepsCoordinates(0, 0, 0, steps);
        const bool finished = finishExtrusion(Phase::Running);
        {
            InterruptProtectedBlock lock;
            // Cancel may already have invalidated this observation and its
            // return ledger. Never republish the old frame after that handoff.
            if (manualTravelActive_) {
                if (finished)
                    manualTravelSteps_ += uint32_t(returnBeforeJog_) - uint32_t(extruderReturnSteps_)
                                          + uint32_t(int32_t(manualPendingBefore_));
                extruderReturnSteps_ = returnBeforeJog_;
                manualTravelActive_ = false;
            }
        }
        servicingMotion_ = false;
        return;
    }

    // Both timer writers are drained in a settled pause. Publish ownership
    // before handing this single, finite move to the direct slot.
    phase_ = isWarmPause() ? Phase::ManualExtrusion : Phase::StandbyManualExtrusion;
    Printer::offsetRelativeStepsCoordinates(0, 0, 0, steps, DirectMoveMode::DeferredExtrusion);
}

void PrintPause::finishManualExtrusion() {
    // Both the direct slot and the E timer have settled. Honor the actual
    // filament position if a pulse was delivered; preserve a fully blocked retract.
    if (manualTravelActive_) {
        manualTravelSteps_ += uint32_t(returnBeforeJog_) - uint32_t(extruderReturnSteps_)
                              + uint32_t(int32_t(manualPendingBefore_));
        manualTravelActive_ = false;
    }
    if (extruderReturnSteps_ != returnBeforeJog_)
        extruderReturnSteps_ = 0;
}

int32_t PrintPause::manualTravelStepsLocked() const {
    uint32_t steps = manualTravelSteps_;
    if (manualTravelActive_) {
        steps += uint32_t(returnBeforeJog_) - uint32_t(extruderReturnSteps_);
        steps += uint32_t(int32_t(manualPendingBefore_));
        steps -= uint32_t(int32_t(Printer::extrusionOutput.pendingSteps()));
    }
    return int32_t(steps);
}

bool PrintPause::deriveParkingSteps(uint8_t axis, float mm, int32_t& steps) {
    const float scale = Printer::stepsPerMm(axis);
    if (!MotionNumericDomain::positive(scale) || !MotionNumericDomain::finite(mm))
        return false;
    const float requested = mm * scale;
    if (axis == E_AXIS)
        return MotionNumericDomain::timerTicks(requested, steps);
    const int32_t maximum = Printer::softwareEndstopSteps(axis);
    if (maximum < 0)
        return false;
    return MotionNumericDomain::clampTruncated(requested, axis == Z_AXIS ? 0 : -maximum,
                                               maximum, steps);
}

bool PrintPause::configureParking(float (&mm)[4], uint8_t mask) {
    for (uint8_t axis = 0; axis < 4; ++axis) {
        if (!(mask & (1U << axis))) continue;
        if (!MotionNumericDomain::finite(mm[axis])) return false;
        if (axis == E_AXIS)
            mm[axis] = RMath::clamp(mm[axis], 0.0f, 5.0f);
        // Keep the existing checked product and step-domain admission, but
        // never quantize the stored physical wish to the current step grid.
        int32_t checked;
        if (!deriveParkingSteps(axis, mm[axis], checked)) return false;
        if (axis != E_AXIS) {
            const float maximum = float(Printer::softwareEndstopSteps(axis)) / Printer::stepsPerMm(axis);
            if (!MotionNumericDomain::finite(maximum)) return false;
            mm[axis] = RMath::clamp(mm[axis], axis == Z_AXIS ? 0.0f : -maximum, maximum);
        }
    }
    for (uint8_t axis = 0; axis < 4; ++axis)
        if (mask & (1U << axis)) parkMm_[axis] = mm[axis];
    return true;
}

void PrintPause::restoreDefaultParking() {
    parkMm_[X_AXIS] = 0;
    parkMm_[Y_AXIS] = 200;
    parkMm_[Z_AXIS] = DEFAULT_PAUSE_MM_Z_PRINT;
    parkMm_[E_AXIS] = SCRIPT_RETRACT_MM;
}

void PrintPause::waitUntilSettled() {
    while (isPaused() && !isSettled() && !Printer::printJob.machineFaulted())
        Commands::checkForPeriodicalActions(Paused);
}

void PrintPause::retract(Destination destination) {
    // Publish the active phase before calling anything that can service the loop.
    phase_ = Phase::SettlingExtrusion;
    parked_ = false;
    for (uint8_t axis = X_AXIS; axis <= Z_AXIS; ++axis)
        returnPosition_[axis] = Printer::directPosition(axis).steps();
    extruderReturnSteps_ = 0;
    Printer::idleStatus.cancel();
    UI_STATUS_UPD(UI_TEXT_PAUSING);
    uid.exitmenu();
    Com::printFLN(PSTR("RequestPause:"));

    // The queued move can be frozen with E steps still due. Complete those
    // before the pause retract starts keeping its own return distance.
    if (!finishExtrusion(Phase::SettlingExtrusion))
        return;
    int32_t retractSteps;
    if (!deriveParkingSteps(E_AXIS, parkMm_[E_AXIS], retractSteps)) {
        Printer::latchMotionFault();
        return;
    }
    phase_ = Phase::Retracting;
    if (!moveWhile(Phase::Retracting, 0, 0, 0, -retractSteps))
        return;

    if (destination == Destination::Park) {
        park();
    } else {
        UI_STATUS_UPD(UI_TEXT_PAUSED);
        settle(HAL::timeInMilliseconds());
    }
}

void PrintPause::park() {
    const bool fromHold = phase_ == Phase::ParkRequested;
    phase_ = Phase::Parking;
    if (fromHold) {
        UI_STATUS_UPD(UI_TEXT_PAUSING);
        uid.exitmenu();
    }
    if (phase_ != Phase::Parking || Printer::printJob.machineFaulted())
        return;
    // Snapshot one park transaction before its first wait. The current
    // geometry bounds the effective steps without rewriting the mm wish.
    int32_t steps[3];
    for (uint8_t axis = X_AXIS; axis <= Z_AXIS; ++axis) {
        if (!deriveParkingSteps(axis, parkMm_[axis], steps[axis])) {
            Printer::latchMotionFault();
            return;
        }
    }
    if (!moveWhile(Phase::Parking, 0, 0, steps[Z_AXIS], 0))
        return;
    if (!moveWhile(Phase::Parking, steps[X_AXIS], steps[Y_AXIS], 0, 0))
        return;

    parked_ = true;
    UI_STATUS_UPD(UI_TEXT_PAUSED);
    settle(HAL::timeInMilliseconds());
}

void PrintPause::returnToPrint() {
    // A manual extrusion jog may have ended while its last E steps are due.
    phase_ = Phase::SettlingExtrusion;
    if (!finishExtrusion(Phase::SettlingExtrusion))
        return;
    phase_ = Phase::Returning;
    if (moveBackToPrintPosition()) {
        Com::printFLN(PSTR("RequestContinue:"));
        cancel();
        if (!PrintLine::hasLines())
            Printer::idleStatus.schedule(HAL::timeInMilliseconds());
        UI_STATUS_UPD(UI_TEXT_PRINT_POS);
        return;
    }

    if (phase_ != Phase::Returning || Printer::printJob.machineFaulted())
        return;

    Com::printFLN(PSTR("Pause return incomplete"));
    showWarning(ui_text_pause, ui_text_operation_denied);
    settle(HAL::timeInMilliseconds());
}

bool PrintPause::moveBackToPrintPosition() {
    // Check the displacement actually reached before returning the next axis.
    if (!moveWhile(Phase::Returning, stepsToReturn(X_AXIS), stepsToReturn(Y_AXIS), 0, 0)
        || stepsToReturn(X_AXIS) || stepsToReturn(Y_AXIS))
        return false;
    if (!moveWhile(Phase::Returning, 0, 0, stepsToReturn(Z_AXIS), 0) || stepsToReturn(Z_AXIS))
        return false;
    return moveWhile(Phase::Returning, 0, 0, 0, extruderReturnSteps_) && !extruderReturnSteps_;
}

PrintPause::RestoreResult PrintPause::restoreExtruderTemperatures(RestoreIntent intent) {
    if (intent == RestoreIntent::Cancelled)
        return RestoreResult::Cancelled;
    if (intent == RestoreIntent::Failed)
        return RestoreResult::Failed;

    const float tolerance = TEMP_TOLERANCE + ADD_CONTINUE_AFTER_PAUSE_TEMP_TOLERANCE;
    // The first Play retains the old service-first wait for each active
    // participant. Subsequent checks need service only if not all are ready.
    bool firstPass = intent == RestoreIntent::NewTargets;
    if (firstPass) UI_STATUS_UPD(UI_TEXT_HEATING_UP);
    for (;;) {
        if (!isReheating() || Printer::printJob.machineFaulted() || Printer::heatingInhibited()
            || Printer::printJob.externalChangesBlocked())
            return RestoreResult::Cancelled;
        if (hasRestoreFailure())
            return RestoreResult::Failed;
        if (intent == RestoreIntent::NotRequired)
            return RestoreResult::NotRequired;

        const millis_t now = HAL::timeInMilliseconds();
        bool serviced = false;
        for (uint8_t i = 0; i < NUM_EXTRUDER; ++i) {
            if (!restoreCheckRequired(i))
                continue;
            auto& heater = extruder[i].tempControl;
            if (!heater.heatingRequested() || !heater.pidCalibrationValid() || !heater.sensorType)
                return RestoreResult::Failed;
            if (!firstPass && heater.readingFresh(now) && heater.withinTargetTolerance(tolerance))
                continue;
            const auto outcome = heater.waitForTargetTemperature(TemperatureController::WaitMode::PauseResume);
            if (outcome != TemperatureController::WaitResult::Reached)
                return outcome == TemperatureController::WaitResult::Cancelled
                    ? RestoreResult::Cancelled : RestoreResult::Failed;
            serviced = true;
            if (!firstPass)
                break; // After any service, all participants need a fresh common check.
        }
        if (!serviced)
            return RestoreResult::Satisfied; // One service-free pass, all current participants.
        firstPass = false;
    }
}

void PrintPause::settle(uint32_t now, uint32_t extraWarmTime) {
    standbyAt_ = now + standbyDelayMs + extraWarmTime;
    phase_ = Phase::Paused;
}

bool PrintPause::finishExtrusion(Phase phase) {
    auto& output = Printer::extrusionOutput;
    while (phase_ == phase && !Printer::printJob.machineFaulted()) {
        {
            InterruptProtectedBlock lock;
            if (!PrintLine::directMoveActive() && !Printer::panelJogActive() && output.drain())
                return true;
        }
        Commands::checkForPeriodicalActions(Paused);
    }
    // A reentrant PrintStop owns the same physical balance now.
    if (!Printer::printJob.stopBraking())
        output.cancelDrain();
    return false;
}

bool PrintPause::moveWhile(Phase phase, int32_t x, int32_t y, int32_t z, int32_t e) {
    Printer::offsetRelativeStepsCoordinates(x, y, z, e);
    return phase_ == phase && !Printer::printJob.machineFaulted() && (!e || finishExtrusion(phase));
}

int32_t PrintPause::stepsToReturn(uint8_t axis) const {
    InterruptProtectedBlock noInts;
    return returnPosition_[axis] - Printer::directPosition(axis).steps();
}
