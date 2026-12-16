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
    if (count_<3 || Printer::printJob.machineFaulted()) return false;
    // The pair is now internal. Its outer exit is again an open tail.
    a.stepProfile.vEnd=0;
    a.setEndSpeedFixed(false);
    a.flags=FLAG_REPEAT;
    return true;
}

bool MoveQueue::sameGrid(const PrintLine& a, const PrintLine& b) {
    // Equal signed primary steps/s transfer exactly. Keep spatial motor
    // masks unchanged. Fractional positive deposition may toggle E.
    if (a.queueTaskId()!=QueueTask::None || b.queueTaskId()!=QueueTask::None ||
        ((a.flags|b.flags)&(FLAG_WARMUP|FLAG_QUEUE_TASK|FLAG_ABORT_AT_ENDSTOPS|FLAG_BLOCKED)) ||
        !(a.joinFlags & b.joinFlags & FLAG_JOIN_HOST) ||
        !a.isStepProfileReady() || !b.isStepProfileReady() ||
        !a.stepProfile.vEnd || !b.stepProfile.vStart ||
        a.primaryAxis!=b.primaryAxis ||
        ((a.joinFlags^b.joinFlags)&(FLAG_JOIN_EXTRUDING|FLAG_JOIN_RETRACTING)) ||
        bool(a.stepProfile.advanceL)!=bool(b.stepProfile.advanceL)) return false;
    if (a.dir!=b.dir && ((a.dir^b.dir)!=(16<<E_AXIS) ||
        !(a.joinFlags & FLAG_JOIN_EXTRUDING) || a.primaryAxis>Y_AXIS || (a.dir&(16<<Z_AXIS)) ||
        a.stepProfile.advanceL!=b.stepProfile.advanceL)) return false;
    const uint32_t n=a.delta[a.primaryAxis], m=b.delta[b.primaryAxis];
    if (!n || !m || n>65535 || m>65535) return false;
    for (uint8_t i=0; i<4; ++i) {
        if (i==a.primaryAxis || !((a.dir|b.dir) & (16<<i))) continue;
        const uint32_t x=uint32_t(uint16_t(a.delta[i]))*uint16_t(m);
        const uint32_t y=uint32_t(uint16_t(b.delta[i]))*uint16_t(n);
        if (x==y) continue;
        const uint32_t difference=x>y ? x-y : y-x;
        const uint32_t area=uint32_t(uint16_t(n))*uint16_t(m);
        // A shared primary rate makes its jump zero. On XY chords
        // only the other planar component can change. Test it at the
        // highest transferable rate with the full XY rounding reserve.
        // Never extend a varying Z projection or an E-primary corner.
        const float mm=Printer::mmPerStep(i);
        const float pitch=Printer::mmPerStep(a.primaryAxis);
        float budget;
        if (i==E_AXIS) {
            if (mm>pitch) return false;
            // If difference <= area/32 and E pitch <= 1/256 mm,
            // even 65536 steps/s costs at most 8*float(area).
            // Monotonic binary32 rounding preserves this bound since
            // all three power-of-two scalings are exact. A 9 mm/s
            // budget retains more than 8 after the rounding reserve.
            using MotionNumericDomain::bits;
            const float jerk=Extruder::motionJerk();
            if (difference<=(area>>5) && bits(mm)<=bits(1.0f/256) &&
                bits(jerk)>=bits(9.0f) && bits(jerk)<0x7f800000UL) continue;
            budget=jerk-3.0f*mm;
        } else {
            // Equal primary energy across a slope change does not
            // guarantee a smooth pressure target. Retain the checked
            // pair on these edges while there is an Advance gain.
            if (i>Y_AXIS || a.primaryAxis>Y_AXIS || (a.dir&(16<<Z_AXIS)) ||
                a.stepProfile.advanceL) return false;
            budget=Printer::xyJerkLimit()-3.0f*(mm+pitch);
        }
        const uint16_t speed=a.stepProfile.vMax < b.stepProfile.vMax
            ? a.stepProfile.vMax : b.stepProfile.vMax;
        if (!(float(difference)*mm*speed <= budget*float(area))) return false;
    }
    return true;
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
    if (!sameGrid(slot(left),tail)) return;
    uint32_t suffix=gridGain(tail);
    uint16_t speed=tail.stepProfile.vMax;
    for (uint8_t need=4; ; ++need) {
        PrintLine& a=slot(left);
        if (need!=4) {
            if ((a.flags & FLAG_QUEUE_TASK) || !(a.joinFlags & FLAG_JOIN_GRID)) break;
            suffix+=a.lookahead.successorGain();
        }
        const uint16_t limit=a.stepProfile.vMax;
        const uint32_t ceiling=HAL::U16SquaredToU32(speed<limit ? speed : limit);
        const uint32_t exit=suffix<ceiling ? suffix : ceiling;
        if ((a.joinFlags & FLAG_JOIN_GRID) && a.lookahead.gridExit()>=exit) break;
        {
            InterruptProtectedBlock lock;
            // Only Timer1 retires, only this producer appends. Protect
            // the active slot and the already reservable successor.
            if (count_<need) break;
            if (need==4) a.lookahead.setSuccessorGain(suffix);
            a.lookahead.setGridExit(exit);
            a.joinFlags |= FLAG_JOIN_GRID;
        }
        if (count_<=need) break;
        speed=limit;
        suffix=exit;
        previousIndex(left);
    }
}
