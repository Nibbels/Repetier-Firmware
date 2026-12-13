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
#include "ScanProbe.h"

int8_t Printer::anyHomeDir(uint8_t axis) {
    return axis <= Z_AXIS ? -1 : 0;
}

bool Printer::anyEndstop(uint8_t axis) {
    int endstop = 0;
    for (uint8_t i = 1; i <= 3; i++) {
        switch (axis) {
        case X_AXIS: {
            endstop += (Printer::isXMinEndstopHit() || Printer::isXMaxEndstopHit());
            break;
        }
        case Y_AXIS: {
            endstop += (Printer::isYMinEndstopHit() || Printer::isYMaxEndstopHit());
            break;
        }
        case Z_AXIS: {
            endstop += (Printer::isZMinEndstopHit() || Printer::isZMaxEndstopHit());
            break;
        }
        }
    }
    return (bool)(endstop > 1); // endstop muss sauber gedrückt sein.
}

__attribute__((noinline)) int8_t Printer::checkHome(int8_t axis) {
    UIDisplay::ScopedActionExclusion panelExclusion(uid);
    panelExclusion.markHoming();
    if (axis < X_AXIS || axis > Z_AXIS || Printer::printJob.machineFaulted() ||
        Printer::printJob.commandsBlocked() || !Printer::isAxisHomed(axis) ||
        Printer::anyEndstop(axis))
        return -1;

    // Preserve the historical nominal 5 kstep/s and 250 step/s requests,
    // but let the common planner enforce the configured speed and ramp.
    constexpr uint16_t fastRate = guardedCalibrationNominalRate;
    constexpr uint16_t slowRate = fastRate / 20;
    static_assert(slowRate > 0, "Invalid homing test speed");
    const int32_t origin = PrintLine::guardedAxisPosition(axis);
    const int32_t travel = Printer::softwareEndstopSteps(axis);
    const float stepsPerMillimeter = Printer::stepsPerMm(axis);
    // Keep every absolute target representable, including on legacy
    // configurations, before converting the one-millimetre search cap.
    if (travel <= 0 || travel > INT32_MAX/4 || origin < -travel || origin > travel ||
        !(stepsPerMillimeter >= 1 && stepsPerMillimeter <= travel))
        return -1;
    const int32_t oneMM = static_cast<int32_t>(stepsPerMillimeter);

    Com::printFLN(PSTR("Homing test axis: "), axis);
    Com::printFLN(PSTR("Start position [steps]: "), origin);
    const auto first = PrintLine::runGuardedMoveTo(axis, origin - travel - travel/10,
                                                    fastRate, GuardedStop::Closed);
    if (first.status != GuardedMoveStatus::SwitchReached)
        return -1;
    Com::printFLN(PSTR("First contact travel [steps]: "), first.positionSteps - origin);

    const auto release = PrintLine::runGuardedMoveTo(axis, first.positionSteps + oneMM,
                                                      slowRate, GuardedStop::Open);
    if (release.status != GuardedMoveStatus::SwitchReached)
        return -1;

    const auto retest = PrintLine::runGuardedMoveTo(axis, release.positionSteps - oneMM,
                                                     slowRate, GuardedStop::Closed);
    if (retest.status != GuardedMoveStatus::SwitchReached)
        return -1;

    // Measurements from the actual executor's motor ledger, not inferred
    // from requested distances. The return move uses the captured origin.
    Com::printFLN(PSTR("Switch hysteresis [steps]: "), release.positionSteps - retest.positionSteps);
    Com::printFLN(PSTR("Repeatability [steps]: "), retest.positionSteps - first.positionSteps);
    const auto returned = PrintLine::runGuardedMoveTo(axis, origin, fastRate, GuardedStop::Distance);
    return returned.status == GuardedMoveStatus::PositionReached ? 1 : -1;
} // checkHome

static __attribute__((noinline,noclone)) bool moveHomeAxis(uint8_t axis, float distance, float speed, QueueMoveMode mode) {
    float delta[3] = {};
    delta[axis] = distance;
    return Printer::queueRelativeMMCoordinates(delta[X_AXIS], delta[Y_AXIS], delta[Z_AXIS], 0, speed, true, mode);
}

static bool moveHomeXY(uint8_t axis, float distance, float speed, bool contact) {
    return moveHomeAxis(axis, distance, speed, QueueMoveMode::HomingToEndstop) &&
           Printer::isMinEndstopHit(axis) == contact;
}

