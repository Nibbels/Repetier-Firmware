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

inline float MotionPlanner::safeSpeed(PrintLine& move) {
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
            safe = RMath::min(safe, 0.5f * Extruder::motionJerk() * move.fullSpeed / fabs(lookahead.speedE));
        else
            safe = 0.5f * Extruder::motionJerk(); // This is a retraction move
    }

    return RMath::min(safe, move.fullSpeed);
} // safeSpeed

// Foreground only. Time up to eight accepted short commands, not physical
// slots (a repeated command shares storage). A drain can be the best
// evidence of slow supply. Keep timing qualifying admissions across it.
namespace {
struct ShortRun {
    uint32_t windowStart;
    uint16_t rate, steps;
    uint8_t axis, count;

    static constexpr uint16_t maxSteps=64;
    static constexpr uint8_t reserveDepth=14;
    static bool accepts(uint32_t n) { return n>=2 && n<=maxSteps; }

    bool active(uint8_t motor, uint32_t age) const {
        return count && axis==motor && age<=1000;
    }

    bool continues(uint8_t motor, uint32_t n, uint32_t now) const {
        return accepts(n) && active(motor,now-windowStart);
    }

    static uint16_t withReserve(uint16_t value) { return value-value/8; }

    uint16_t nextRate(uint16_t sample, uint8_t queued, uint16_t maximum) const {
        if (queued==1) {
            // A single interval can only seed a new estimate. Compare
            // that seed or the previous estimate against the same cap.
            const uint16_t reserved=withReserve(count==1 ? sample : rate);
            if (count==1) return reserved>=maximum ? 0 : sample;
            // Trust a full slower window only if the previous estimate
            // could already limit this move. Keep filtering other gaps.
            if (count==8 && sample<=rate && reserved<=maximum) return sample;
        }
        if (!sample || !rate) return sample;
        if (sample>rate) {
            uint16_t rise=(sample-rate)/8;
            // A burst can fill the ring and leave a faster rate in force
            // long after the producer pauses. Limit recovery on a complete
            // eight-interval window. Keep shorter windows responsive to
            // longer chords. rate <= 31250, so the sum fits uint16_t.
            if (count==8 && queued>=MoveQueue::capacity-8) {
                const uint16_t cap=(rate+rate/2)/8; // floor(3*rate/16)
                if (rise>cap) rise=cap ? cap : 1;
            }
            return rate+rise;
        }
        if (queued>=MoveQueue::capacity-8) return rate;
        return rate-(rate-sample)/4;
    }

    uint16_t ceiling(uint16_t n, uint8_t queued) const {
        // A 2-step sample at 125 ms must not stretch a subsequent
        // 64-step move to four seconds. Apply the same slowest sampled
        // command cadence (8/s) to this move before the queue reserve.
        // Only called for n=2..64 with a measured rate of 1..31250.
        uint16_t limit=RMath::max(rate,uint16_t(n*8U));
        if (queued<reserveDepth) return withReserve(limit);
        if (queued>=MoveQueue::capacity-8) limit+=limit/8;
        return limit;
    }
} supply;
}

void MotionPlanner::recordSupply(const PrintLine& move) {
    const uint8_t motor=move.primaryAxis;
    // The slot is still unpublished. Its remaining step count is the
    // full primary delta computed by setSegmentGeometry.
    const uint32_t n=move.stepsRemaining;
    const uint8_t queued=PrintLine::queue.count();
    // A deep queue can stall the producer. Keep an existing shortage
    // until supply covers the move, but never learn a lower rate from
    // admissions delayed by the consumer.
    const bool deep=queued>=MoveQueue::capacity-8;
    if (!(move.joinFlags & FLAG_JOIN_HOST) || motor>Y_AXIS || (move.dir & (16<<Z_AXIS))
        || !ShortRun::accepts(n)
        || (deep && (!supply.count || !supply.rate || supply.rate>=move.stepProfile.vMax))) {
        supply.count=0;
        return;
    }
    const uint32_t now=HAL::timeInMilliseconds();
    const uint32_t age=now-supply.windowStart;
    // Waiting commands admitted in the same clock tick say nothing
    // about future supply. Start timing at the last of them.
    if (!supply.active(motor,age) || (!supply.rate && !age)) {
        supply.rate=0;
        supply.axis=motor;
    } else {
        // The new arrival completes one interval for each prior entry.
        const uint8_t intervals=supply.count;
        const uint16_t steps=supply.steps+uint16_t(n);
        const uint16_t elapsed=uint16_t(age);
        // Keep only windows that can take another 64 steps. At depth
        // one the first interval can seed the rate. A drain can use
        // any partial window averaging at most 125 ms per command.
        if (intervals<8 && steps<=256-ShortRun::maxSteps) {
            const bool seed=!supply.rate && (!queued || (queued==1 && intervals==1))
                && elapsed>=4 && elapsed<=125U*intervals;
            if (!seed) {
                supply.steps=steps;
                ++supply.count;
                return;
            }
        }
        // A shortened window can be dominated by waiting for an earlier
        // move. With ample reserve require all eight intervals to learn
        // a new shortage. A measured rate can still be updated.
        const bool usable=elapsed>=4 && (intervals==8 || queued<ShortRun::reserveDepth || supply.rate);
        // At most 256 steps / 4 ms fits uint16_t.
        uint16_t sample=usable ? uint32_t(steps)*1000/elapsed : 0;
        if (sample>31250) sample=31250;
        supply.rate=supply.nextRate(sample,queued,move.stepProfile.vMax);
    }
    supply.windowStart=now;
    supply.count=1;
    supply.steps=0;
}

