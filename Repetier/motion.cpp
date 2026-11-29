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

// PrintLine move preparation and queue/direct-move integration; lookahead and pulse execution belong to MotionPlanner and StepExecutor.

#include "Repetier.h"
#include "MotionNumericDomain.h"
#include "ScanProbe.h"
#include "MotionPlanner.h"

// ================ Sanity checks ================
#ifndef STEP_PACKING_MIN_INTERVAL
#error Please add new parameter STEP_PACKING_MIN_INTERVAL to your configuration.
#else
#if STEP_PACKING_MIN_INTERVAL < MIN_STEP_PACKING_MIN_INTERVAL || STEP_PACKING_MIN_INTERVAL > MAX_STEP_PACKING_MIN_INTERVAL
#error STEP_PACKING_MIN_INTERVAL should be in range of MIN_STEP_PACKING_MIN_INTERVAL .. MAX_STEP_PACKING_MIN_INTERVAL
#endif // STEP_PACKING_MIN_INTERVAL<MIN_STEP_PACKING_MIN_INTERVAL || STEP_PACKING_MIN_INTERVAL>MAX_STEP_PACKING_MIN_INTERVAL
#endif // STEP_PACKING_MIN_INTERVAL

#ifdef EXTRUDER_SPEED
#error EXTRUDER_SPEED is not used any more. Values are now taken from extruder definition.
#endif // EXTRUDER_SPEED

#ifdef ENDSTOPPULLUPS
#error ENDSTOPPULLUPS is now replaced by individual pullup configuration!
#endif // ENDSTOPPULLUPS

#ifdef EXT0_PID_PGAIN
#error The PID system has changed. Please use the new float number options!
#endif // EXT0_PID_PGAIN

// ####################################################################################
// ##   No configuration below this line - just some errorchecking
// ####################################################################################
#if X_STEP_PIN < 0 || Y_STEP_PIN < 0 || Z_STEP_PIN < 0
#error One of the following pins is not assigned: X_STEP_PIN,Y_STEP_PIN,Z_STEP_PIN
#endif // X_STEP_PIN<0 || Y_STEP_PIN<0 || Z_STEP_PIN<0

#if EXT0_STEP_PIN < 0
#error EXT0_STEP_PIN not set to a pin number.
#endif // EXT0_STEP_PIN<0 && NUM_EXTRUDER>0

#if EXT0_DIR_PIN < 0
#error EXT0_DIR_PIN not set to a pin number.
#endif // EXT0_DIR_PIN<0 && NUM_EXTRUDER>0





PrintLine PrintLine::direct;

PrintLine::ActiveMove PrintLine::activeMove() {
    InterruptProtectedBlock lock;
    if (!Printer::blockAll) {
        // Use Timer1's priority. Even a direct slot being prepared holds the queue.
        if (directMoveActive()) {
            if (direct.task >= DIRECT_PREPARED && direct.task != DIRECT_PREPARED_CANCELLED && direct.stepsRemaining > 0)
                return {ActiveMove::Source::Direct, uint8_t(direct.dir >> 4)};
        } else if (Printer::pause.allowsQueueAdvance()) {
            const auto* move = queue.active();
            if (move && move->queueTaskId() == QueueTask::None && !move->isWarmUp() && move->stepsRemaining > 0)
                return {ActiveMove::Source::Queued, uint8_t(move->dir >> 4)};
        }
    }
    return {ActiveMove::Source::None, 0};
}

void PrintLine::setAxisSteps(uint8_t axis, int32_t steps) {
    if (steps >= 0)
        setPositiveDirectionForAxis(axis);
    else
        steps = -steps;
    delta[axis] = steps;
    if (steps)
        setMoveOfAxis(axis);
}