// Both fitted XY axes home towards the minimum switch. Z has a separate
// release sequence and compensation transaction.
__attribute__((noinline)) void Printer::homeXYAxis(uint8_t axis) {
    const bool x = axis == X_AXIS;
    const uint8_t channel = x ? 1 : 2;
    uid.setStatusP(x ? PSTR("Home X") : PSTR("Home Y"));
    uid.refreshPage();
    setHomed(x ? 0 : -1, x ? -1 : 0, -1);
    resetDirectAxis(axis);

    int32_t toolClearance = 0;
#if NUM_EXTRUDER > 1
    for (uint8_t tool = 0; tool < NUM_EXTRUDER; ++tool)
        toolClearance = RMath::max(toolClearance,
            extruder[tool].offsetMM.steps(axis));
#endif
    const int32_t seek = -2 * RMath::absolute(maxSoftEndstopSteps_[axis] + 2 * toolClearance);
    const float speed = homingFeedrate_[axis];
    const float backoff = x ? ENDSTOP_X_BACK_MOVE : ENDSTOP_Y_BACK_MOVE;
    const float retestSpeed = speed / (x ? ENDSTOP_X_RETEST_REDUCTION_FACTOR : ENDSTOP_Y_RETEST_REDUCTION_FACTOR);
    if (!moveHomeXY(axis, seek * mmPerStep(axis), speed, true) ||
        !moveHomeXY(axis, backoff, retestSpeed, false) ||
        !moveHomeXY(axis, -2 * backoff, retestSpeed, true))
        return;

    {
        InterruptProtectedBlock lock;
        if (printJob.machineFaulted() || printJob.commandsBlocked() || !motorWake.readyFor(channel) || !isMinEndstopHit(axis))
            return;
        // Fixed axis indices keep the reference writes short under the mask.
        if (x) {
            xyMotion.setMotorSteps(X_AXIS, 0);
            setXAxisSteps(0, 0.0f);
        } else {
            xyMotion.setMotorSteps(Y_AXIS, 0);
            setYAxisSteps(0, 0.0f);
        }
    }

#if NUM_EXTRUDER > 1
    const int32_t offset = toolClearance - Extruder::current->offsetMM.steps(axis);
    if (offset) {
        offsetRelativeStepsCoordinates(x ? offset : 0, x ? 0 : offset, 0, 0, DirectMoveMode::Homing);
        if (PrintLine::guardedAxisPosition(axis) != offset)
            return;
    }
#endif
    if (printJob.machineFaulted() || printJob.commandsBlocked() || !motorWake.readyFor(channel))
        return;
    inactivity.recordActivity(HAL::timeInMilliseconds());
    setHomed(x ? 1 : -1, x ? -1 : 1, -1);
    UI_STATUS_UPD("");
}

void Printer::homeZAxis() {
    char nHomeDir = Printer::anyHomeDir(Z_AXIS);

    if (nHomeDir) {
        UI_STATUS_UPD("Home Z");

        // Homing ausschalten und zCMP (...) auch.
        setHomed(-1, -1, false);

        // Establish the unlearned first-layer state for the next print.
        layers.resetTracking(int32_t(axisStepsPerMM_[Z_AXIS]));
        zOffset.clearSenseOffset(axisStepsPerMM_[Z_AXIS]);
        {
            InterruptProtectedBlock lock;
            senseOffsetControl.revokeObservationLocked();
            senseOffsetControl.expectOffsetLocked(zOffset.effectiveSteps());
        }
        senseOffsetControl.resetWindow();

        InterruptProtectedBlock noInts;
        extrusionCompensation.reset();
        zMotion.resetDirectPosition();

        // Homing replaces the reference, including any correction that could not unwind at a limit.
        zMotion.clearScanAndCorrection();
        noInts.unprotect();

        //1. Schnelles Fahren bis zum Schalterkontakt:
        // Ist der Schalter gedrückt, wird sofort geskipped.
        if (!moveHomeAxis(Z_AXIS, ((zMotion.maxSteps() + 2 * int32_t(zMotion.minOvertravel())) * nHomeDir) * mmPerStep(Z_AXIS), homingFeedrate_[Z_AXIS], QueueMoveMode::HomingToEndstop) || !Printer::isZMinEndstopHit())
            return;

        // Count bounded release attempts in millimetres, not a truncated
        // uint16_t step increment (which could become zero or wrap).
        const uint16_t releaseAttempts = static_cast<uint16_t>(ceilf(ENDSTOP_Z_BACK_MOVE / 0.1f));
        for (uint16_t attempt = 0; attempt < releaseAttempts; ++attempt) {
            // Faktor *2 und *5 : doppelt/5x so schnell beim Zurücksetzen als nachher beim langsamst hinfahren. Sonst dauert das ewig.
            if (Printer::isZMinEndstopHit()) {
                // Schalter noch gedrückt, wir müssen weiter aus dem schalter rausfahren, aber keinesfalls mehr als ENDSTOP_Z_BACK_MOVE
                if (!moveHomeAxis(Z_AXIS, 0.1f * (-1 * nHomeDir), float(homingFeedrate_[Z_AXIS] / ENDSTOP_Z_RETEST_REDUCTION_FACTOR * 5.0f), QueueMoveMode::Homing))
                    return;
            } else { // Wir sind aus dem schalterbereich raus, müssten also nicht weiter zurücksetzen:
                     //1) egal ob der schalter zu anfang überfahren war oder nicht: etwas zurücksetzen, nachdem der schalter angefahren wurde.
                     //2) hier wird in jedem Fall etwas weiter weggefahren, sodass man wieder neu auf Z anfahren kann.
                if (!moveHomeAxis(Z_AXIS, Z_ENDSTOP_MAX_HYSTERESIS * (-1 * nHomeDir), float(homingFeedrate_[Z_AXIS] / ENDSTOP_Z_RETEST_REDUCTION_FACTOR * 2.0f), QueueMoveMode::Homing))
                    return;
                break;
            }
        }

        // A release must have actually opened the switch before retesting.
        if (Printer::isZMinEndstopHit())
            return;

        //3. langsames Fahren bis zum Schalterkontakt:
        if (!moveHomeAxis(Z_AXIS, (0.1f + ENDSTOP_Z_BACK_MOVE) * nHomeDir, float(homingFeedrate_[Z_AXIS] / ENDSTOP_Z_RETEST_REDUCTION_FACTOR), QueueMoveMode::HomingToEndstop) || !Printer::isZMinEndstopHit())
            return;


        // Set the motor position and the nominal axis origin to the switch coordinate.
        const int32_t homeSteps = nHomeDir < 0 ? 0 : zMotion.maxSteps();
        const float homeMM = homeSteps * axisMMPerSteps_[Z_AXIS];
        // Force conversion before the admission/publication lock on AVR.
        asm volatile("" : : "m"(homeMM));
        {
            InterruptProtectedBlock noInts;
            if (printJob.machineFaulted() || printJob.commandsBlocked() || !zStepperEnabled() || !Printer::isZMinEndstopHit())
                return;
            zMotion.setMotorReference(homeSteps);
            setZAxisSteps(homeSteps, homeMM);
            // Publish the homed bit in the same verified reference transaction.
            zMotion.setHomed(true);
        }

        // show that we are active
        Printer::inactivity.recordActivity(HAL::timeInMilliseconds());
        UI_STATUS_UPD("");
    }
} // homeZAxis