static float paceShortMove(float ticks, uint8_t queuedEntries) {
    // Interpolate from the time threshold. For depths 2..9 the signed
    // weight is in [0,1), so binary32 rounding preserves feed order.
    // The historical startup weights at depths 0 and 1 remain negative.
    if (queuedEntries < MOVE_CACHE_LOW && ticks < LOW_TICKS_PER_MOVE)
        ticks = LOW_TICKS_PER_MOVE - ((LOW_TICKS_PER_MOVE - ticks) * (queuedEntries - 2)) / (queuedEntries + 1);
    return ticks;
}

bool MotionPlanner::prepareMove(PrintLine& move, const float axisDistanceMM[4], float feedrate, const MoveQueue& queue) {
    return prepareCheckedMove(move,axisDistanceMM,feedrate,queue.count());
}

// Select all axis limits before their shared primary-step projection. A scan
// cap changes only unpublished preparation, never persistent calibration.
bool MotionPlanner::prepareAcceleration(PrintLine& move, uint16_t xyAccelerationLimit) {
    using namespace MotionNumericDomain;
    if (xyAccelerationLimit &&
        (xyAccelerationLimit < ACCELERATION_MIN_XY || &move == &PrintLine::direct ||
         !move.isXOrYMove() || move.isZMove() || move.isEMove() ||
         move.stepsRemaining <= 0 || move.primaryAxis > Y_AXIS ||
         move.delta[move.primaryAxis] != move.stepsRemaining))
        return false;

    const uint32_t primarySteps = move.stepsRemaining;
    const uint32_t* axisAcceleration = Printer::accelerationSteps(move.joinFlags & FLAG_JOIN_EXTRUDING);
    uint32_t primaryAcceleration = axisAcceleration[move.primaryAxis];
    for (uint8_t axis = 0; axis < 4; ++axis) {
        const uint32_t axisSteps = move.delta[axis];
        if (!axisSteps)
            continue;
        uint32_t axisLimit = axisAcceleration[axis];
        if (xyAccelerationLimit && axis <= Y_AXIS) {
            if (move.delta[axis] < 0 || axisSteps > primarySteps)
                return false;
            if (!normalPositive(Printer::stepsPerMm(axis)))
                return false;
            const float product = float(xyAccelerationLimit) * Printer::stepsPerMm(axis);
            if (!positive(product))
                return false;
            // Prepared axis limits are below 1024000000. A larger cap
            // cannot constrain them, and must not reach an invalid cast.
            if (product < 2147483648.0f) {
                // Its predecessor is below the exact positive product,
                // even when binary32 multiplication rounded upward.
                const uint32_t cap = uint32_t(floatFromBits(bits(product) - 1));
                if (!cap)
                    return false;
                if (cap < axisLimit)
                    axisLimit = cap;
            }
        }
        if (!axisLimit)
            return false;
        if (axisLimit >= primaryAcceleration)
            continue;
        // A secondary axis takes axisSteps / primarySteps of the primary
        // acceleration. Project the combined limit once, rounding downward.
        const uint64_t allowance = uint64_t(axisLimit) * primarySteps;
        if (uint64_t(primaryAcceleration) * axisSteps > allowance)
            primaryAcceleration = allowance <= UINT32_MAX
                ? uint32_t(allowance) / axisSteps : allowance / axisSteps;
    }
    if (!primaryAccelerationFits(primaryAcceleration))
        return false;
    move.lookahead.accelerationPrim = primaryAcceleration;
    return true;
}