void PrintLine::setSegmentGeometry(const float axisDistanceMM[]) {
    // The largest step count drives Bresenham, with ties ordered E, Z, X, Y.
    if (delta[Y_AXIS] > delta[X_AXIS] && delta[Y_AXIS] > delta[Z_AXIS] && delta[Y_AXIS] > delta[E_AXIS])
        primaryAxis = Y_AXIS;
    else if (delta[X_AXIS] > delta[Z_AXIS] && delta[X_AXIS] > delta[E_AXIS])
        primaryAxis = X_AXIS;
    else if (delta[Z_AXIS] > delta[E_AXIS])
        primaryAxis = Z_AXIS;
    else
        primaryAxis = E_AXIS;
    stepsRemaining = delta[primaryAxis];

    lookahead.distance = axisDistanceMM[E_AXIS];
    if (isXYZMove()) {
        float distanceSquared = axisDistanceMM[X_AXIS] * axisDistanceMM[X_AXIS]
            + axisDistanceMM[Y_AXIS] * axisDistanceMM[Y_AXIS];
        if (isZMove())
            distanceSquared += axisDistanceMM[Z_AXIS] * axisDistanceMM[Z_AXIS];
        lookahead.distance = RMath::max((float)sqrt(distanceSquared), lookahead.distance);
    }
}

/** \brief Put a move to the current destination coordinates into the movement cache.
  If the cache is full, the method will wait, until a place gets free. During
  wait communication and temperature control is enabled.

  @param abortAtEndstops Stop this move at any endstop during move.
   Otherwise the endstop causes an ignore of moving that axis but coordinates will move
  @param updateWobble Recalculate the XY correction for a G-code XYZ move.
 */
