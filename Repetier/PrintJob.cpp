#include "Repetier.h"
#include "GCodeInput.h"

PrintJob Printer::printJob;

void PrintJob::service(uint32_t now) {
    if(emergencyLocked())return;
    switch (phase_) {
    case Phase::Braking:
    case Phase::BrakingOutput:
        GCodeInput::readFromSerial();
        Printer::finishPrintStop();
        return;

    case Phase::Draining:
    case Phase::DrainingOutput:
        // Drain incoming bytes while the command parser rejects new work.
        GCodeInput::readFromSerial();
        if (static_cast<int32_t>(now - phaseSince_) <= drainDelayMs)
            return;
        if (PrintLine::hasLines() || PrintLine::directMoveActive()) {
            phaseSince_ = now;
            return;
        }

        // Targets and heater grants were cleared at Stop admission.
        // Settings already disposed the slots and scans at its foreground cut.
        if (!settingsFault()) discardScans();
        Com::printFLN(PSTR("Stop complete"));
        phaseSince_ = now;
        phase_ = phase_ == Phase::Draining ? Phase::WaitingToOutput : Phase::WaitingToIdle;
        return;

    case Phase::WaitingToOutput:
    case Phase::WaitingToIdle:
        // Only the outer command loop may release the stop inhibit.
        // Old wait/plan frames and queued commands must first retire.
        return;

    case Phase::Idle:
    case Phase::Printing:
    case Phase::FinishingPrint:
    case Phase::FinishingIdle:
    case Phase::OutputRequested:
    case Phase::Presenting:
    case Phase::PresentingStopped:
    case Phase::CancellingStoppedOutput:
        return;
    }
}

void PrintJob::servicePendingOutput(uint32_t now) {
    bool requested;
    {
        InterruptProtectedBlock lock;
        if (machineFaulted()) return;
        requested = phase_ == Phase::OutputRequested;
        if (requested) {
            phase_ = Phase::FinishingIdle;
        } else {
            if ((phase_ != Phase::WaitingToOutput && phase_ != Phase::WaitingToIdle) ||
                static_cast<int32_t>(now - phaseSince_) <= outputDelayMs)
                return;
            Printer::extrusionOutput.allow(ExtrusionOutput::Inhibit::PrintStop);
            if (phase_ == Phase::WaitingToIdle) {
                ThermalEmergency::releaseStopReport();
                phase_ = Phase::Idle;
                return;
            }
            phase_ = Phase::PresentingStopped;
        }
    }
    if (requested) runCompletion(false);
    else {
        presentObject(false);
        // Only a completed healthy Stop ends this cancellation episode.
        // A superseding terminal or mechanical owner retains the cursor.
        InterruptProtectedBlock lock;
        if (!machineFaulted() && phase_ == Phase::Idle)
            ThermalEmergency::releaseStopReport();
    }
}

// Shared foreground admission: no scan, calibration, autotune or other
// mechanical owner may be acquired by this completion frame.
static bool completionAdmitted() {
    return !Printer::printJob.machineFaulted() && !Printer::heatingInhibited() &&
           !isAnyScanRunning() && !Printer::startLine.active() &&
           !TemperatureController::autotuneActive() && !Printer::panelJogActive();
}

bool PrintJob::requestPresentation() {
    // A panel key may be handled by another command's nested service frame.
    // Claim only a genuinely idle machine; never insert output ahead of an
    // already admitted host command or interrupt a local motion owner.
    if (!isIdle() || !completionAdmitted() || Printer::pause.blocksCalibration() ||
        PrintLine::hasLines() || PrintLine::directMoveActive() ||
        GCodeInput::peekCurrentCommand() || GCodeInput::dispatchDeferred())
        return false;
    phase_ = Phase::OutputRequested;
    return true;
}

void PrintJob::finishAndPresent() {
    if (!completionAdmitted() || Printer::pause.blocksCalibration() || !beginCompletion()) {
        showError(ui_text_output_object, ui_text_operation_denied);
        return;
    }
    runCompletion(true);
}