void Printer::homeDigits() {
    // Base the new zero on uncorrected readings.
    strainGauge.clearZeroOffset();
    short average = 0;
    if (readAveragePressure(&average)) {
        Com::printFLN(PSTR("DigitOffset failed reading "));
    } else if (strainGauge.setZeroFromAverage(average)) {
        Com::printFLN(PSTR("DigitOffset = "), average);
    } else {
        Com::printFLN(PSTR("DigitOffset failed "), average);
    }
}

__attribute__((noinline)) bool Printer::homeAxis(bool xaxis, bool yaxis, bool zaxis)
{
    if (!EEPROM::settingsReady())
        return false;
    // Host and scan homing have the same menu exclusion as panel homing.
    // Periodic thermal service and raw key sampling remain available.
    UIDisplay::ScopedActionExclusion panelExclusion(uid);
    panelExclusion.markHoming();
    uid.leaveMaintenanceForHost();
    Printer::idleStatus.cancel();

    // Drain queued, direct and Advance output before invalidating references.
    // Do not wait for a paused print to resume inside homing.
    bool ok = Commands::waitForMotion(Commands::MotionWait::AllOutputs, Commands::PauseWait::Cancel);
    servicePanelJog(); // Finish any released jog before establishing a new origin.
    if (isAnyScanRunning() && !Calibration::scanSession.dispatching())
        return false;
    disableCMPnow();
    if (ok)
        allowMovement();

    // Stop the sequence at the first unverified reference. In particular,
    // do not approach Z when the preceding clearance-related Y home failed.
    const bool requireY = !yaxis && zaxis && !Printer::isZHomeSafe();
    if (ok && requireY) {
        homeXYAxis(Y_AXIS);
        ok = isAxisHomed(Y_AXIS);
    }
    if (ok && xaxis) {
        homeXYAxis(X_AXIS);
        ok = isAxisHomed(X_AXIS);
    }
    if (ok && yaxis) {
        homeXYAxis(Y_AXIS);
        ok = isAxisHomed(Y_AXIS);
    }
    if (ok && zaxis) {
        homeZAxis();
        ok = isAxisHomed(Z_AXIS);
    }

    if (!ok) {
        lockMovement();
        if (Calibration::scanSession.dispatching())
            Calibration::scanSession.requestAbort(ScanAbort::EndstopProtection);
        Com::printFLN(PSTR("Error: Homing switch sequence failed"));
    } else if (xaxis && yaxis && zaxis)
        homeDigits();

    Printer::idleStatus.schedule(HAL::timeInMilliseconds());
    Commands::printCurrentPosition();
    return ok && !printJob.machineFaulted() && !printJob.commandsBlocked();
}

void Printer::homeAxesAndEnableCompensation(bool xaxis, bool yaxis, bool zaxis) {
    if (homeAxis(xaxis, yaxis, zaxis))
        enableCMPnow();
}
