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
#include "MotionPlanner.h"

inline float MotionPlanner::safeSpeed(PrintLine& move, int8_t drivingAxis) {
    const auto& lookahead = move.lookahead;
    float xyMin = Printer::xyJerkLimit() * 0.5f;
    float mz = 0;
    float safe(xyMin);
    if (move.isZMove()) {
        mz = Printer::zJerkLimit() * 0.5f;
        if (move.isXOrYMove()) {
            if (fabs(lookahead.speedZ) > mz)
                safe = RMath::min(safe, mz * move.fullSpeed / fabs(lookahead.speedZ));
        } else {
            safe = mz;
        }
    }
    if (move.isEMove()) {
        if (move.isXYZMove())
            safe = RMath::min(safe, 0.5f * Extruder::current->maxEJerk * move.fullSpeed / fabs(lookahead.speedE));
        else
            safe = 0.5f * Extruder::current->maxEJerk; // This is a retraction move
    }

    // A minimum speed keeps the explicit integration stable.
    if (drivingAxis == X_AXIS || drivingAxis == Y_AXIS)
        safe = RMath::max(xyMin, safe);
    else if (drivingAxis == Z_AXIS)
        safe = RMath::max(mz, safe);

    return RMath::min(safe, move.fullSpeed);
} // safeSpeed

static float paceShortMove(float ticks, uint8_t queuedEntries) {
    // This admission policy stretches short segments while the queue refills.
    if (queuedEntries < MOVE_CACHE_LOW && ticks < LOW_TICKS_PER_MOVE)
        ticks += (LOW_TICKS_PER_MOVE - ticks) * 3 / (queuedEntries + 1);
    return ticks;
}

bool MotionPlanner::prepareMove(PrintLine& move, const float axisDistanceMM[4], float feedrate, const MoveQueue& queue) {
    return prepareCheckedMove(move,axisDistanceMM,feedrate,queue.count());
}

