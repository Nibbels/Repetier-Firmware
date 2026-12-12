#include "Repetier.h"
#include "StepExecutor.h"
#include "MotionPlanner.h"
#include "MotionNumericDomain.h"

MoveQueue PrintLine::queue;

MoveQueue::RemainingMotion MoveQueue::remainingMotion() const {
    uint8_t index, entries;
    int32_t frontSteps;
    {
        InterruptProtectedBlock lock;
        index = readIndex_;
        entries = count_;
        frontSteps = active_ ? active_->stepsRemaining : -1;
    }

    RemainingMotion result{};
    // Timer1 may retire these slots after the snapshot. Only the foreground
    // can reuse them. Geometry and ramp parameters are stable during this call.
    for (uint8_t offset = 0; offset < entries; ++offset, nextIndex(index)) {
        const PrintLine& move = slots_[index];
        if (move.flags & (FLAG_WARMUP | FLAG_QUEUE_TASK))
            continue;
        const int32_t total = move.delta[move.primaryAxis];
        const int32_t left = offset == 0 && frontSteps >= 0 ? frontSteps : total;
        if (left <= 0 || total <= 0)
            continue;

        const auto& lookahead = move.lookahead;
        const float fraction = float(left) / total;
        const float invFullSpeed = 1.0 / move.fullSpeed;
        const float scale = lookahead.distance * invFullSpeed * fraction;
        result.xyzMm += sqrtf(RMath::sqr(lookahead.speedX) + RMath::sqr(lookahead.speedY)
                              + RMath::sqr(lookahead.speedZ)) * scale;
        result.filamentMm += fabsf(lookahead.speedE) * scale;
        result.seconds += estimateSeconds(move, total, left);
    }
    return result;
}

float MoveQueue::estimateSeconds(const PrintLine& move, uint32_t total, uint32_t left) {
    const auto& ramp = move.stepProfile;
    // The queue executor uses endpoint energy. Reconstruct the ETA ramps
    // from the complete segment; an active front has already consumed some of it.
    uint32_t acceleration, deceleration;
    MotionPlanner::unfittedRampSteps(move, acceleration, deceleration);
    MotionNumericDomain::fitRamps(acceleration, deceleration, total);

    const uint32_t completed = total - left;
    const uint32_t accelerating = completed < acceleration ? acceleration - completed : 0;
    const uint32_t braking = left < deceleration ? left : deceleration;
    const uint32_t cruising = left - accelerating - braking;

    const float twiceAcceleration = 2.0f * move.lookahead.accelerationPrim;
    const float startSquared = RMath::sqr(float(ramp.vStart));
    float peak = RMath::min(float(ramp.vMax), float(F_CPU / StepExecutor::minimumStepIntervalTicks));
    if (acceleration)
        peak = RMath::min(peak, sqrtf(startSquared + twiceAcceleration * acceleration));
    peak = RMath::max(1.0f, peak);

    // Each ramp uses its average step rate under constant acceleration.
    float seconds = cruising / peak;
    if (accelerating) {
        const float from = RMath::min(peak, sqrtf(startSquared + twiceAcceleration * completed));
        seconds += 2.0f * accelerating / (from + peak);
    }
    if (braking) {
        const float end = RMath::min(float(ramp.vEnd), peak);
        const float endSquared = RMath::sqr(end);
        const float from = braking == deceleration ? peak :
            sqrtf(endSquared + (RMath::sqr(peak) - endSquared) * (float(braking) / deceleration));
        seconds += 2.0f * braking / (from + end);
    }
    return seconds;
}