__attribute__((noinline)) bool MotionPlanner::prepareCheckedMove(PrintLine& move, const float axisDistanceMM[4], float feedrate, uint8_t queuedEntries, bool ordinaryHost,
                                                               uint16_t xyAccelerationLimit, const float* requestedESteps, const MoveTarget* draft) {
    using namespace MotionNumericDomain;
    static_assert(F_CPU == 16000000UL, "requalify motion timing at a different CPU frequency");
    if (xyAccelerationLimit && ordinaryHost)
        return false;
    if (move.stepsRemaining <= 0 || !positive(feedrate) || !positive(move.lookahead.distance))
        return false;
    if (!positive(Printer::xyJerkLimit()) || !positive(Printer::zJerkLimit()) ||
        !positive(Extruder::motionJerk()))
        return false;
    auto& lookahead = move.lookahead;
    auto& stepProfile = move.stepProfile;
    const bool queued = &move != &PrintLine::direct;
    if (ordinaryHost && (!queued || move.isAbortAtEndstops())) return false;
    const uint32_t primarySteps = move.stepsRemaining;
    // The host floor is in physical primary steps/s, after geometry and
    // M220, before safety/axis limits. Do not change the modal feedrate.
    // Avoid overflowing the division for a tiny positive host request.
    // N >= 1, so even the rounded distance/N cannot exceed distance.
    // The positive finite operands have the same ordering as their bits.
    const bool floorHost = ordinaryHost && bits(feedrate) <= bits(lookahead.distance) &&
        feedrate <= lookahead.distance / primarySteps;
    // Match the measured supply near half a ring. With little reserve
    // leave 1/8 for refilling. Use up to 1/8 extra when nearly full.
    // These local ceilings fit uint16_t and never feed back into the filter.
    uint16_t refill=0;
    if (ordinaryHost && supply.rate && !move.isZMove() &&
        supply.continues(move.primaryAxis,primarySteps,HAL::timeInMilliseconds()))
        refill=supply.ceiling(uint16_t(primarySteps),queuedEntries);
    // Keep the low-fill time floor even with a valid supply estimate.
    const float timeForMove = floorHost ? float(F_CPU) * primarySteps :
        paceShortMove(float(F_CPU) * lookahead.distance / feedrate, queuedEntries);
    if (!positive(timeForMove)) return false;
    // Keep the existing independent non-host/direct/guarded contract.
    int32_t legacyTicks;
    if (!ordinaryHost && !timerTicks(timeForMove, legacyTicks)) return false;

    // Only the interval per primary step must be representable for a
    // host move. The total nominal segment time is not stored.
    int32_t requestedInterval;
    if (floorHost) requestedInterval = F_CPU;
    else if (!timerTicks(timeForMove / primarySteps, requestedInterval)) return false;
    // Rounding at the 1-step/s boundary may add one tick. This is the
    // request only; never clamp a subsequent axis or safety limit up.
    if (ordinaryHost && requestedInterval > int32_t(F_CPU))
        requestedInterval = F_CPU;
    // One-slot energy periods need the sum of the boundary roots to fit.
    // This representational cap is NOT the final sustainable CPU rate.
    int32_t limitInterval = RMath::max(requestedInterval, int32_t(512));
    // Compare positive products before paying for the axis division.
    // In exponent units the top half of a normal float is 128*(e+127+x)
    // rounded down, for value (1+x)*2^e. See the exact bound in the test.
    const uint16_t intervalHigh = uint16_t(bits(float(limitInterval)) >> 16);
    // Bound the high word of 16 MHz / N before computing it. For each
    // high word of float(N), the smallest denominator gives the largest
    // ratio. The host proof covers all 3,969 bins including N rounding to
    // 2^31. Only divide when an axis can still tighten the interval.
    const uint16_t ticksHigh = uint16_t((bits(float(F_CPU)) >> 16) + 127*128 + 1
                                        - (bits(float(primarySteps)) >> 16));
    float toTicks = 0.0f;
    for (uint8_t axis = 0; axis < 4; ++axis) {
        const float distance = axisDistanceMM[axis];
        const uint32_t raw = bits(distance);
        if (!move.isMoveOfAxis(axis)) {
            if (raw >= 0x7f800000UL && raw != 0x80000000UL) return false;
            continue;
        }
        const float maxFeed = Printer::axisMaxFeedrate(axis);
        if (!positive(distance) || !positive(maxFeed)) return false;
        const uint16_t distanceHigh = uint16_t(raw >> 16);
        const uint16_t feedHigh = uint16_t(bits(maxFeed) >> 16);
        // 2^-8 < toTicks < 2^24. Keep exceptional products on the
        // original path. With a 66-unit gap the quotient before rounding
        // is at most 25/32 of the initial interval. Both sums fit uint16_t.
        if (distanceHigh >= 9*128 && distanceHigh < 231*128 && feedHigh >= 128 &&
            distanceHigh + ticksHigh + 66 <= feedHigh + intervalHigh)
            continue;
        if (!bits(toTicks)) toTicks = float(F_CPU) / primarySteps;
        int32_t axisInterval;
        if (!timerTicks(distance * toTicks / maxFeed, axisInterval)) return false;
        limitInterval = RMath::max(limitInterval, axisInterval);
    }
    // A lower axis limit is not permission to increase speed. Preserve
    // fail-closed admission if the existing integer rate cannot represent it.
    if (uint32_t(limitInterval) > F_CPU) return false;
    // Direct/guarded/internal policy remains separate. Only direct moves
    // consume this old continuous-time coordinate.
    float directTime = timeForMove;
    if (!ordinaryHost && limitInterval != requestedInterval) {
        const uint32_t interval = uint32_t(limitInterval);
        if (primarySteps > uint32_t(INT32_MAX) / interval) return false;
        directTime = float(interval * primarySteps);
    }
    if (uint32_t(limitInterval) <= UINT16_MAX) {
        // d>=512, so q=ceil(2*F_CPU/d) fits 16 bits. Halving q
        // overstates floor(F_CPU/d) exactly for even, inexact q.
        // 0 <= q*d-2*F_CPU < d makes low-word equality sufficient.
        const uint16_t d = uint16_t(limitInterval);
        const uint16_t q = uint16_t(PreparedDirectProfile::ceilEnergyPeriod(d));
        const bool extra = !(q & 1) && uint16_t(uint32_t(q) * d) != uint16_t(2UL * F_CPU);
        stepProfile.vMax = uint16_t((q >> 1) - extra);
    } else {
        stepProfile.vMax = F_CPU / limitInterval;
    }
    // Apply before projecting speeds and Advance. Never raise the
    // commanded rate, any axis ceiling or the primary rate limit.
    if (refill && refill<stepProfile.vMax) stepProfile.vMax=refill;
    // Queue geometry must describe the actual integer primary-rate
    // ceiling, not the pre-quantization floating request. This gives
    // both sides of a junction the same physical speed coordinate.
    float inverseTimeS = queued ? float(stepProfile.vMax) / primarySteps :
        static_cast<float>(F_CPU) / directTime;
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
    // Retain the post-flow deposition direction across integer base-step rounding.
    // Internal and direct moves supply their already quantized geometry.
    const float eSteps = requestedESteps ? *requestedESteps :
        (move.isENegativeMove() ? -float(move.delta[E_AXIS]) : float(move.delta[E_AXIS]));
    move.joinFlags &= ~(FLAG_JOIN_EXTRUDING | FLAG_JOIN_RETRACTING);
    if (eSteps != 0)
        move.joinFlags |= signbit(eSteps) ? FLAG_JOIN_RETRACTING : FLAG_JOIN_EXTRUDING;
    // Both calibrated and optional scan limits use this one checked projection
    // and fixed-point scaling. Bresenham phase belongs to the executor.
    if (!prepareAcceleration(move, xyAccelerationLimit)) return false;
    // Cache the exact binary32 reciprocal shared by both lookahead passes
    // and profile publication, in the former continuous-energy field.
    lookahead.invFullSpeed = 1.0f / move.fullSpeed;
    if (!positive(lookahead.invFullSpeed)) return false;
    // Direct moves enter and exit at the same quantized safe speed.
    // Queue endpoints are published together by updateLookahead.
    if (!queued) {
        const float endpoint = safeSpeed(move);
        if (!positive(endpoint)) return false;
        stepProfile.vStart = stepProfile.vEnd = MotionNumericDomain::quantizedProfileRate(
            RMath::min(endpoint, feedrate), lookahead.invFullSpeed, stepProfile.vMax);
    }

    if (!move.isXYZMove() || !(move.joinFlags & FLAG_JOIN_EXTRUDING)) {
        stepProfile.advanceL = 0;
    } else {
        // With fractional carry a positive host request is below primary+1.
        // Gain <= 32768 at the host rate ceiling 31250 gives <= 15625 steps.
        // Direct/integer geometry has ratio <= 1, including at uint16_t rates.
        const float scale = Extruder::current->advanceL * 65.536f;
        if (!(scale >= 0.0f && scale <= 16384.0f)) return false;
        // A straight 50 um command alternates 7/8 physical steps at
        // 152.38 steps/mm. Project at most one E step onto the requested axis
        // increment before both are rounded. Keep all physical geometry,
        // limits, direction flags and the E carry on their original basis.
        float advanceSteps = float(primarySteps);
        const uint8_t axis = move.primaryAxis;
        const uint8_t other = axis == X_AXIS ? Y_AXIS : X_AXIS;
        const auto& from = Printer::moveTarget;
        if (ordinaryHost && draft && scale && eSteps <= 1.0f && axis <= Y_AXIS &&
            !move.isZMove() && !move.isMoveOfAxis(other) &&
            draft->machineMM(other) == from.machineMM(other) && draft->remainderMM(other) == from.remainderMM(other) &&
            draft->machineMM(Z_AXIS) == from.machineMM(Z_AXIS) && draft->remainderMM(Z_AXIS) == from.remainderMM(Z_AXIS)) {
            const float dx = (draft->machineMM(axis) - from.machineMM(axis))
                           + (draft->remainderMM(axis) - from.remainderMM(axis));
            const float raw = (move.isPositiveMoveOfAxis(axis) ? dx : -dx) * Printer::stepsPerMm(axis);
            const float error = fabsf(raw - advanceSteps);
            // Require a compatible rounding error and limit the relative
            // change in unquantized gain to 1/8. eSteps/raw <= 1 here.
            // Leave close matches alone. Applying sub-percent changes
            // to equal step counts can split an otherwise uniform run.
            if (raw >= 1.0f && error < 1.0f && error <= 0.125f * raw && error > 0.01f * raw)
                advanceSteps = raw;
        }
        const float gain = (eSteps / advanceSteps) * scale;
        stepProfile.advanceL = uint16_t(gain);
    }
    return true;
}


