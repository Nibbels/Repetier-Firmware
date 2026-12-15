/*
    This file is part of the Repetier-Firmware for RF devices from Conrad Electronic SE.

    Repetier-Firmware is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    Repetier-Firmware is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with Repetier-Firmware.  If not, see <http://www.gnu.org/licenses/>.
*/

#include "Repetier.h"
#include "StepExecutor.h"

void updateDigitCompensation(int16_t digits) {
    Printer::digitCompensation.observe(digits, Printer::zMotion.compensationEnabled(), [] {
        // The force brake also runs during M3912, regardless of the learned first-layer boundary.
        return Printer::zMotion.nominalSteps() > Printer::layers.fadeStartSteps() || Printer::startLine.active();
    });
}

namespace {
// Foreground timestamps and one outer demand interval. Only the controller's
// observation byte authorizes a decision; these values cannot restore it.
int32_t demandStartBalance;
uint32_t submittedAt;
uint16_t lastSequence;
bool sequenceKnown;
uint32_t lastDigitSampleAt;

// Ordinary job phase, heater settings/inhibits, references, CMP enable and
// priming change in foreground. Neither service half calls out after this
// check. An IRQ can still latch a terminal or lease fault, so always test
// those under the same lock as the motion evidence and its admission.
bool senseForegroundReady() {
    return Printer::printJob.isPrinting() && !Printer::printJob.commandsBlocked()
        && !Printer::heatingInhibited() && Printer::areAxisHomed() && !Printer::toolHomingRequired()
        && Printer::zMotion.compensationEnabled() && !Printer::startLine.active();
}

bool senseContextLocked(bool requireExecuted = false, uint8_t executedBase = 0) {
    return !Printer::printJob.machineFaulted() && !HAL::heaterLeaseFault()
        && Printer::pause.allowsQueueAdvance() && !PrintLine::directMoveActive()
        && !Printer::extrusionOutput.blocked()
        && !Printer::xyMotion.hasQueuedOvertravel() && !Printer::zMotion.hasQueuedOvertravel()
        && StepExecutor::queuedMotionMoving()
        // A chain of one-step seamless slots can always be observed at the
        // next slot's unstarted boundary. The current unrevoked observation's
        // real base steps prove its executed prefix without another epoch.
        && Printer::senseOffsetMinimum.activeAtMinimum(Printer::zMotion.nominalStepsLocked(),
                requireExecuted && !executedBase);
}

bool senseThermalReady(uint32_t now) {
    auto& hotend = Extruder::current->tempControl;
    return hotend.sensorType && hotend.pidCalibrationValid() && hotend.heatingRequested()
        && !hotend.isSensorDefect() && !hotend.isSensorDecoupled()
        && hotend.targetTemperatureC <= hotend.maximumTargetC() && hotend.currentTemperatureC < hotend.effectiveCutoffC()
        && hotend.displayReadingFresh(now) && hotend.withinTargetTolerance(TEMP_TOLERANCE);
}
}

bool FirstModelLayer::activeAtMinimum(int32_t z,bool requireExecuted)const {
    PrintLine* const move = PrintLine::queue.active();
    return requireExecuted ? eligible(move,z,true,true) : continuesAtMinimum(move,z);
}

SenseOffsetService beginSenseOffsetService(uint32_t now) {
    auto& controller = Printer::senseOffsetControl;
    bool clearSense, reset;
    bool betweenApertures;
    {
        InterruptProtectedBlock lock;
        controller.beginServiceLocked();
        betweenApertures = controller.hasNumericHistory() && !controller.confirmedLocked();
    }
    StrainGauge::Sample previous;
    const bool conversionGap = betweenApertures
        && Printer::strainGauge.latest(now, previous) == StrainGauge::Availability::Fault;
    {
        InterruptProtectedBlock lock;
        if (conversionGap) controller.revokeObservationLocked();
        // Take at the start. A later Lower is a separate pending obligation,
        // even if it arrives during the unmasked reset/conversion below.
        const bool lower = !controller.offsetEditingLocked() && Printer::senseOffsetMinimum.takeResetLocked();
        if (lower) controller.revokeObservationLocked();
        reset = controller.takeNumericResetLocked();
        if (reset) {
            controller.discardObservationLocked();
            controller.closeApertureLocked();
        }
        clearSense = !controller.offsetEditingLocked() && (lower
            || (!Printer::zMotion.compensationEnabled() && Printer::zOffset.senseMicrometers()));
        if (clearSense) controller.suspendOffsetEditLocked();
    }
    if (reset) controller.resetWindow();
    if (clearSense) {
        Printer::zOffset.clearSenseOffset(Printer::stepsPerMm(Z_AXIS));
        InterruptProtectedBlock lock;
        controller.expectOffsetLocked(Printer::zOffset.effectiveSteps());
    }
    const bool thermal = senseThermalReady(HAL::timeInMilliseconds());
    const bool ready = thermal && senseForegroundReady();
    InterruptProtectedBlock lock;
    const bool eligible = ready && senseContextLocked();
    if (eligible)
        controller.observeSettlementLocked(now, Printer::zMotion.correctionSettledLocked());
    else
        controller.revokeObservationLocked();
    return {controller.positiveStepsLocked(), eligible};
}