bool MoveQueue::sameGrid(const PrintLine& a, const PrintLine& b) {
    // Same signed spatial ratios. A fractional E carry can toggle only
    // the base E presence bit during uninterrupted positive extrusion.
    const uint8_t both=FLAG_JOIN_HOST|FLAG_JOIN_STEP_PROFILE_READY;
    if (a.queueTaskId()!=QueueTask::None || b.queueTaskId()!=QueueTask::None ||
        ((a.flags|b.flags)&(FLAG_WARMUP|FLAG_QUEUE_TASK|FLAG_ABORT_AT_ENDSTOPS|FLAG_BLOCKED)) ||
        (a.joinFlags & b.joinFlags & both)!=both ||
        !a.stepProfile.vEnd || !b.stepProfile.vStart ||
        a.primaryAxis!=b.primaryAxis || a.primaryAxis>Y_AXIS ||
        ((a.dir ^ b.dir) & ~(16<<E_AXIS)) || (a.dir & (16<<Z_AXIS)) ||
        ((a.joinFlags^b.joinFlags)&(FLAG_JOIN_EXTRUDING|FLAG_JOIN_RETRACTING)) ||
        bool(a.stepProfile.advanceL)!=bool(b.stepProfile.advanceL)) return false;
    if (a.dir!=b.dir && (!(a.joinFlags & FLAG_JOIN_EXTRUDING) ||
        a.stepProfile.advanceL!=b.stepProfile.advanceL)) return false;
    const uint32_t n=a.delta[a.primaryAxis], m=b.delta[b.primaryAxis];
    // Geometry chooses the largest delta as primary. Both cross
    // products therefore fit in 16 bits for this short-segment path.
    if (!n || !m || n>255 || m>255) return false;
    const uint8_t other=a.primaryAxis^1;
    if (uint16_t(uint8_t(a.delta[other]))*uint8_t(m)!=
        uint16_t(uint8_t(b.delta[other]))*uint8_t(n)) return false;
    if ((a.dir|b.dir) & (16<<E_AXIS)) {
        const float mm=Printer::mmPerStep(E_AXIS);
        if (mm>Printer::mmPerStep(a.primaryAxis)) return false;
        // Project both signed E velocities onto the lower common rate.
        // Multiply through by the higher rate to avoid division.
        const uint16_t va=a.stepProfile.vMax, vb=b.stepProfile.vMax;
        const float budget=Extruder::motionJerk()-3.0f*mm;
        if (!(fabsf(a.lookahead.speedE*vb-b.lookahead.speedE*va)
                <= budget*(va>vb ? va : vb))) return false;
    }
    return true;
}

uint32_t MoveQueue::gridGain(const PrintLine& move) {
    const uint32_t a=move.lookahead.accelerationPrim;
    const uint8_t n=uint8_t(move.delta[move.primaryAxis]);
    // Credit at most 2^22 steps/s^2 for braking. Even at 255
    // steps, 2*2^22*255 + 31250^2 fits in a uint32_t. Larger
    // physical accelerations still receive this conservative credit.
    return ((a<(1UL<<22) ? a : (1UL<<22))<<1)*n;
}

// Foreground, after publishing. Future appends cannot block any
// published slot. Start with rest at the end of the newest one.
void MoveQueue::extendLookahead() {
    uint8_t right=writeIndex_;
    previousIndex(right);
    uint32_t suffix=0;
    for (uint8_t depth=2; count_>=depth+2; ++depth) {
        uint8_t left=right;
        previousIndex(left);
        PrintLine& a=slot(left);
        const PrintLine& b=slot(right);
        // A published grid link certifies the immutable geometry,
        // motor mask and junction. Only the new link needs checking.
        // Older missing links ended the preceding append at a barrier
        // or already belonged to the protected prefix.
        if (depth==2 ? !sameGrid(a,b) :
                (a.flags & FLAG_QUEUE_TASK) || !(a.joinFlags & FLAG_JOIN_GRID)) break;
        const uint16_t speed=a.stepProfile.vMax < b.stepProfile.vMax
            ? a.stepProfile.vMax : b.stepProfile.vMax;
        const uint32_t ceiling=HAL::U16SquaredToU32(speed);
        const uint32_t gain=gridGain(b);
        const uint32_t bound=suffix+gain;
        suffix=bound<ceiling ? bound : ceiling;
        if ((a.joinFlags & FLAG_JOIN_GRID) && a.lookahead.gridExit()>=suffix) break;
        // Only Timer1 retires, only this producer appends. Recheck
        // after doing the arithmetic with interrupts enabled. The
        // two oldest slots can already be owned by the executor.
        {
            InterruptProtectedBlock lock;
            if (count_<depth+2) break;
            a.lookahead.setGridExit(suffix);
            a.joinFlags |= FLAG_JOIN_GRID;
        }
        right=left;
    }
}