__attribute__((noinline)) QueueMoveResult PrintLine::prepareQueueMove(MoveTarget& draft, uint8_t abortAtEndstops,
                                            uint8_t pathOptimize, float feedrate,
                                            bool updateWobble, uint8_t clearWobbleAxes) {
    // All callers wait before taking their modal snapshot. No periodic
    // callbacks, new producers or owner writes during this preflight.
    if (Printer::blockAll || Printer::printJob.commandsBlocked() ||
        queue.count() >= MoveQueue::capacity ||
        !MotionNumericDomain::positive(feedrate))
        return QueueMoveResult::Rejected;

    // Reserve the future unpublished slot without exposing warmup entries.
    // Once an empty queue is observed, Timer1 cannot increase its count.
    // The relax countdown only falls while foreground is not publishing.
    const bool warmup = !queue.count() && Printer::extrusionOutput.relaxDelayElapsed() && pathOptimize;
    uint8_t slot = queue.writeIndex();
    if (warmup)
        for (uint8_t w=0; w<4; ++w) MoveQueue::nextIndex(slot);
    PrintLine* p = &queue.slot(slot);
    p->setQueueTaskId(QueueTask::None);
    p->flags = (abortAtEndstops ? FLAG_ABORT_AT_ENDSTOPS : 0);
    p->joinFlags = 0;
    p->dir = 0;
    if (!pathOptimize) p->setEndSpeedFixed(true);

    WobbleCorrection correction = Printer::wobbleCorrection;
    if (clearWobbleAxes & 1) correction.clearAxis(X_AXIS);
    if (clearWobbleAxes & 2) correction.clearAxis(Y_AXIS);
    if (updateWobble) Printer::updateWobbleFixOffsets(correction);
    float axisDistanceMM[4];
    int32_t targetSteps[3];
    ExtrusionPlanner::Prepared extrusion;
    for (uint8_t axis=0; axis<4; ++axis) {
        int32_t steps;
        if (axis == E_AXIS) {
            const float targetE = draft.machineMM(E_AXIS);
            const float targetRemainder = draft.remainderMM(E_AXIS);
            const float flow = Printer::flowMultiplier() * Printer::digitCompensation.extrusionFactor();
            if (!Printer::extrusionPlanner.prepareSteps({targetE,targetRemainder},flow,
                                                         Printer::stepsPerMm(E_AXIS),extrusion))
                return QueueMoveResult::Rejected;
            steps = extrusion.steps;
        } else {
            if (!Printer::prepareDestinationSteps(axis,draft,correction,targetSteps[axis]) ||
                !MotionNumericDomain::delta(Printer::cartesianPlanner.lastQueuedSteps(axis),
                                             targetSteps[axis],steps))
                return QueueMoveResult::Rejected;
        }
        const float scale = Printer::mmPerStep(axis);
        if (!MotionNumericDomain::positive(scale)) return QueueMoveResult::Rejected;
        const float distanceMM = steps * scale;
        if (!MotionNumericDomain::finite(distanceMM)) return QueueMoveResult::Rejected;
        axisDistanceMM[axis] = fabs(distanceMM);
        p->setAxisSteps(axis, steps);
    }

    const bool noMotion = p->isNoMove();
    if (!noMotion) {
        p->setSegmentGeometry(axisDistanceMM);
        const uint8_t occupancy = warmup ? 4 : queue.count();
        if (!MotionPlanner::prepareCheckedMove(*p, axisDistanceMM, feedrate, occupancy))
            return QueueMoveResult::Rejected;
    }
    if (Printer::blockAll || Printer::printJob.commandsBlocked())
        return QueueMoveResult::Rejected;

    // Valid zero-step requests still retain exact modal and E quantization
    // state, but no warmup, motion, layer or motor publication is needed.
    Printer::moveTarget = draft;
    Printer::wobbleCorrection = correction;
    for (uint8_t axis=0; axis<3; ++axis)
        Printer::cartesianPlanner.setAxisSteps(axis,targetSteps[axis]);
    Printer::extrusionPlanner.commitPrepared(extrusion);
    if (noMotion) return QueueMoveResult::NoMotion;

    Printer::unmarkAllSteppersDisabled();
    if (warmup) PrintLine::insertWaitMovesIfNeeded(pathOptimize, 0);
    if (!Printer::startLine.active()) {
        const PrintLayers::PlannedMove move{
            Printer::cartesianPlanner.lastQueuedSteps(Z_AXIS), p->isZMove(), p->isXOrYMove(), p->isEPositiveMove()};
        Printer::layers.recordPlannedMove(move, Printer::stepsPerMm(Z_AXIS), bedMatrixHighestZSteps(), bedMatrixLowestZSteps());
    }
    MotionPlanner::updateLookahead(queue);
    if (pathOptimize)
        Printer::extrusionOutput.postponeRelaxation();
    queue.publish(true);
    return QueueMoveResult::Published;
} // prepareQueueMove

int32_t PrintLine::guardedAxisPosition(uint8_t axis) {
    InterruptProtectedBlock lock;
    if (axis == Z_AXIS)
        return Printer::zMotion.motorSteps();
    return axis < Z_AXIS ? Printer::xyMotion.motorSteps(axis) : 0;
}