__attribute__((noinline)) bool MotionPlanner::prepareCheckedMove(PrintLine& move, const float axisDistanceMM[4], float feedrate, uint8_t queuedEntries) {
    using namespace MotionNumericDomain;
    static_assert(F_CPU == 16000000UL, "requalify ComputeV operand scaling");
    if (move.stepsRemaining <= 0 || !positive(feedrate) || !positive(move.lookahead.distance))
        return false;
    for (uint8_t axis=0; axis<4; ++axis) {
        if (!finite(axisDistanceMM[axis]) || axisDistanceMM[axis] < 0 ||
            (move.isMoveOfAxis(axis) && (!positive(axisDistanceMM[axis]) ||
                                       !positive(Printer::axisMaxFeedrate(axis)))))
            return false;
    }
    if (!positive(Printer::xyJerkLimit()) || !positive(Printer::zJerkLimit()) ||
        !positive(Extruder::current->maxEJerk))
        return false;
    const fast8_t drivingAxis = move.primaryAxis;
    auto& lookahead = move.lookahead;
    auto& stepProfile = move.stepProfile;
    // Keep the reserved two-byte layout until final linked fixtures
    // are migrated. There is no execution dispatch on these bytes.
    stepProfile.cadence = {0,0};
    float timeForMove = paceShortMove(float(F_CPU) * lookahead.distance / feedrate, queuedEntries);
    if (!timerTicks(timeForMove, move.timeInTicks)) return false;

    // Use the slowest allowed step interval across all moving axes.
    const uint32_t primarySteps = move.stepsRemaining;
    int32_t requestedInterval;
    if (!timerTicks(timeForMove / primarySteps, requestedInterval)) return false;
    const float toTicks = float(F_CPU) / primarySteps;
    // One-slot energy periods need the sum of the boundary roots to fit.
    // This representational cap is NOT the final sustainable CPU rate.
    int32_t limitInterval = RMath::max(requestedInterval, int32_t(512));
    for (uint8_t axis = 0; axis < 4; ++axis) {
        if (move.isMoveOfAxis(axis)) {
            int32_t axisInterval;
            if (!timerTicks(axisDistanceMM[axis] * toTicks / Printer::axisMaxFeedrate(axis), axisInterval))
                return false;
            limitInterval = RMath::max(limitInterval, axisInterval);
        }
    }
    // The final axis-limited nominal duration is the one reserved in
    // lookahead. Check the exact integer product before multiplying;
    // never publish the shorter pre-limit duration or a wrapped result.
    if (limitInterval != requestedInterval) {
        const uint32_t interval = uint32_t(limitInterval);
        if (primarySteps > uint32_t(INT32_MAX) / interval) return false;
        move.timeInTicks = int32_t(interval * primarySteps);
        timeForMove = float(move.timeInTicks);
    }

    // The integer step rate must be nonzero before its conversion.
    if (!positive(timeForMove) || uint32_t(limitInterval) > F_CPU) return false;
    float inverseTimeS = static_cast<float>(F_CPU) / timeForMove;
    if (move.isXMove()) {
        lookahead.speedX = axisDistanceMM[X_AXIS] * inverseTimeS;
        if (move.isXNegativeMove())
            lookahead.speedX = -lookahead.speedX;
    } else
        lookahead.speedX = 0;
    if (move.isYMove()) {
        lookahead.speedY = axisDistanceMM[Y_AXIS] * inverseTimeS;
        if (move.isYNegativeMove())
            lookahead.speedY = -lookahead.speedY;
    } else
        lookahead.speedY = 0;
    if (move.isZMove()) {
        lookahead.speedZ = axisDistanceMM[Z_AXIS] * inverseTimeS;
        if (move.isZNegativeMove())
            lookahead.speedZ = -lookahead.speedZ;
    } else
        lookahead.speedZ = 0;
    if (move.isEMove()) {
        lookahead.speedE = axisDistanceMM[E_AXIS] * inverseTimeS;
        if (move.isENegativeMove())
            lookahead.speedE = -lookahead.speedE;
    } else
        lookahead.speedE = 0;
    move.fullSpeed = lookahead.distance * inverseTimeS;
    if (!positive(move.fullSpeed) || !finite(lookahead.speedX) || !finite(lookahead.speedY) ||
        !finite(lookahead.speedZ) || !finite(lookahead.speedE) ||
        (move.isZMove() && !lookahead.speedZ) || (move.isEMove() && !lookahead.speedE))
        return false;
    // A secondary axis takes axisSteps / primarySteps of the primary
    // acceleration. Compare exact products and round the allowance down.
    const uint32_t* axisAcceleration = Printer::accelerationSteps(move.isEPositiveMove());
    uint32_t primaryAcceleration = axisAcceleration[drivingAxis];
    for (uint8_t axis = 0; axis < 4; ++axis) {
        const uint32_t axisSteps = move.delta[axis];
        if (axisSteps && !axisAcceleration[axis]) return false;
        if (!axisSteps || axisAcceleration[axis] >= primaryAcceleration)
            continue;

        const uint64_t allowance = uint64_t(axisAcceleration[axis]) * primarySteps;
        if (uint64_t(primaryAcceleration) * axisSteps > allowance) {
            primaryAcceleration = allowance <= UINT32_MAX
                ? uint32_t(allowance) / axisSteps : allowance / axisSteps;
        }
    }

    // Bresenham phase is now initialized by the executor when the move starts.

    lookahead.accelerationPrim = primaryAcceleration;

    // Scale the acceleration for the timer's fixed-point speed calculation.
    if (!scaledAcceleration(lookahead.accelerationPrim, stepProfile.fAcceleration)) return false;
    // Cache the exact binary32 reciprocal shared by both lookahead passes
    // and profile publication, in the former continuous-energy field.
    lookahead.invFullSpeed = 1.0f / move.fullSpeed;
    if (!positive(lookahead.invFullSpeed)) return false;
    lookahead.startSpeed = lookahead.endSpeed = lookahead.minSpeed = safeSpeed(move, drivingAxis);
    if (!positive(lookahead.startSpeed)) return false;
    if (lookahead.startSpeed > feedrate) {
        lookahead.startSpeed = lookahead.endSpeed = lookahead.minSpeed = feedrate;
    }
    stepProfile.vMax = F_CPU / limitInterval;

    if (!move.isXYZMove() || !move.isEPositiveMove()) { // No head move or E move only or sucking filament back
        stepProfile.advanceL = 0;
    } else {
        // Q16 lead per primary step/s = E-step fraction * lead time in seconds.
        // Derive from the frozen physical geometry, not a rounded (possibly
        // zero) vMax. With 0..250 ms and E <= primary, gain <= 16384;
        // every uint16_t execution rate then yields at most 16383 lead steps.
        const float gain = (float(move.delta[E_AXIS]) / float(primarySteps))
            * (Extruder::current->advanceL * 65.536f);
        if (!(gain >= 0.0f && gain <= 16384.0f)) return false;
        stepProfile.advanceL = uint16_t(gain);
    }
    return true;
}


