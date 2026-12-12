#include "Repetier.h"
#include "StepExecutor.h"
#include "MotionPlanner.h"
#include "MotionNumericDomain.h"

MoveQueue PrintLine::queue;

MoveQueue::RemainingMotion MoveQueue::remainingMotion() const {
    uint8_t index, entries;
    int32_t frontSteps;
    bool second;
    {
        InterruptProtectedBlock lock;
        index = readIndex_;
        entries = count_;
        frontSteps = active_ ? active_->stepsRemaining : -1;
        second = active_ && (active_->flags & FLAG_REPEAT_DONE);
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
        const bool repeat = (move.flags & FLAG_REPEAT) && (offset || !second);
        if ((left <= 0 && !repeat) || total <= 0)
            continue;

        const auto& lookahead = move.lookahead;
        const float fraction = float(left) / total + (repeat ? 1.f : 0.f);
        // In a closed grid slot distance has been retired. The time
        // coordinate is still total primary steps divided by their rate.
        const float scale = (move.joinFlags & FLAG_JOIN_GRID
            ? float(total) / move.stepProfile.vMax : lookahead.distance / move.fullSpeed) * fraction;
        result.xyzMm += sqrtf(RMath::sqr(lookahead.speedX) + RMath::sqr(lookahead.speedY)
                              + RMath::sqr(lookahead.speedZ)) * scale;
        result.filamentMm += fabsf(lookahead.speedE) * scale;
        if (left>0) result.seconds += estimateSeconds(move, total, left);
        if (repeat) result.seconds += estimateSeconds(move, total, total);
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

// Both G1s already passed the ordinary admission and junction checks.
// Only the foreground can replace this tail. Timer1 may retire it while
// comparing, so the final transaction rechecks the protected prefix.
bool MoveQueue::storeRepeat() {
    if (count_<3) return false;
    uint8_t index=writeIndex_;
    previousIndex(index);
    PrintLine& a=slot(index);
    const PrintLine& b=writeSlot();
    if (a.flags || b.flags || !(a.joinFlags & b.joinFlags & FLAG_JOIN_HOST) ||
        !a.stepProfile.vEnd || !b.stepProfile.vStart ||
        !a.isXOrYMove() || a.isZMove() || a.dir!=b.dir ||
        ((a.joinFlags^b.joinFlags)&~FLAG_JOIN_END_FIXED) ||
        a.stepProfile.vMax!=b.stepProfile.vMax ||
        a.stepProfile.advanceL!=b.stepProfile.advanceL ||
        b.stepsRemaining>255 || memcmp(a.delta,b.delta,sizeof(a.delta)) ||
        memcmp(&a.lookahead,&b.lookahead,sizeof(a.lookahead)) ||
        a.fullSpeed!=b.fullSpeed) return false;
    InterruptProtectedBlock lock;
    if (count_<3) return false;
    // The pair is now internal. Its outer exit is again an open tail.
    a.stepProfile.vEnd=0;
    a.setEndSpeedFixed(false);
    a.flags=FLAG_REPEAT;
    return true;
}

uint16_t MoveQueue::gridLimit(const PrintLine& a, const PrintLine& b) {
    // Return the common primary rate ceiling, or zero to keep the pair.
    // A motor swap is admissible only for a planar projection.
    constexpr uint8_t xyMask=(16<<X_AXIS)|(16<<Y_AXIS);
    if (a.queueTaskId()!=QueueTask::None || b.queueTaskId()!=QueueTask::None ||
        ((a.flags|b.flags)&(FLAG_WARMUP|FLAG_QUEUE_TASK|FLAG_ABORT_AT_ENDSTOPS|FLAG_BLOCKED)) ||
        !(a.joinFlags & b.joinFlags & FLAG_JOIN_HOST) ||
        !a.isStepProfileReady() || !b.isStepProfileReady() ||
        !a.stepProfile.vEnd || !b.stepProfile.vStart ||
        (a.primaryAxis!=b.primaryAxis && (a.primaryAxis>Y_AXIS || b.primaryAxis>Y_AXIS || (a.dir&(16<<Z_AXIS)))) ||
        ((a.joinFlags^b.joinFlags)&(FLAG_JOIN_EXTRUDING|FLAG_JOIN_RETRACTING)) ||
        bool(a.stepProfile.advanceL)!=bool(b.stepProfile.advanceL)) return 0;
    const uint32_t n=a.delta[a.primaryAxis], m=b.delta[b.primaryAxis];
    if (!n || !m || n>65535 || m>65535) return 0;
    uint16_t speed=a.stepProfile.vMax < b.stepProfile.vMax
        ? a.stepProfile.vMax : b.stepProfile.vMax;
    if (a.primaryAxis!=b.primaryAxis &&
        (uint32_t(a.delta[b.primaryAxis])>n || uint32_t(b.delta[a.primaryAxis])>m)) return 0;
    const uint16_t ga=a.stepProfile.advanceL, gb=b.stepProfile.advanceL;
    // Tolerate a fractional change of ideal lead only for a varying
    // primary length or XY projection. Actual pulse reversals are a
    // separate quality metric. Never reverse a motor moving in both.
    const bool similar=ga && (n!=m || ((a.dir|b.dir)&xyMask)==xyMask) &&
        n>=4 && m>=4 && uint32_t(ga>gb ? ga-gb : gb-ga)*speed < 65536;
    if (a.dir!=b.dir) {
        if (!(a.joinFlags & FLAG_JOIN_EXTRUDING) || a.primaryAxis>Y_AXIS || b.primaryAxis>Y_AXIS ||
            ((a.dir|b.dir)&(16<<Z_AXIS))) return 0;
        if ((a.dir^b.dir)!=(16<<E_AXIS) || ga!=gb) {
            if (!similar || !(a.dir&b.dir&xyMask) || (((a.dir^b.dir)<<4)&a.dir&b.dir)) return 0;
        }
    }
    // Per-axis velocity jump at rate U is
    // |deltaA*m - deltaB*n| * pitch * U / (n*m).
    float xy=0;
    for (uint8_t i=0; i<4; ++i) {
        if ((i==a.primaryAxis && i==b.primaryAxis) || !((a.dir|b.dir) & (16<<i))) continue;
        const uint32_t x=uint32_t(uint16_t(a.delta[i]))*uint16_t(m);
        const uint32_t y=uint32_t(uint16_t(b.delta[i]))*uint16_t(n);
        if (x==y) continue;
        const float mm=Printer::mmPerStep(i);
        const float jump=float(x>y ? x-y : y-x)*mm;
        if (i==E_AXIS) {
            if (mm>Printer::mmPerStep(a.primaryAxis) || mm>Printer::mmPerStep(b.primaryAxis) ||
                !(jump*speed <= (Extruder::motionJerk()-3.0f*mm)*float(n*m))) return 0;
        } else {
            if (i>Y_AXIS || a.primaryAxis>Y_AXIS || (a.dir&(16<<Z_AXIS)) || (ga && !similar)) return 0;
            xy+=jump;
        }
    }
    if (xy>0) {
        const float pitch=Printer::mmPerStep(X_AXIS)+Printer::mmPerStep(Y_AXIS);
        const float allowed=(Printer::xyJerkLimit()-3.f*pitch)*float(n*m);
        if (!(allowed>=xy)) return 0;
        if (xy*speed>allowed) {
            // Keep the original pair fallback on short, same-primary
            // over-budget chords. Opening these links disturbed E on arcs.
            if (a.primaryAxis==b.primaryAxis && (!ga || n<6 || m<6)) return 0;
            speed=uint16_t(allowed/xy);
        }
    }
    return speed;
}
uint32_t MoveQueue::gridGain(const PrintLine& move) {
    const uint32_t a=move.lookahead.accelerationPrim;
    uint16_t n=uint16_t(move.delta[move.primaryAxis]);
    if (move.flags & FLAG_REPEAT) n+=n; // repeat admission is limited to 255
    if (n<=255 && a<=UINT32_MAX/(2UL*255)) {
        const uint32_t g=(a<<1)*uint8_t(n);
        return g>=(1UL<<30) ? 1UL<<30 : g;
    }
    const uint64_t g=uint64_t(a<<1)*n;
    return g>=(1UL<<30) ? 1UL<<30 : uint32_t(g);
}

// Foreground, after publishing. Future appends cannot block any
// published slot. Start with rest at the end of the newest one.
void MoveQueue::extendLookahead() {
    if (count_<4) return;
    uint8_t right=writeIndex_;
    previousIndex(right);
    uint8_t left=right;
    previousIndex(left);
    // The only new edge is the one into the tail. A second copy can
    // change the tail length even when that edge was already open.
    const PrintLine& tail=slot(right);
    const uint16_t joint=gridLimit(slot(left),tail);
    if (!joint) return;
    uint16_t speed=tail.stepProfile.vMax;
    uint32_t suffix=gridGain(tail);
    // gridGain saturates at 2^30. Mark an additional junction ceiling
    // in the spare bit. On those grid links alone vEnd holds the limit.
    constexpr uint32_t limited=1UL<<31;
    for (uint8_t need=4; ; ++need) {
        PrintLine& a=slot(left);
        uint16_t limit=a.stepProfile.vMax;
        uint16_t edge=speed<limit ? speed : limit;
        if (need!=4) {
            if ((a.flags & FLAG_QUEUE_TASK) || !(a.joinFlags & FLAG_JOIN_GRID)) break;
            const uint32_t stored=a.lookahead.successorGain();
            if (stored&limited) edge=a.stepProfile.vEnd;
            suffix+=stored&~limited;
        } else if (joint<edge) edge=joint;
        const uint32_t ceiling=HAL::U16SquaredToU32(edge);
        const uint32_t exit=suffix<ceiling ? suffix : ceiling;
        if ((a.joinFlags & FLAG_JOIN_GRID) && a.lookahead.gridExit()>=exit) break;
        {
            InterruptProtectedBlock lock;
            // Only Timer1 retires, only this producer appends. Protect
            // the active slot and the already reservable successor.
            if (count_<need) break;
            if (need==4) {
                if (joint<speed && joint<limit) {
                    a.lookahead.setSuccessorGain(suffix|limited);
                    a.stepProfile.vEnd=joint;
                } else a.lookahead.setSuccessorGain(suffix);
            }
            a.lookahead.setGridExit(exit);
            a.joinFlags |= FLAG_JOIN_GRID;
        }
        if (count_<=need) break;
        speed=limit;
        suffix=exit;
        previousIndex(left);
    }
}