// Physical presentation: the same body is reached from host, panel and
// the post-Stop outer loop. Do not construct G-code or change feed/work modes.
namespace {
// The optional firmware retract is not a request to heat. The factory PLA
// preheat value is a conservative floor, not a material melt guarantee.
// For a hotter selected target also require its lower tolerance boundary.
bool retractAdmitted(uint32_t now) {
    auto& heater = Extruder::current->tempControl;
    int16_t digits;
    return Printer::printJob.presenting() && completionAdmitted() &&
           !Printer::pause.blocksCalibration() && Printer::areAxisHomed() &&
           Printer::movementUnlocked() && !Printer::areAllSteppersDisabled() &&
           !Printer::extrusionOutput.blocked() && !HAL::heaterLeaseFault() &&
           heater.sensorType && !heater.isSensorDefect() && !heater.isSensorDecoupled() &&
           heater.readingFresh(now) && heater.pidCalibrationValid() &&
           heater.targetTemperatureC >= 0 && heater.targetTemperatureC <= heater.maximumTargetC() &&
           heater.currentTemperatureC >= PREHEAT_A_HOTEND_C &&
           heater.currentTemperatureC >= heater.targetTemperatureC - TEMP_TOLERANCE &&
           heater.currentTemperatureC < heater.effectiveCutoffC() &&
           Printer::strainGauge.readDigits(now, digits) &&
           !Printer::pressureProtection.stopLimits().exceededBy(digits);
}

void retractForPresentation() {
    const uint32_t started = HAL::timeInMilliseconds();
    const float steps = Printer::stepsPerMm(E_AXIS) * float(SCRIPT_RETRACT_MM);
    if (!(steps >= 0.5f && steps < 65535.5f) ||
        PrintLine::hasLines() || PrintLine::directMoveActive() ||
        !retractAdmitted(started) || !Extruder::allHeatersCalibrated())
        return;
    // Use the existing direct owner without changing modal E or flow.
    // The deferred mode also lets a normal Stop supersede the retract.
    Printer::offsetRelativeStepsCoordinates(0, 0, 0, -lroundf(steps),
                                            DirectMoveMode::DeferredExtrusion);
    // Bound the optional heated wait at cooperative service boundaries.
    // On loss of admission or time budget, request the ordinary brake;
    // the common presenter cuts heat before settling the remaining tail.
    constexpr uint32_t retractBudgetMs = 250;
    while (true) {
        const uint32_t now = HAL::timeInMilliseconds();
        if (now - started >= retractBudgetMs || !retractAdmitted(now))
            break;
        {
            InterruptProtectedBlock lock;
            if (!PrintLine::directMoveActive() && Printer::extrusionOutput.drain())
                return;
        }
        Commands::checkForPeriodicalActions(Processing);
    }
    InterruptProtectedBlock lock;
    if (Printer::printJob.presenting() && PrintLine::directMoveActive())
        PrintLine::stopDirectMove();
}
}

void PrintJob::runCompletion(bool selectionBoundary) {
    if (!finishing() || !completionAdmitted()) {
        leaveCompletion();
        if (!machineFaulted())
            showError(ui_text_output_object, ui_text_operation_denied);
        return;
    }
    Printer::idleStatus.cancel();
    // An already admitted print tail retains its normal pressure-pause
    // and E/Advance ownership. Only Stop or terminal admission cancels it.
    if (!Commands::waitForMotion(Commands::MotionWait::AllOutputs, Commands::PauseWait::Resume) ||
        !finishing() || !completionAdmitted() || Printer::pause.blocksCalibration()) {
        leaveCompletion();
        return;
    }
    if (beginPresentation()) {
        if (selectionBoundary) Printer::beginSenseOffsetSelection();
        retractForPresentation(); // no retract in already-notified Stop output
        presentObject(true);
    }
}