// Convert planned entry and exit speeds to a step profile.
void MotionPlanner::prepareStepProfile(PrintLine& move) {
    auto& stepProfile = move.stepProfile;
    const auto& lookahead = move.lookahead;
    if (move.isStepProfileReady() || move.isWarmUp())
        return;

    const float invFullSpeed = lookahead.invFullSpeed;
    stepProfile.vStart = MotionNumericDomain::quantizedProfileRate(lookahead.startSpeed,invFullSpeed,stepProfile.vMax);
    stepProfile.vEnd = MotionNumericDomain::quantizedProfileRate(lookahead.endSpeed,invFullSpeed,stepProfile.vMax);

    uint32_t vmax2 = HAL::U16SquaredToU32(stepProfile.vMax);

    if (stepProfile.vStart == stepProfile.vMax) {
        stepProfile.accelSteps = 0;
    } else {
        stepProfile.accelSteps = ((vmax2 - HAL::U16SquaredToU32(stepProfile.vStart)) / (lookahead.accelerationPrim << 1)) + 1; // Always add 1 for missing precision
    }
    if (stepProfile.vEnd == stepProfile.vMax) {
        stepProfile.decelSteps = 0;
    } else {
        stepProfile.decelSteps = ((vmax2 - HAL::U16SquaredToU32(stepProfile.vEnd)) / (lookahead.accelerationPrim << 1)) + 1;
    }

    move.fitRampToRemainingSteps();
    move.markStepProfileReady();
}

inline void MotionPlanner::limitJunction(PrintLine& previous, const PrintLine& next) {
    auto& from = previous.lookahead;
    const auto& to = next.lookahead;
    // The XY limit weights the angle between the two moves by the previous move's length.
    float factor = 1.0;
    float lengthFactor = 1.0;
    if (from.distance < MAX_JERK_DISTANCE)
        lengthFactor = static_cast<float>(MAX_JERK_DISTANCE * MAX_JERK_DISTANCE) / (from.distance * from.distance);
    float maxJoinSpeed = RMath::min(next.fullSpeed, previous.fullSpeed);

    const float calculatedJerk = maxJoinSpeed * lengthFactor
        * (1.0 - (to.speedX * from.speedX + to.speedY * from.speedY + to.speedZ * from.speedZ)
            / (next.fullSpeed * previous.fullSpeed));

    if (calculatedJerk > Printer::xyJerkLimit()) {
        factor = Printer::xyJerkLimit() / calculatedJerk;
        if (factor * maxJoinSpeed * 2.0 < Printer::xyJerkLimit())
            factor = Printer::xyJerkLimit() / (2.0 * maxJoinSpeed);
    }

    if ((previous.dir | next.dir) & (16 << Z_AXIS)) {
        const float zJerk = fabs(to.speedZ - from.speedZ);
        if (zJerk > Printer::zJerkLimit())
            factor = RMath::min(factor, Printer::zJerkLimit() / zJerk);
    }

    const float eJerk = fabs(to.speedE - from.speedE);
    if (eJerk > Extruder::current->maxEJerk) {
        factor = RMath::min(factor, Extruder::current->maxEJerk / eJerk);
    }
    from.maxJunctionSpeed = maxJoinSpeed * factor;
}

inline void MotionPlanner::planDeceleration(MoveQueue& queue, uint8_t start, uint8_t first) {
    PrintLine* next = &queue.slot(start);
    while(start!=first) {
        MoveQueue::previousIndex(start);
        PrintLine& previous=queue.slot(start);
        previous.block();
        auto& from=previous.lookahead;
        auto& to=next->lookahead;
        // The backward pass limits the entry of this physical segment
        // using its actual exit rate (not the other segment's speed).
        const float join=MotionNumericDomain::limitProfileSpeed(
            to.endSpeed,from.maxJunctionSpeed,to.invFullSpeed,next->stepProfile.vMax,
            to.accelerationPrim,uint32_t(next->stepsRemaining));
        const float exit=RMath::max(from.minSpeed,join);
        const float entry=RMath::max(to.minSpeed,join);
        if(from.endSpeed!=exit) {
            from.endSpeed=exit;
            previous.invalidateStepProfile();
        }
        if(to.startSpeed!=entry) {
            to.startSpeed=entry;
            next->invalidateStepProfile();
        }
        next=&previous;
    }
}