GuardedMoveResult PrintLine::runGuardedMoveTo(uint8_t axis, int32_t targetSteps,
                                             uint16_t stepsPerSecond, GuardedStop stop) {
    UIDisplay::ScopedActionExclusion panelExclusion(uid);
    if (axis > Z_AXIS || !stepsPerSecond ||
        (stop != GuardedStop::Closed && stop != GuardedStop::Open && stop != GuardedStop::Distance))
        return {GuardedMoveStatus::Denied, 0};

    const int32_t origin = guardedAxisPosition(axis);
    const auto admitted = [axis] {
        return !Printer::blockAll && Printer::movementUnlocked() &&
               Printer::printJob.isIdle() && !Printer::pause.blocksCalibration() &&
               !hasLines() && !directMoveActive() && !isAnyScanRunning() &&
               Printer::isAxisHomed(axis) && !Printer::doHeatBedZCompensation &&
               Printer::zMotion.correctionCleared();
    };
    if (!admitted())
        return {GuardedMoveStatus::Denied, origin};
    // Reject invalid or excessive requests without signed arithmetic overflow.
    const int64_t delta = int64_t(targetSteps) - origin;
    const int32_t travel = Printer::softwareEndstopSteps(axis);
    if (travel <= 0 || delta > INT32_MAX || delta <= INT32_MIN ||
        delta > int64_t(travel) + travel/10 ||
        delta < -(int64_t(travel) + travel/10) ||
        (stop == GuardedStop::Closed && delta >= 0) ||
        (stop == GuardedStop::Open && delta <= 0))
        return {GuardedMoveStatus::Denied, origin};
    if (!delta)
        return {GuardedMoveStatus::PositionReached, origin};

    const float mmPerStep = Printer::mmPerStep(axis);
    const float feedrate = stepsPerSecond * mmPerStep;
    const float axisLimit = Printer::axisMaxFeedrate(axis);
    if (!(feedrate > 0) || !isfinite(feedrate) ||
        !(axisLimit > 0) || !isfinite(axisLimit))
        return {GuardedMoveStatus::Denied, origin};
    // The existing planner stores duration in signed 32-bit timer ticks
    // and speed in integer steps/s. Reject unrepresentable calibration
    // requests before reserving the slot, rather than wrapping either.
    const float distanceMM = static_cast<float>(delta > 0 ? delta : -delta) * mmPerStep;
    const float requestedTicks = float(F_CPU) * distanceMM / feedrate;
    const float limitedTicks = float(F_CPU) * distanceMM / axisLimit;
    if (!(requestedTicks < 2147483648.0f && limitedTicks < 2147483648.0f &&
          axisLimit >= mmPerStep))
        return {GuardedMoveStatus::Denied, origin};
    int32_t steps[4] = {};
    steps[axis] = static_cast<int32_t>(delta);
    if (!Printer::directPosition(axis).canRequest(steps[axis]))
        return {GuardedMoveStatus::Denied, origin};
    Printer::inactivity.recordActivity(HAL::timeInMilliseconds());
    {
        InterruptProtectedBlock lock;
        if (!admitted() || guardedAxisPosition(axis) != origin)
            return {GuardedMoveStatus::Denied, origin};
        Printer::xyMotion.requestDirect(X_AXIS, steps[X_AXIS]);
        Printer::xyMotion.requestDirect(Y_AXIS, steps[Y_AXIS]);
        Printer::zMotion.requestDirectMove(steps[Z_AXIS]);
        Printer::stopDirectAxis(E_AXIS);
        reserveDirectMove(false);
    }
    prepareDirectMove(steps, false, FEEDRATE_DIRECTCONFIG, feedrate, stop);
    while (directMoveActive())
        Commands::checkForPeriodicalActions(Calibrating);
    Printer::inactivity.recordActivity(HAL::timeInMilliseconds());
    const int32_t position = guardedAxisPosition(axis);
    if (Printer::blockAll || Printer::printJob.commandsBlocked() || !Printer::isAxisHomed(axis))
        return {GuardedMoveStatus::Cancelled, position};
    if (stop == GuardedStop::Distance)
        return {position == targetSteps ? GuardedMoveStatus::PositionReached : GuardedMoveStatus::Limit, position};
    return {(direct.flags & FLAG_GUARDED_STOP_MASK) == static_cast<uint8_t>(GuardedStop::Distance)
                ? GuardedMoveStatus::SwitchReached : GuardedMoveStatus::Limit, position};
}

