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
#include "FastRoot98.h"
#include "ScanProbe.h"
#include "MotionPlanner.h"
#include "StepExecutor.h"

// ================ Sanity checks ================
#ifdef EXTRUDER_SPEED
#error EXTRUDER_SPEED is not used any more. Values are now taken from extruder definition.
#endif // EXTRUDER_SPEED

#ifdef ENDSTOPPULLUPS
#error ENDSTOPPULLUPS is now replaced by individual pullup configuration!
#endif // ENDSTOPPULLUPS

#ifdef EXT0_PID_PGAIN
#error The PID system has changed. Please use the new float number options!
#endif // EXT0_PID_PGAIN

static_assert(X_STEP_PIN >= 0 && Y_STEP_PIN >= 0 && Z_STEP_PIN >= 0,
              "X_STEP_PIN, Y_STEP_PIN and Z_STEP_PIN must be assigned");
static_assert(EXT0_STEP_PIN >= 0, "EXT0_STEP_PIN must be assigned");
static_assert(EXT0_DIR_PIN >= 0, "EXT0_DIR_PIN must be assigned");





PrintLine PrintLine::direct;

PrintLine::ActiveMove PrintLine::activeMove() {
    InterruptProtectedBlock lock;
    if (!Printer::printJob.machineFaulted()) {
        // A pending direct slot or pause does not own motion until the
        // queue's completed energy reaches zero.
        if (StepExecutor::queuedMotionMoving()) {
            const auto* move=queue.active();
            return {ActiveMove::Source::Queued,uint8_t(move->dir >> 4)};
        }
        if (directMoveActive()) {
            if (direct.task >= DIRECT_PREPARED && direct.task != DIRECT_PREPARED_CANCELLED && direct.stepsRemaining > 0)
                return {ActiveMove::Source::Direct, uint8_t(direct.dir >> 4)};
        } else if (!Printer::printJob.stopBraking() && Printer::pause.allowsQueueAdvance()) {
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

void PrintLine::setSegmentGeometry(const float axisDistanceMM[], bool conservativeUpper) {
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
        const float distance = conservativeUpper ? fastGeometryUpperRoot(distanceSquared) : (float)sqrt(distanceSquared);
        lookahead.distance = RMath::max(distance, lookahead.distance);
    }
}

/** \brief Put a move to the current destination coordinates into the movement cache.
  If the cache is full, the method will wait, until a place gets free. During
  wait communication and temperature control is enabled.

  @param mode Identifies a homing leg and whether an endstop aborts the whole move.
  @param updateWobble Recalculate the XY correction for a G-code XYZ move.
 */
__attribute__((noinline)) QueueMoveResult PrintLine::prepareQueueMove(MoveTarget& draft, QueueMoveMode mode,
                                            uint8_t pathOptimize, float feedrate,
                                            bool updateWobble, uint8_t clearWobbleAxes, bool ordinaryHost,
                                            uint16_t xyAccelerationLimit) {
    // All callers wait before taking their modal snapshot. No periodic
    // callbacks, new producers or owner writes during this preflight.
    const bool homing = mode == QueueMoveMode::Homing || mode == QueueMoveMode::HomingToEndstop;
    if (Printer::printJob.machineFaulted() || Printer::printJob.commandsBlocked() ||
        (!homing && Printer::toolHomingRequired()) || queue.count() >= MoveQueue::capacity ||
        !MotionNumericDomain::positive(feedrate))
        return QueueMoveResult::Rejected;

    // Reserve the future unpublished slot without exposing warmup entries.
    // Once an empty queue is observed, Timer1 cannot increase its count.
    // No foreground pump runs before publication. Only this producer can
    // refill the queue or postpone relaxation, so a warmup stays due.
    const bool warmup = !queue.count() && Printer::extrusionOutput.relaxDelayElapsed() && pathOptimize;
    uint8_t slot = queue.writeIndex();
    if (warmup)
        for (uint8_t w=0; w<MoveQueue::warmupLines; ++w) MoveQueue::nextIndex(slot);
    PrintLine* p = &queue.slot(slot);
    p->setQueueTaskId(QueueTask::None);
    p->flags = (mode == QueueMoveMode::StopAtEndstop || mode == QueueMoveMode::HomingToEndstop) ? FLAG_ABORT_AT_ENDSTOPS : 0;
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
        const float distanceMM = steps == 0 ? 0.0f : steps * scale;
        if (!MotionNumericDomain::finite(distanceMM)) return QueueMoveResult::Rejected;
        axisDistanceMM[axis] = fabs(distanceMM);
        p->setAxisSteps(axis, steps);
    }

    const bool noMotion = p->isNoMove();
    if (xyAccelerationLimit && (ordinaryHost || p->isZMove() || p->isEMove()))
        return QueueMoveResult::Rejected;
    if (!noMotion) {
        const uint8_t occupancy = warmup ? MoveQueue::warmupLines : queue.count();
        // Low queue depth still has a nonmonotone pacing term. Keep the
        // exact metric for it and all guarded/internal motion.
        p->setSegmentGeometry(axisDistanceMM, ordinaryHost && occupancy >= MOVE_CACHE_LOW);
        if (!MotionPlanner::prepareCheckedMove(*p, axisDistanceMM, feedrate, occupancy, ordinaryHost, xyAccelerationLimit,
                                               ordinaryHost ? &extrusion.requestedSteps : nullptr, &draft))
            return QueueMoveResult::Rejected;
    }
    if (Printer::printJob.machineFaulted() || Printer::printJob.commandsBlocked())
        return QueueMoveResult::Rejected;

    // Valid zero-step requests still retain exact modal and E quantization
    // state, but no warmup, motion, layer or motor publication is needed.
    Printer::moveTarget = draft;
    Printer::wobbleCorrection = correction;
    for (uint8_t axis=0; axis<3; ++axis)
        Printer::cartesianPlanner.setAxisSteps(axis,targetSteps[axis]);
    Printer::extrusionPlanner.commitPrepared(extrusion);
    if (noMotion) return QueueMoveResult::NoMotion;

    // Mark only the fully admitted unpublished slot, before warmup changes
    // queue visibility. Cache the calibrated integer bound outside Timer1.
    const bool prime = Printer::startLine.active();
    if (FirstModelLayer::hasModelIntent(*p, ordinaryHost, prime)) {
        const float calibratedOneMillimeter = Printer::stepsPerMm(Z_AXIS);
        const int32_t wholeSteps = int32_t(calibratedOneMillimeter);
        const int32_t oneMillimeter = wholeSteps + (calibratedOneMillimeter > float(wholeSteps));
        // Materialize before masking; pure arithmetic may otherwise move
        // across the interrupt barrier. Non-model moves need no conversion.
        asm volatile("" : : "m"(oneMillimeter));
        InterruptProtectedBlock lock;
        const bool supported = Printer::areAxisHomed() && Printer::zMotion.compensationEnabled()
            && Printer::pause.allowsQueueAdvance() && !Printer::printJob.machineFaulted()
            && !Printer::printJob.commandsBlocked() && !Printer::extrusionOutput.blocked()
            && !PrintLine::directMoveActive() && !Printer::xyMotion.hasQueuedOvertravel()
            && !Printer::zMotion.hasQueuedOvertravel() && !Printer::toolHomingRequired();
        Printer::senseOffsetMinimum.publish(*p, Printer::cartesianPlanner.lastQueuedSteps(Z_AXIS),
            ordinaryHost, prime, supported, oneMillimeter);
    }
    Printer::unmarkAllSteppersDisabled();
    if (warmup) PrintLine::publishWarmup();
    if (Printer::printJob.machineFaulted()) return QueueMoveResult::Rejected;
    if (!Printer::startLine.active()) {
        const PrintLayers::PlannedMove move{
            Printer::cartesianPlanner.lastQueuedSteps(Z_AXIS), p->isZMove(), p->isXOrYMove(), p->isEPositiveMove()};
        if (Printer::layers.recordPlannedMove(move, Printer::stepsPerMm(Z_AXIS)))
            Printer::layers.rememberFadeCrossing(bedMeshFadeEndSteps());
    }
    MotionPlanner::updateLookahead(queue);
    if (ordinaryHost && pathOptimize && mode == QueueMoveMode::Ordinary)
        p->joinFlags |= FLAG_JOIN_HOST;
    MotionPlanner::recordSupply(*p);
    if (pathOptimize)
        Printer::extrusionOutput.postponeRelaxation();
    if ((!ordinaryHost || !queue.storeRepeat()) && !queue.publish(true))
        return QueueMoveResult::Rejected;
    if (ordinaryHost) queue.extendLookahead();
    return QueueMoveResult::Published;
} // prepareQueueMove

int32_t PrintLine::guardedAxisPosition(uint8_t axis) {
    if (axis == Z_AXIS)
        return Printer::zMotion.motorSteps();
    return axis < Z_AXIS ? Printer::xyMotion.motorSteps(axis) : 0;
}

GuardedMoveResult PrintLine::runGuardedMoveTo(uint8_t axis, int32_t targetSteps,
                                             uint16_t stepsPerSecond, GuardedStop stop,
                                             GuardedMoveOwner owner) {
    const bool output = owner == GuardedMoveOwner::Presentation;
    // Presentation starts only from the outer foreground. Its restricted
    // panel navigation must retain the ordinary Stop/Reset confirmation.
    UIDisplay::ScopedActionExclusion panelExclusion(uid, !output);
    if (axis > Z_AXIS || !stepsPerSecond ||
        (stop != GuardedStop::Closed && stop != GuardedStop::Open && stop != GuardedStop::Distance))
        return {GuardedMoveStatus::Denied, 0};

    const int32_t origin = guardedAxisPosition(axis);
    const auto admitted = [axis, stop, output] {
        const bool ownerAdmitted = output
            ? (Printer::printJob.presenting() && stop == GuardedStop::Distance &&
               (axis == Y_AXIS || axis == Z_AXIS) && Printer::areAxisHomed())
            : Printer::printJob.isIdle();
        return !Printer::printJob.machineFaulted() && Printer::movementUnlocked() &&
               ownerAdmitted && !Printer::pause.blocksCalibration() &&
               !hasLines() && !directMoveActive() && !isAnyScanRunning() &&
               Printer::isAxisHomed(axis) && !Printer::zMotion.compensationEnabled() &&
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
    prepareDirectMove(steps, false, feedrate, stop);
    while (directMoveActive())
        Commands::checkForPeriodicalActions(Calibrating);
    const int32_t position = guardedAxisPosition(axis);
    if (position != origin) Printer::inactivity.recordActivity(HAL::timeInMilliseconds());
    if (Printer::printJob.machineFaulted() || Printer::printJob.commandsBlocked() || !Printer::isAxisHomed(axis) ||
        (output && (!Printer::printJob.presenting() || !Printer::areAxisHomed())))
        return {GuardedMoveStatus::Cancelled, position};
    if (stop == GuardedStop::Distance)
        return {position == targetSteps ? GuardedMoveStatus::PositionReached : GuardedMoveStatus::Limit, position};
    return {(direct.flags & FLAG_GUARDED_STOP_MASK) == static_cast<uint8_t>(GuardedStop::Distance)
                ? GuardedMoveStatus::SwitchReached : GuardedMoveStatus::Limit, position};
}

GuardedMoveResult PrintLine::runScanMove(int32_t steps, bool emergencyRetreat) {
    auto& z = Printer::zMotion;
    const bool referenceRequired = z.isHomed();
    // Only the owning attempt may close a grant. In particular a second
    // call during the active slot must neither borrow nor retire that slot.
    if (emergencyRetreat && !Printer::printJob.retreatReady())
        return {GuardedMoveStatus::Cancelled, z.scanSteps()};
    struct RetreatAttempt {
        bool owns;
        ~RetreatAttempt() {
            if (!owns) return;
            InterruptProtectedBlock lock;
            Printer::printJob.endRetreat();
        }
    } attempt{emergencyRetreat};
    const auto cancelled = [emergencyRetreat] {
        return emergencyRetreat ? !Printer::printJob.retreatReady() :
            (Printer::printJob.machineFaulted() || Printer::printJob.commandsBlocked() ||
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
    constexpr uint16_t nominalRate = guardedCalibrationNominalRate;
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
    // Preserve the established scan period exactly; calculate it once
    // in the foreground rather than in every Timer1 pulse.
    const uint32_t scanPeriod = HAL::CPUDivU2(rate);
    asm volatile("" : : "m"(feedrate), "m"(rate), "m"(scanPeriod));
    {
        InterruptProtectedBlock lock;
        if (cancelled() || hasLines() || directMoveActive() || !Printer::zStepperEnabled() ||
            (referenceRequired && !z.isHomed()) || z.scanSteps() != origin ||
            (!emergencyRetreat && (!Calibration::scanSession.dispatching() ||
                                  Printer::pause.blocksCalibration())))
            return {GuardedMoveStatus::Denied, origin};
        if (!steps)
            return {GuardedMoveStatus::PositionReached, origin};
        // Consume once in the same transaction as the validated +Z slot.
        if (emergencyRetreat && !Printer::printJob.beginRetreat())
            return {GuardedMoveStatus::Cancelled, origin};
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
        // A fixed-rate scan consumes only this member of the direct profile.
        direct.directProfile.plateauTicks = scanPeriod;
        direct.stepProfile.advanceL = 0;
        direct.stepProfile.vStart = direct.stepProfile.vEnd = direct.stepProfile.vMax = rate;
        direct.fullSpeed = feedrate;
        Printer::senseOffsetControl.revokeObservationLocked();
        direct.task = DIRECT_PREPARED;
    }
    while (directMoveActive())
        Commands::checkForPeriodicalActions(Calibrating);
    z.setScanInProgress(false);
    const int32_t actual = z.scanSteps();
    if (emergencyRetreat ? !Printer::printJob.retreatActive() : cancelled())
        return {GuardedMoveStatus::Cancelled, actual};
    // A coordinate match is not a successful scan if the driver or an
    // established reference was lost. Report failure even at the last pulse.
    if (!Printer::zStepperEnabled() || (referenceRequired && !z.isHomed()))
        return {GuardedMoveStatus::Limit, actual};
    return {actual == target ? GuardedMoveStatus::PositionReached : GuardedMoveStatus::Limit, actual};
}

void PrintLine::prepareDirectMove(const int32_t steps[4], bool stoppable, float explicitFeedrate,
                                  GuardedStop guard, bool panelJog) {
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
    if (panelJog || guard != GuardedStop::Normal)
        feedrate = explicitFeedrate;
    // Preserve the panel's previously qualified minimum of two steps/s
    // until the expanded long-wait domain is qualified on combined images.
    if (!MotionPlanner::prepareCheckedMove(direct, axisDistanceMM, feedrate, queue.count()) ||
        (panelJog && direct.stepProfile.vMax < 2)) {
        InterruptProtectedBlock publish;
        Printer::stopDirectAxis(X_AXIS);
        Printer::stopDirectAxis(Y_AXIS);
        Printer::stopDirectAxis(Z_AXIS);
        Printer::stopDirectAxis(E_AXIS);
        direct.stepsRemaining = 0;
        direct.task = DIRECT_IDLE;
        return;
    }
    const uint32_t primaryAcceleration = direct.lookahead.accelerationPrim;
    const uint16_t maximum = RMath::min(uint16_t(31250),direct.stepProfile.vMax);
    // Panel maintenance starts and ends at rest, with a gentler forward
    // ramp and the same calibrated braking envelope. Ordinary and guarded
    // direct motion keep the planner's equal quantized safe endpoints.
    const uint16_t endpoint = panelJog ? 0 : RMath::min(maximum,direct.stepProfile.vEnd);
    direct.stepProfile.vStart = direct.stepProfile.vEnd = endpoint;
    direct.stepProfile.vMax = maximum;
    direct.directProfile=PreparedDirectProfile::prepare(maximum,endpoint,
                                                        primaryAcceleration,panelJog);
    direct.markStepProfileReady();

    bool cancelled;
    {
        InterruptProtectedBlock publish;
        if (Printer::printJob.machineFaulted() || !directMovePreparing(direct.task)) {
            abortDirectMoveForEmergency();
            // Fixed physical axes: no variable index/stride calculation under IRQ mask.
            Printer::stopDirectAxis(X_AXIS);
            Printer::stopDirectAxis(Y_AXIS);
            Printer::stopDirectAxis(Z_AXIS);
            Printer::stopDirectAxis(E_AXIS);
            return;
        }
        cancelled = direct.task == DIRECT_PREPARING_STOPPED;
        direct.task = cancelled ? DIRECT_PREPARED_CANCELLED :
            (stoppable ? DIRECT_PREPARED_STOPPABLE : DIRECT_PREPARED);
    }
    if (!cancelled) Printer::inactivity.recordActivity(HAL::timeInMilliseconds());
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

void PrintLine::publishWarmup() {
    // Publish the reserved entries in front of the prepared move.
    uint8_t w = MoveQueue::warmupLines;
    while (w--) {
        PrintLine* p = &queue.writeSlot();
        p->setQueueTaskId(QueueTask::None);
        p->flags = FLAG_WARMUP;
        p->joinFlags = FLAG_JOIN_STEP_PROFILE_READY | FLAG_JOIN_END_FIXED | FLAG_JOIN_START_FIXED;
        p->dir = 0;
        p->setWaitForXLinesFilled(w);
        if (!queue.publish(true)) return;
    }
}

bool PrintLine::waitForFreeLine() {
    while (!Printer::printJob.machineFaulted() && !Printer::printJob.commandsBlocked()) {
        if (queue.count() < MoveQueue::capacity)
            return true;
        Commands::checkForPeriodicalActions(Processing);
    }
    return false;
} // waitForFreeLine