// Reconstruct ramp lengths for the queue ETA only.
void MotionPlanner::unfittedRampSteps(const PrintLine& move, uint32_t& acceleration, uint32_t& deceleration) {
    const auto& profile = move.stepProfile;
    const uint32_t maximumSquared = HAL::U16SquaredToU32(profile.vMax);
    const uint32_t twiceAcceleration = move.lookahead.accelerationPrim << 1;
    acceleration = profile.vStart == profile.vMax ? 0 :
        (maximumSquared - HAL::U16SquaredToU32(profile.vStart)) / twiceAcceleration + 1;
    deceleration = profile.vEnd == profile.vMax ? 0 :
        (maximumSquared - HAL::U16SquaredToU32(profile.vEnd)) / twiceAcceleration + 1;
}

// Jump is an absolute value. With a positive finite budget and a
// nonnegative speed the binary32 words have the same ordering.
// A zero component change still needs a positive rounding allowance.
static __attribute__((noinline)) float limitJump(float join, float jump, float budget) {
    if (!MotionNumericDomain::positive(budget)) return 0;
    if (!MotionNumericDomain::bits(jump)) return join;
    return MotionNumericDomain::bits(join*jump)>MotionNumericDomain::bits(budget) ? budget/jump : join;
}

// A pair of independently stoppable segments is the deliberately
// conservative first continuous-junction contract. Limit both sides
// by the common physical path speed and by their own stopping distance.
// This does not rely on a third unpublished segment or on a nonzero
// minimum velocity. The executor must reserve the successor before
// actually using a positive exit.
inline uint16_t MotionPlanner::limitJunction(const PrintLine& previous, PrintLine& next, uint32_t previousSteps) {
    const auto& from=previous.lookahead;
    const auto& to=next.lookahead;
    float join=RMath::min(previous.fullSpeed,next.fullSpeed);

    // L1 bounds the actual XY velocity-vector change conservatively.
    // Reserve independent endpoint truncation and reduced-rate transfer
    // error (up to three axis steps/s on each component).
    const float xyJump=fabs(to.speedX*to.invFullSpeed-from.speedX*from.invFullSpeed)
        +fabs(to.speedY*to.invFullSpeed-from.speedY*from.invFullSpeed);
    const float xyBudget=Printer::xyJerkLimit()
        -3.0f*(Printer::mmPerStep(X_AXIS)+Printer::mmPerStep(Y_AXIS));
    join=limitJump(join,xyJump,xyBudget);

    if ((previous.dir|next.dir)&(16<<Z_AXIS)) {
        const float jump=fabs(to.speedZ*to.invFullSpeed-from.speedZ*from.invFullSpeed);
        const float budget=Printer::zJerkLimit()-3.0f*Printer::mmPerStep(Z_AXIS);
        join=limitJump(join,jump,budget);
    }
    if ((previous.dir|next.dir)&(16<<E_AXIS)) {
        const float jump=fabs(to.speedE*to.invFullSpeed-from.speedE*from.invFullSpeed);
        const float budget=Extruder::motionJerk()-3.0f*Printer::mmPerStep(E_AXIS);
        join=limitJump(join,jump,budget);
    }
    // Both endpoints of every segment are bounded by that segment's
    // own full-length rest envelope. A reduced entry or a future
    // stop-only exit always has a reachable distance corridor.
    uint16_t exitRate, entryRate;
    const float first=MotionNumericDomain::limitRestProfileSpeed(join,from.invFullSpeed,
        previous.stepProfile.vMax,from.accelerationPrim,previousSteps,exitRate);
    const float second=MotionNumericDomain::limitRestProfileSpeed(first,to.invFullSpeed,
        next.stepProfile.vMax,to.accelerationPrim,uint32_t(next.stepsRemaining),entryRate);
    if (MotionNumericDomain::bits(first)!=MotionNumericDomain::bits(second))
        exitRate=MotionNumericDomain::quantizedProfileRate(second,from.invFullSpeed,previous.stepProfile.vMax);
    if (!exitRate || !entryRate) {
        exitRate=entryRate=0;
    }
    next.stepProfile.vStart=entryRate;
    return exitRate;
}