void finishSenseOffsetService(const SenseOffsetService& before, uint32_t now, uint8_t events) {
    auto& controller = Printer::senseOffsetControl;
    auto& offset = Printer::zOffset;
    // An ineligible start already revokes this observation. Only a
    // previously eligible conversion needs another readiness check here.
    bool ready = before.eligible && senseThermalReady(HAL::timeInMilliseconds()) && senseForegroundReady();
    // A service may publish the old conversion and submit the next trigger.
    // Retire the old decision before processing that new submission.
    if (events & StrainGauge::Published) {
        int32_t endBalance;
        {
            InterruptProtectedBlock lock;
            endBalance = Printer::extrusionOutput.nominalBalanceLocked();
            if (!ready || !senseContextLocked() || (events & StrainGauge::Failed))
                controller.revokeObservationLocked();
        }
        StrainGauge::Sample sample;
        bool valid = Printer::strainGauge.latest(HAL::timeInMilliseconds(), sample) == StrainGauge::Availability::Ready;
        if (valid) {
            valid = sample.startedAtMs == submittedAt
                && (!sequenceKnown || sample.sequence == uint16_t(lastSequence + 1));
            lastSequence = sample.sequence;
            sequenceKnown = true;
        }
        {
            InterruptProtectedBlock lock;
            valid = valid && controller.serviceCleanLocked() && controller.confirmedLocked()
                && controller.collectingLocked() && controller.offsetReadyLocked() && senseContextLocked(true, before.positiveSteps);
            controller.closeApertureLocked();
            // Retiring an old rejected aperture is not an interruption of
            // this driver call. A clean Published|Started call must be able
            // to submit its fresh successor after the old owner is retired.
            // Real context/fault revocations keep their dirty/interrupted bits.
            if (!valid) controller.discardObservationLocked();
        }
        if (!valid) controller.resetWindow();
        if (valid) {
            const auto limits = controller.limits();
            const auto decision = controller.observe(Printer::strainGauge.correctedDigits(sample), offset.senseMicrometers(), limits);
            if (decision.completed) {
                const bool demand = before.positiveSteps && int32_t(before.positiveSteps) > endBalance - demandStartBalance;
                {
                    InterruptProtectedBlock lock;
                    controller.prepareObservationLocked();
                }
                const auto increment = offset.prepareSenseIncrement(decision.increment, limits.maxMicrometers, Printer::stepsPerMm(Z_AXIS));
                // Numeric gain and step conversion remain unmasked. A context
                // notification during either leaves this transaction revoked.
                asm volatile("" : : "m"(increment));
                const uint32_t checkedAt = HAL::timeInMilliseconds();
                ready = senseThermalReady(checkedAt) && senseForegroundReady();
                const uint16_t adcFreshFor = Printer::strainGauge.currentFreshFor(checkedAt, sample);
                const uint16_t thermalFreshFor = Extruder::current->tempControl.displayReadingValidFor(checkedAt);
                const uint16_t freshFor = adcFreshFor < thermalFreshFor ? adcFreshFor : thermalFreshFor;
                // Cache identities and converted temperature are foreground
                // owned. With no callout, only their remaining age can change.
                // Force the complete age-budget calculation before masking.
                asm volatile("" : : "m"(freshFor));
                InterruptProtectedBlock lock;
                // Elapsed age, authorization and S publication share this lock.
                // A zero budget is invalid; the last valid tick has budget one.
                const uint32_t commitAt = HAL::timeInMilliseconds();
                const bool fresh = uint32_t(commitAt - checkedAt) < freshFor;
                const bool authorized = controller.takeObservationLocked();
                // The full context was checked before the unmasked numeric
                // work, which has no foreground callout. Motion/context owners
                // revoke Prepared on interruption. Recheck the terminal and
                // lease latches plus queued rate: rate may reach zero while an
                // E suffix is still pending, without retiring the observation.
                // Here Prepared binds clean evidence, the open offset gate and
                // selected limits: every invalidating writer revokes it first.
                if (authorized && demand && decision.increment && fresh && ready
                    && !Printer::printJob.commandsBlocked()
                    && !Printer::printJob.machineFaulted() && !Printer::heatingInhibited() && !HAL::heaterLeaseFault()
                    && StepExecutor::queuedMotionMoving()) {
                    const int16_t previous = offset.senseMicrometers();
                    offset.applySenseIncrement(increment);
                    if (offset.senseMicrometers() != previous)
                        controller.expectOffsetLocked(offset.effectiveSteps());
                }
            }
        }
    }

    InterruptProtectedBlock lock;
    // A revoked call, including an actual S change, cannot admit the driver
    // call's successor. Retire its dirty history at the next begin; only a
    // new clean Started/Confirmed pair may open another observation.
    // Without a publication there was no numeric work or debt endpoint.
    // Check context once here, under the same lock as submission/confirmation.
    if (!controller.serviceCleanLocked() || !ready
        || (events & StrainGauge::Failed) || !senseContextLocked()) {
        // begin may have observed settlement after taking NumericDirty while
        // the interrupt's CallInterrupted bit remained. Close that Fresh gate.
        controller.revokeObservationLocked();
        return;
    }
    if (events & StrainGauge::Started) {
        submittedAt = now;
        controller.submittedLocked();
    }
    if (events & StrainGauge::Confirmed) {
        if (controller.confirmLocked() && controller.admitConversionLocked(submittedAt)) {
            if (!controller.collectingLocked() && controller.beginObservationLocked())
                demandStartBalance = Printer::extrusionOutput.nominalBalanceLocked();
        } else {
            controller.revokeObservationLocked();
        }
    }
    controller.resumeCountingLocked();
}