GuardedMoveResult PrintLine::runScanMove(int32_t steps, bool emergencyRetreat) {
    auto& z = Printer::zMotion;
    const bool referenceRequired = z.isHomed();
    const auto cancelled = [emergencyRetreat] {
        if (Printer::printJob.emergencyLocked())
            return true;
        return emergencyRetreat ? !Printer::blockAll :
            (Printer::blockAll || Printer::printJob.commandsBlocked() ||
             Calibration::scanSession.aborting() || !isAnyScanRunning());
    };
    if (cancelled())
        return {GuardedMoveStatus::Cancelled, z.scanSteps()};
    // A clipped correction can become reachable during retreat. Freeze
    // correction work during the scan-coordinate transaction.
    while (!emergencyRetreat && Printer::needsCMPwait()) {
        Commands::checkForPeriodicalActions(Processing);
        if (cancelled())
            return {GuardedMoveStatus::Cancelled, z.scanSteps()};
    }

    const float scale = Printer::stepsPerMm(Z_AXIS);
    const float maxRate = scale * Printer::axisMaxFeedrate(Z_AXIS);
    constexpr uint16_t nominalRate = 1000000UL / (XYZ_STEPPER_HIGH_DELAY + XYZ_STEPPER_LOW_DELAY);
    const int32_t origin = z.scanSteps();
    const int64_t target = int64_t(origin) + steps;
    const int64_t travel = int64_t(z.maxSteps()) + z.minOvertravel();
    if (!(scale > 0) || !isfinite(scale) || !(maxRate >= 1) || !isfinite(maxRate) ||
        target < INT32_MIN || target > INT32_MAX || steps == INT32_MIN ||
        travel <= 0 || steps > travel || steps < -travel ||
        (emergencyRetreat && (steps <= 0 || float(steps) > 5.0f * scale)) ||
        (steps < 0 && !z.isHomed()))
        return {GuardedMoveStatus::Denied, origin};
    const uint16_t rate = maxRate < nominalRate ? static_cast<uint16_t>(maxRate) : nominalRate;
    const float feedrate = rate / scale;
    asm volatile("" : : "m"(feedrate), "m"(rate));
    {
        InterruptProtectedBlock lock;
        if (cancelled() || hasLines() || directMoveActive() || !Printer::zStepperEnabled() ||
            (referenceRequired && !z.isHomed()) || z.scanSteps() != origin ||
            (!emergencyRetreat && (!Calibration::scanSession.dispatching() ||
                                  Printer::pause.blocksCalibration())))
            return {GuardedMoveStatus::Denied, origin};
        if (!steps)
            return {GuardedMoveStatus::PositionReached, origin};
        // Constant-rate single-axis profile; common executor clock,
        // Bresenham, Z ledger and STEP termination. No separate delay.
        z.setScanInProgress(true);
        direct.flags = FLAG_ABORT_AT_ENDSTOPS | FLAG_GUARDED_STOP_MASK | FLAG_SCAN_PATH |
                       (emergencyRetreat ? FLAG_MECHANICAL_RETREAT : 0) |
                       (referenceRequired ? FLAG_SCAN_REFERENCE_REQUIRED : 0);
        direct.joinFlags = 0;
        direct.dir = 0;
        direct.delta[X_AXIS] = direct.delta[Y_AXIS] = direct.delta[E_AXIS] = 0;
        direct.setAxisSteps(Z_AXIS, steps);
        direct.primaryAxis = Z_AXIS;
        direct.stepsRemaining = direct.delta[Z_AXIS];
        // Fixed stores instead of the compiler's aggregate-clear loop.
        direct.stepProfile.accelSteps = direct.stepProfile.decelSteps = 0;
        direct.stepProfile.fAcceleration = direct.stepProfile.advanceL = 0;
        direct.stepProfile.cadence = {0,0};
        direct.stepProfile.vStart = direct.stepProfile.vEnd = direct.stepProfile.vMax = rate;
        direct.fullSpeed = feedrate;
        direct.task = DIRECT_PREPARED;
    }
    while (directMoveActive())
        Commands::checkForPeriodicalActions(Calibrating);
    z.setScanInProgress(false);
    const int32_t actual = z.scanSteps();
    if (cancelled())
        return {GuardedMoveStatus::Cancelled, actual};
    // A coordinate match is not a successful scan if the driver or an
    // established reference was lost. Report failure even at the last pulse.
    if (!Printer::zStepperEnabled() || (referenceRequired && !z.isHomed()))
        return {GuardedMoveStatus::Limit, actual};
    return {actual == target ? GuardedMoveStatus::PositionReached : GuardedMoveStatus::Limit, actual};
}