void MotionPlanner::updateLookahead(MoveQueue& queue) {
    PrintLine& newest=queue.writeSlot();
    // Unpublished queue endpoints start stationary. A compatible
    // predecessor can replace the new entry before publication.
    newest.stepProfile.vStart=newest.stepProfile.vEnd=0;
    // Only the foreground publishes or modifies slots. Exclude both
    // current front and its possible reserved successor. With >=3
    // published slots the previous tail is neither. Never block this
    // published slot. A longer braking path can already depend on it.
    // Snapshot the mutable length. All other multi-byte input fields
    // stay immutable until the foreground reuses the storage.
    PrintLine* previous=nullptr;
    uint32_t previousSteps=0;
    {
        InterruptProtectedBlock lock;
        if (queue.count()>=3 && !newest.isEndSpeedFixed()) {
            uint8_t index=queue.writeIndex();
            MoveQueue::previousIndex(index);
            PrintLine& tail=queue.slot(index);
            if (tail.queueTaskId()==QueueTask::None && !tail.isWarmUp()
                && !tail.isBlocked() && !tail.isEndSpeedFixed() && tail.isStepProfileReady()) {
                previousSteps=uint32_t(tail.stepsRemaining);
                previous=&tail;
            }
        }
        asm volatile("" ::: "memory");
    }
    newest.setStartSpeedFixed(true);
    if (previous) {
        // E-only/retract and Advance print/travel ownership changes
        // remain deliberate stationary barriers, not mismatched floors.
        if (previous->isEOnlyMove()==newest.isEOnlyMove()
            && (Printer::extrusionOutput.advanceEnabled()
                ? !((previous->joinFlags ^ newest.joinFlags) & (FLAG_JOIN_EXTRUDING | FLAG_JOIN_RETRACTING))
                : !(previous->isEMove() && newest.isEMove()
                    && previous->isEPositiveMove()!=newest.isEPositiveMove()))) {
            const uint16_t exit=limitJunction(*previous,newest,previousSteps);
            // Only Timer1 can have shortened the queue. If it has
            // reached either protected slot, discard both endpoints.
            InterruptProtectedBlock lock;
            if (queue.count()>=3) {
                previous->stepProfile.vEnd=exit;
                previous->setEndSpeedFixed(true);
            } else {
                newest.stepProfile.vStart=0;
            }
        }
    }
    // The queue executor uses endpoint rates and acceleration. Its successor
    // is still unpublished, so Timer1 must stop if it cannot reserve it.
    newest.markStepProfileReady();
    newest.unblock();
}
