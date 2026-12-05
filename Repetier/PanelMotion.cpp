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
#include "MotionNumericDomain.h"

namespace {
// Only the foreground transfers a completed jog. Timer0 may request release
// between reservation and the last edge; it never writes a position.
constexpr uint8_t pausedJogBit = 4;
constexpr uint8_t noJog = 0xff;
volatile uint8_t jogLedger = noJog;
int32_t directBeforeJog;

int32_t panelTravel(uint8_t axis, bool positive, bool held, float speed, int32_t motor) {
    const bool z = axis == Z_AXIS;
    const bool homed = Printer::isAxisHomed(axis);
    const int32_t maximum = Printer::softwareEndstopSteps(axis);
    if (positive ? (z ? Printer::isZMaxEndstopHit() : motor >= maximum)
                 : Printer::isMinEndstopHit(axis))
        return 0;

    // A held request is finite even without a position reference. The panel
    // rearms only on a fresh press. Reserve a bounded nominal time as well.
    const float distanceMM = !held ? (z ? 0.1f : 1.0f)
        : !homed ? (z ? 3.0f : 10.0f) : 60.0f * speed;
    int32_t magnitude;
    if (!MotionNumericDomain::roundStep(distanceMM * Printer::stepsPerMm(axis), magnitude) || magnitude <= 0)
        return 0;
    if (homed) {
        // Software maxima and references remain in their normal owners.
        // An existing negative offset may always retreat into valid travel.
        if (positive) {
            if (motor >= maximum) return 0;
            if (motor > 0) magnitude = RMath::min(magnitude, maximum - motor);
            else magnitude = RMath::min(magnitude, maximum);
        } else {
            if (motor <= 0) return 0;
            magnitude = RMath::min(magnitude, motor);
        }
    }
    const int32_t steps = positive ? magnitude : -magnitude;
    return z ? Printer::pause.limitZJog(steps) : steps;
}
}

bool Printer::panelJogActive() { return jogLedger != noJog; }

bool Printer::canStartPanelJog() {
    if (panelJogActive() || blockAll || printJob.commandsBlocked() ||
        !EEPROM::settingsReady() || toolHomingRequired() || isAnyScanRunning() ||
        TemperatureController::autotuneActive() || startLine.active() ||
        PrintLine::directMoveActive() || !Commands::panelJogEntryAllowed())
        return false;
    return pause.isSettled() || (printJob.isIdle() && !pause.blocksCalibration() && !PrintLine::hasLines());
}

bool Printer::startPanelJog(int8_t x, int8_t y, int8_t z, bool held) {
    if (!canStartPanelJog()) return false;
    // One physical panel axis per press. Mixed/opposed keys cannot leave an
    // unchecked secondary axis travelling when the primary meets a switch.
    if (uint8_t(bool(x)) + bool(y) + bool(z) != 1) return false;
    const uint8_t axis = x ? X_AXIS : y ? Y_AXIS : Z_AXIS;
    const int8_t direction = x ? x : y ? y : z;
    if (direction != 1 && direction != -1) return false;
    const bool homed = isAxisHomed(axis);
    const float speed = axis == Z_AXIS ? (homed ? 4.0f : 1.0f) : (homed ? 30.0f : 5.0f);
    const int32_t motor = axis == Z_AXIS ? zMotion.motorSteps() : xyMotion.motorSteps(axis);
    const int32_t distance = panelTravel(axis,direction > 0,held,speed,motor);
    if (!distance || !directPosition(axis).canRequest(distance) ||
        !DirectPosition::requestFits(motor,distance)) return false;

    const bool paused = pause.isSettled();
    const int32_t nominal = axis == Z_AXIS ? zMotion.nominalSteps() : xyMotion.nominalSteps(axis);
    // Preflight every integer ledger which can receive the accepted prefix.
    // The direct slot is idle and the nominal queue stationary at admission.
    if (!paused && (!DirectPosition::requestFits(nominal,distance) ||
        !DirectPosition::requestFits(cartesianPlanner.lastQueuedSteps(axis),distance)))
        return false;
    int32_t steps[4] = {};
    steps[axis] = distance;
    directBeforeJog = directSteps(axis);
    {
        InterruptProtectedBlock lock;
        if (blockAll || printJob.commandsBlocked() || PrintLine::directMoveActive() ||
            (paused ? !pause.isSettled() : pause.isPaused()) ||
            (held && !uid.maintenanceHoldCurrentLocked()) ||
            (axis == Z_AXIS && zMotion.motorSteps() != motor))
            return false;
        jogLedger = paused ? uint8_t(axis | pausedJogBit) : axis;
        if (axis == X_AXIS) xyMotion.requestDirect(X_AXIS,distance);
        else if (axis == Y_AXIS) xyMotion.requestDirect(Y_AXIS,distance);
        else zMotion.requestDirectMove(distance);
        PrintLine::reserveDirectMove(true);
    }
    inactivity.recordActivity(HAL::timeInMilliseconds());
    PrintLine::prepareDirectMove(steps,true,speed,GuardedStop::Normal,true);
    if (PrintLine::directMoveActive()) return true;
    // Preparation can refuse a calibrated rate/geometry. An already finished
    // short request is distinguishable by its accepted displacement.
    const bool moved = !blockAll && directSteps(axis) != directBeforeJog;
    servicePanelJog();
    return moved;
}

void Printer::releasePanelJog() {
    InterruptProtectedBlock lock;
    if (panelJogActive()) PrintLine::stopDirectMove();
}

void Printer::servicePanelJog() {
    const uint8_t ledger = jogLedger;
    if (ledger == noJog) return;
    const bool paused = ledger & pausedJogBit;
    if (PrintLine::directMoveActive()) {
        if (paused ? !pause.isSettled() : !printJob.isIdle() || pause.isPaused())
            releasePanelJog();
        return;
    }
    if (!paused && !blockAll && !printJob.emergencyLocked()) {
        const uint8_t axis = ledger;
        // Queue admission is fenced until this foreground transaction ends.
        // Subtract only this request's accepted prefix from the direct ledger.
        // A pre-existing tool offset, work offset, wobble and E carry survive.
        const int32_t displacement = directSteps(axis) - directBeforeJog;
        if (displacement) {
            moveTarget.addJogMM(axis,displacement * mmPerStep(axis));
            cartesianPlanner.transferJog(axis,displacement);
            InterruptProtectedBlock lock;
            if (axis == X_AXIS) xyMotion.transferJogToNominal(X_AXIS,directBeforeJog,displacement);
            else if (axis == Y_AXIS) xyMotion.transferJogToNominal(Y_AXIS,directBeforeJog,displacement);
            else zMotion.transferJogToNominal(directBeforeJog,displacement);
        }
    }
    jogLedger = noJog;
}

void Printer::invalidatePanelJog() {
    // All-axis power-off invalidates references even on a previously unhomed
    // machine. No stale jog target may start or publish after the reset.
    uid.leaveMaintenanceForHost();
    InterruptProtectedBlock lock;
    if (panelJogActive()) {
        PrintLine::abortDirectMoveForEmergency();
        const uint8_t axis = jogLedger & ~pausedJogBit;
        if (axis == X_AXIS) xyMotion.stopDirect(X_AXIS);
        else if (axis == Y_AXIS) xyMotion.stopDirect(Y_AXIS);
        else zMotion.stopDirectMove();
        jogLedger = noJog;
    }
}