void PrintLine::prepareDirectMove(const int32_t steps[4], bool stoppable, bool feedrateSource,
                                  float explicitFeedrate, GuardedStop guard) {
    // The magnitude of INT32_MIN cannot be represented in a slot.
    // Reject before setAxisSteps could negate it. Cancel the reservation
    // and all requested direct targets using the existing owner lock.
    for (uint8_t axis=0; axis<4; ++axis) {
        if (steps[axis] == INT32_MIN) {
            InterruptProtectedBlock publish;
            Printer::stopDirectAxis(X_AXIS);
            Printer::stopDirectAxis(Y_AXIS);
            Printer::stopDirectAxis(Z_AXIS);
            Printer::stopDirectAxis(E_AXIS);
            direct.stepsRemaining=0;
            direct.task=DIRECT_IDLE;
            return;
        }
    }
    direct.flags = FLAG_ABORT_AT_ENDSTOPS | static_cast<uint8_t>(guard);
    direct.joinFlags = 0;
    direct.fixStartAndEndSpeed();
    direct.dir = 0;

    float axisDistanceMM[4];
    for (uint8_t axis = 0; axis < 4; axis++) {
        direct.setAxisSteps(axis, steps[axis]);
        axisDistanceMM[axis] = fabs(direct.delta[axis] * Printer::mmPerStep(axis));
    }
    if (direct.isNoMove()) {
        direct.stepsRemaining = 0;
        direct.task = DIRECT_IDLE;
        return;
    }

    // Reactivate planner scratch after a previous ordinary direct profile.
    direct.lookahead = {};
    direct.setSegmentGeometry(axisDistanceMM);

    float feedrate = (direct.isXOrYMove() ? STANDARD_POSITION_FEEDRATE_XY : direct.isZMove() ? STANDARD_POSITION_FEEDRATE_Z : STANDARD_POSITION_FEEDRATE_E);
    if (feedrateSource == FEEDRATE_GCODE) {
        feedrate = Printer::requestedFeedrate();
        // Menu positioning means only one axis moves at once. Hoever this is not valid for continue moves etc. but they should not have gcode feedrates at all.
        if (direct.isZMove() && feedrate > STANDARD_POSITION_FEEDRATE_Z) {
            feedrate = STANDARD_POSITION_FEEDRATE_Z;
        }
    }

    if (guard != GuardedStop::Normal)
        feedrate = explicitFeedrate;
    if (!MotionPlanner::prepareCheckedMove(direct, axisDistanceMM, feedrate, queue.count())) {
        InterruptProtectedBlock publish;
        Printer::stopDirectAxis(X_AXIS);
        Printer::stopDirectAxis(Y_AXIS);
        Printer::stopDirectAxis(Z_AXIS);
        Printer::stopDirectAxis(E_AXIS);
        direct.stepsRemaining = 0;
        direct.task = DIRECT_IDLE;
        return;
    }
    MotionPlanner::prepareStepProfile(direct);
    if (guard == GuardedStop::Normal) {
        const uint16_t maximum = RMath::min(uint16_t(31250),direct.stepProfile.vMax);
        direct.stepProfile.vStart = RMath::min(maximum,direct.stepProfile.vStart);
        direct.stepProfile.vEnd = RMath::min(maximum,direct.stepProfile.vEnd);
        direct.stepProfile.vMax = maximum;
        // Compute exact stopping horizon before the publication mask.
        const auto limits=PreparedDirectProfile::prepare(maximum,direct.stepProfile.vEnd,
                                                         direct.lookahead.accelerationPrim);
        direct.directProfile=limits;
    }

    InterruptProtectedBlock publish;
    if (Printer::blockAll
        || Printer::printJob.emergencyLocked()
    ) {
        abortDirectMoveForEmergency();
        // Fixed physical axes: no variable index/stride calculation under IRQ mask.
        Printer::stopDirectAxis(X_AXIS);
        Printer::stopDirectAxis(Y_AXIS);
        Printer::stopDirectAxis(Z_AXIS);
        Printer::stopDirectAxis(E_AXIS);
        return;
    }
    direct.task = direct.task == DIRECT_PREPARING_STOPPED ? DIRECT_PREPARED_CANCELLED :
        (stoppable ? DIRECT_PREPARED_STOPPABLE : DIRECT_PREPARED);
}

