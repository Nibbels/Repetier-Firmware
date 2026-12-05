#ifndef RF_TASK0032_CMP_CADENCE_H
#define RF_TASK0032_CMP_CADENCE_H

#include <stdint.h>

// Reference policy, not a measured mechanical acceleration limit.
// Former idle cadence: one call per 3001 CPU ticks, wait=mass+1,
// then the next call emitted the pulse. With mass 0..15 this gives
// 6002..51017 ticks. Express the same envelope in elapsed CPU ticks,
// independent of XY speed, packing and the number of skipped callbacks.
// A direction reversal, nominal Z path or settled/limited correction
// resets the ramp. No time credit can cause a burst of catch-up pulses.
class CmpCadence {
public:
    static constexpr uint8_t slow = 15;
    static constexpr uint16_t idleTicks = 3001;
    static constexpr uint16_t fastestTicks = 2U * idleTicks;
    static constexpr uint16_t slowestTicks = (slow + 2U) * idleTicks;
    static constexpr uint32_t idleResetTicks = 2UL * slowestTicks;

    void reset() { state_ = slow; }

    // Before the next physical correction pulse. The pending value is
    // target minus applied, including the prospective pulse. Bound the
    // interval by a backwards distance envelope: reach slow at the final
    // step of an unchanged target, and never accelerate more than one
    // level per actual emitted pulse.
    uint8_t level(int32_t pending, uint32_t elapsed) const {
        const uint8_t current = state_ & slow;
        const uint8_t dir = pending < 0 ? negative : 0;
        // A nonzero pending magnitude cannot require a level above slow.
        // Once slow is selected, the distance envelope cannot change it.
        if (!pending || current == slow || (state_ & negative) != dir || elapsed >= idleResetTicks)
            return slow;
        // Only narrow when the magnitude is known to fit. No signed
        // negation of INT32_MIN and no overflow in the distance envelope.
        if (pending >= -int32_t(slow) && pending <= int32_t(slow)) {
            const uint8_t distance = pending < 0 ? uint8_t(-pending) : uint8_t(pending);
            const uint8_t brake = slow + 1U - distance;
            if (brake > current) return brake;
        }
        return current;
    }

    static uint16_t ticks(uint8_t level) {
        return uint16_t(level + 2U) * idleTicks;
    }

    void emitted(int32_t pending, uint8_t admittedLevel) {
        const uint8_t dir = pending < 0 ? negative : 0;
        // State describes only a future request. No update on a denied
        // pulse; no logical or physical position change here.
        state_ = dir | (admittedLevel ? admittedLevel - 1U : 0U);
    }

private:
    static constexpr uint8_t negative = 0x80;
    uint8_t state_ = slow;
};

#endif