namespace {
// Exact ceil(20*binary32 steps/mm). Splitting the integer and fractional
// parts avoids under-reserving at rounded float multiplication boundaries.
bool outputYTarget(int32_t& result) {
    const float steps = Printer::stepsPerMm(Y_AXIS);
    if (!(steps >= 4.0f && steps < 655360.0f)) return false;
    const uint32_t whole = static_cast<uint32_t>(steps);
    const float fraction = (steps - static_cast<float>(whole)) * 20.0f;
    const uint32_t lower = static_cast<uint32_t>(fraction);
    const uint32_t reserve = 20UL*whole + lower + (fraction > static_cast<float>(lower));
    const int32_t maximum = Printer::softwareEndstopSteps(Y_AXIS);
    if (maximum < 0 || static_cast<uint32_t>(maximum) < reserve) return false;
    result = maximum - static_cast<int32_t>(reserve);
    return true;
}

uint16_t outputRate(uint8_t axis, float mmPerSecond) {
    const float scale = Printer::stepsPerMm(axis);
    const float limit = Printer::axisMaxFeedrate(axis);
    if (!(scale > 0) || !isfinite(scale) || !(limit > 0) || !isfinite(limit))
        return 0;
    const float rate = scale * (limit < mmPerSecond ? limit : mmPerSecond);
    if (!(rate >= 1.0f) || !isfinite(rate)) return 0;
    return rate >= 65535.0f ? 65535 : static_cast<uint16_t>(rate);
}
}

void PrintJob::presentObject(bool showerrors) {
    // All callers already own the presentation phase. Stop or terminal
    // admission can supersede it at any reentrant boundary.
    const auto ready = [this] {
        return presenting() && completionAdmitted() && !Printer::pause.blocksCalibration();
    };
    const auto reject = [this, showerrors] {
        if (presenting() && !Printer::printJob.machineFaulted()) {
            Com::printErrorFLN(PSTR("Object output incomplete"));
            if (showerrors) showError(ui_text_output_object, ui_text_operation_denied);
        }
        leaveCompletion();
    };
    if (!ready()) { reject(); return; }
    // Normal completion after tail settlement, or an already cold Stop.
    // Revoke every fitted grant before any serial target report can wait.
    HAL::revokeAllHeaters();
    Extruder::setHeatedBedTemperature(0);
    Extruder::setTemperatureForAllExtruders(0);
    Commands::setFanSpeed(uint8_t(0));

    // Repeated end/Kill scripts on an already disabled machine are off-only.
    if (Printer::areAllSteppersDisabled() && !Printer::areAxisHomed()) {
        leaveCompletion();
        return;
    }
    if (!ready() || !Printer::areAxisHomed() || !Printer::movementUnlocked()) {
        reject();
        return;
    }
    Printer::idleStatus.cancel();
    UI_STATUS_UPD(UI_TEXT_OUTPUTTING_OBJECT);
    Printer::disableCMPnow();
    if (!Commands::waitForMotion(Commands::MotionWait::AllOutputs, Commands::PauseWait::Cancel) ||
        !ready() || !Printer::areAxisHomed() || !Printer::zMotion.correctionCleared()) {
        reject();
        return;
    }
    // Validate BOTH physical targets and rates before starting either axis.
    const int32_t z = Printer::softwareEndstopSteps(Z_AXIS);
    int32_t y;
    const uint16_t zRate = outputRate(Z_AXIS,9.0f);
    const uint16_t yRate = outputRate(Y_AXIS,80.0f);
    if (z <= 0 || !outputYTarget(y) || !zRate || !yRate) { reject(); return; }
    const auto reached = [&ready](uint8_t axis, int32_t target, uint16_t rate) {
        const auto move = PrintLine::runGuardedMoveTo(axis,target,rate,GuardedStop::Distance,
                                                     GuardedMoveOwner::Presentation);
        return move.status == GuardedMoveStatus::PositionReached && move.positionSteps == target &&
               ready() && Printer::areAxisHomed() && Printer::movementUnlocked() &&
               !Printer::zMotion.compensationEnabled() && Printer::zMotion.correctionCleared();
    };
    // Never move Y until the actual Z motor has reached the clearance.
    if (!reached(Z_AXIS,z,zRate) || Printer::zMotion.motorSteps()!=z ||
        !reached(Y_AXIS,y,yRate) || Printer::zMotion.motorSteps()!=z ||
        Printer::xyMotion.motorSteps(Y_AXIS)!=y) {
        reject();
        return;
    }
    Printer::disableAllSteppersNow();
    Printer::idleStatus.schedule(HAL::timeInMilliseconds());
    leaveCompletion();
}