// Call with interrupts masked. During preparation only the phase is shared.
void PrintLine::stopDirectMove() {
    const char phase = direct.task;
    if (directMovePreparing(phase)) {
        direct.task = DIRECT_PREPARING_STOPPED;
        return;
    }
    if(phase==DIRECT_RUNNING || phase==DIRECT_RUNNING_STOPPABLE) {
        // Atomic byte publication. In-flight pulse/ledger transactions
        // finish before Timer1 applies the cap. A repeated release is a no-op.
        direct.task=phase==DIRECT_RUNNING ? DIRECT_RUNNING_STOPPING : DIRECT_RUNNING_STOPPABLE_STOPPING;
        return;
    }
    if(phase==DIRECT_PREPARED || phase==DIRECT_PREPARED_STOPPABLE)
        direct.task=DIRECT_PREPARED_CANCELLED;
}

void PrintLine::fitRampToRemainingSteps() {
    if (static_cast<int32_t>(stepProfile.accelSteps + stepProfile.decelSteps) > stepsRemaining) {
        const uint32_t reduction = (stepProfile.accelSteps + stepProfile.decelSteps - stepsRemaining) >> 1;
        stepProfile.accelSteps -= RMath::min(static_cast<int32_t>(stepProfile.accelSteps), static_cast<int32_t>(reduction));
        stepProfile.decelSteps -= RMath::min(static_cast<int32_t>(stepProfile.decelSteps), static_cast<int32_t>(reduction));
    }
}

/** \brief Check if move is new. If it is insert some dummy moves to allow the path optimizer to work since it does
not act on the first two moves in the queue. The stepper timer will spot these moves and leave some time for
processing.
*/
uint8_t PrintLine::insertWaitMovesIfNeeded(uint8_t pathOptimize, uint8_t waitExtraLines) {
    if (queue.count() == 0
        && Printer::extrusionOutput.relaxDelayElapsed()
        && pathOptimize) // First line after some time - warmup needed
    {
        uint8_t w = 4;
        while (w--) {
            PrintLine* p = &queue.writeSlot();
            p->setQueueTaskId(QueueTask::None);
            p->flags = FLAG_WARMUP;
            p->joinFlags = FLAG_JOIN_STEP_PROFILE_READY | FLAG_JOIN_END_FIXED | FLAG_JOIN_START_FIXED;
            p->dir = 0;
            p->setWaitForXLinesFilled(w + waitExtraLines);
            p->setWaitTicks(100000); //repetier changed this from 25k to 100k in https://github.com/repetier/Repetier-Firmware/commit/2385051856278c189d7c1f1fd67acc27825c82ac#diff-11347f18746fb080f5bda21c30428558R1080
            queue.publish(true);
        }
        return 1;
    }
    return 0;
} // insertWaitMovesIfNeeded

bool PrintLine::waitForXFreeLines(uint8_t slots) {
    while (!Printer::blockAll && !Printer::printJob.commandsBlocked()) {
        if (queue.count() + slots <= MoveQueue::capacity)
            return true;
        Commands::checkForPeriodicalActions(Processing);
    }
    return false;
} // waitForXFreeLines