void handleStrainGaugeFeatures(millis_t uTime) {
    auto& protection = Printer::pressureProtection;

    // Share one cached DMS value among the checks due on this tick.
    const bool digitDue = uTime - lastDigitSampleAt > 50;
    if (digitDue) lastDigitSampleAt = uTime;
    const bool pauseDue = protection.pauseSampleDue(uTime);
    const bool stopDue = protection.stopSampleDue(uTime);
    int16_t pressure = 0;
    if (digitDue || pauseDue || stopDue) {
        if (!Printer::strainGauge.readDigits(HAL::timeInMilliseconds(), pressure)) {
            protection.readFailed(uTime, pauseDue, stopDue);
            return;
        }
        updateDigitCompensation(pressure);
    }

    if (pauseDue && protection.pauseEnabled()) {
        const bool printingHomed = !Printer::pause.isPaused() && Printer::printJob.isPrinting() && Printer::areAxisHomed();
        int16_t average;
        if (protection.checkPause(uTime, pressure, printingHomed, average)) {
            Com::printFLN(PSTR("Warning: pressure pause [digits]: "), average);
            showWarning(ui_text_emergency_pause);
            Printer::pause.request(PrintPause::Destination::Park);
        }
    }

    if (!stopDue)
        return;
    const auto decision = protection.sampleStop(uTime, pressure);
    if (decision == PressureProtection::StopDecision::Sampling)
        return;

    const bool blocked = decision == PressureProtection::StopDecision::LimitExceeded;
    bool stopZ = false;
    {
        InterruptProtectedBlock lock;
        auto& output = Printer::extrusionOutput;
        if (blocked) {
            Printer::senseOffsetControl.revokeObservationLocked();
            const int16_t discarded = output.inhibit(ExtrusionOutput::Inhibit::Pressure);
            Printer::pause.discardPendingExtrusion(discarded);
            const auto move = PrintLine::activeMove();
            stopZ = move.usesAxis(Z_AXIS) && !move.usesAxis(E_AXIS);
        } else {
            output.allow(ExtrusionOutput::Inhibit::Pressure);
        }
    }
    if (stopZ)
        doEmergencyStop();
}