inline void MotionPlanner::planAcceleration(MoveQueue& queue, uint8_t first, uint8_t end) {
    PrintLine* move=&queue.slot(first);
    while(first!=end) {
        MoveQueue::nextIndex(first);
        PrintLine& next=queue.slot(first);
        auto& from=move->lookahead;
        auto& to=next.lookahead;
        // Keep the first entry immutable. The backward pass established
        // an upper bound on the next entry: never raise it here, even
        // when this move has a larger independent safe-speed floor.
        const float exit=MotionNumericDomain::limitProfileSpeed(
            from.startSpeed,from.endSpeed,from.invFullSpeed,move->stepProfile.vMax,
            from.accelerationPrim,uint32_t(move->stepsRemaining));
        const float entry=RMath::min(to.startSpeed,
            RMath::max(to.minSpeed,RMath::min(exit,from.maxJunctionSpeed)));
        if(exit!=from.endSpeed) {
            from.endSpeed=exit;
            move->invalidateStepProfile();
            move->fixStartAndEndSpeed();
            next.setStartSpeedFixed(true);
        } else if(exit==from.maxJunctionSpeed) {
            move->setEndSpeedFixed(true);
            next.setStartSpeedFixed(true);
        }
        if(entry!=to.startSpeed) {
            to.startSpeed=entry;
            next.invalidateStepProfile();
        }
        move=&next;
    }
}

void MotionPlanner::updateLookahead(MoveQueue& queue) {
    constexpr millis_t planningReserveTicks = 45000L;
    const uint8_t end = queue.writeIndex();
    PrintLine& newest = queue.writeSlot();

    // The foreground is the sole producer. Timer1 may retire existing slots,
    // but cannot wrap readIndex back to its snapshot while end is unpublished.
    // Scan speculatively without masking IRQs; exclude the current front,
    // whose join flags may be fixed even without a retirement.
    uint8_t first;
    for (;;) {
        uint8_t read;
        {
            InterruptProtectedBlock lock;
            read = queue.readIndex();
            asm volatile("" ::: "memory");
        }
        // The SREG restore is not a general compiler memory barrier.
        asm volatile("" ::: "memory");
        // Keep the front and enough following motion available while lookahead runs.
        uint8_t limit = read;
        if (limit != end)
            MoveQueue::nextIndex(limit);
        millis_t reservedTicks = 0;
        while (reservedTicks < planningReserveTicks && limit != end) {
            reservedTicks += queue.slot(limit).timeInTicks;
            MoveQueue::nextIndex(limit);
        }

        first = end;
        while (first != limit && !queue.slot(first).isEndSpeedFixed())
            MoveQueue::previousIndex(first);
        if (first != end && queue.slot(first).isEndSpeedFixed())
            MoveQueue::nextIndex(first);

        // Only a retirement could have made a scanned slot active. Retry
        // without publishing anything if that happened. At most the existing
        // queued slots can retire; no new slot is published during this scan.
        InterruptProtectedBlock lock;
        if (queue.readIndex() != read)
            continue;
        queue.slot(first).block();
        asm volatile("" ::: "memory");
        break;
    }
    asm volatile("" ::: "memory");
    // Timer1 can continue up to the first move whose profile may be rewritten.
    PrintLine& firstMove = queue.slot(first);

    if (first == end) {
        newest.setStartSpeedFixed(true);
        prepareStepProfile(newest);
        newest.unblock();
        return;
    }

    uint8_t previousIndex = end;
    MoveQueue::previousIndex(previousIndex);
    PrintLine& previous = queue.slot(previousIndex);

    // E-only moves fix the join. With Advance, an extrusion boundary also
    // keeps the conservative entry and exit so nozzle pressure can change.
    // See Repetier-Firmware issue 837 for the fast travel to print case.
    if (previous.isEOnlyMove() != newest.isEOnlyMove()
        || (Printer::extrusionOutput.advanceEnabled() && previous.isEMove() != newest.isEMove())) {
        previous.setEndSpeedFixed(true);
        newest.setStartSpeedFixed(true);
        prepareStepProfile(newest);
        firstMove.unblock();
        return;
    }

    limitJunction(previous, newest);
    planDeceleration(queue, end, first);
    planAcceleration(queue, first, end);

    // Release each recalculated move as soon as its step profile is ready.
    do {
        PrintLine& move = queue.slot(first);
        prepareStepProfile(move);
        move.unblock();
        MoveQueue::nextIndex(first);
        queue.slot(first).block();
    } while (first != end);

    prepareStepProfile(newest);
    newest.unblock();
}
