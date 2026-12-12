#pragma once

#include <stdint.h>

// Owns the E pulse writer and the Advance timer's signed step balance.
// Change foreground state with step interrupts masked.
class ExtrusionOutput {
public:
    enum class Inhibit : uint8_t { PrintStop = 1, Emergency = 2, MotorsDisabled = 4, Pressure = 8, SafetyLock = 16 };

    bool advanceEnabled() const { return advanceEnabled_; }

    // The foreground settles motion before changing the lead policy.
    // The physical writer and its cooldown remain the same in both modes.
    void setAdvanceEnabled(bool enabled) { advanceEnabled_ = enabled; }

    // Snapshot while interrupts are excluded. Without Advance the balance
    // contains only admitted nominal/ECMP pulses, never pressure lead.
    bool nominalDebtLocked() const { return !advanceEnabled_ && pendingSteps_ != 0; }

    bool blocked() const { return inhibitMask_ != 0; }

    int16_t inhibit(Inhibit reason) {
        inhibitMask_ |= static_cast<uint8_t>(reason);
        const int16_t discarded = pendingSteps_;
        clearSteps();
        return discarded;
    }

    void allow(Inhibit reason) {
        inhibitMask_ &= ~static_cast<uint8_t>(reason);
    }

    void clearSteps() {
        pendingSteps_ = 0;
        leadSteps_ = 0;
        cancelDrain();
        resetClock();
    }

    int16_t pendingSteps() const { return pendingSteps_; }
    // Caller excludes the Advance writer. Cast before subtraction: the
    // signed nominal balance is wider than either stored component.
    int32_t nominalBalanceLocked() const { return int32_t(pendingSteps_) - leadSteps_; }

    // Admission under the same interrupt lock as the slot transaction.
    // q = pending - lead is invariant under lead publication. Reserve the
    // complete 0..16383 lead range and up to two base/ECMP steps per slot.
    // Timer service moves q toward -lead, so it cannot leave this interval.
    // From reset, q in [-32767,16384] implies pending fits int16_t.
    INLINE bool canAcceptBaseSteps(bool forward, uint8_t count = 2) const {
        if (!advanceEnabled_) return pendingSteps_ == 0;
        const int16_t q = pendingSteps_ - leadSteps_;
        return forward ? q <= 16384 - count : q >= -32767 + count;
    }
    INLINE void addSteps(int16_t steps) {
        const int16_t pending = pendingSteps_ + steps;
        pendingSteps_ = pending;
        armTimer(pending);
    }

    // On release the truncated target can undo one more step than
    // necessary. Keep that fraction until base extrusion can absorb it.
    // Always release an integral target (including zero) exactly.
    // Called with interrupts disabled. Never exceed the old lead.
    void trackLead(uint32_t q) {
        int16_t steps=int16_t(q >> 16);
        if (uint16_t(q) && steps<leadSteps_ && pendingSteps_<=0) ++steps;
        setLeadSteps(steps);
    }

    // Both the old and new lead are in 0..16383; their difference
    // fits signed16. The debt admission invariant reserves this range.
    void setLeadSteps(int16_t steps) {
        const int16_t difference = steps - leadSteps_;
        if (difference) {
            leadSteps_ = steps;
            addSteps(difference);
        }
    }

    // At a handoff the old motion is finished. Release its lead and let the
    // timer emit a final step even if it requires a reversal.
    bool drain() {
        setLeadSteps(0);
        const int16_t pending = pendingSteps_;
        draining_ = pending != 0;
        if (pending)
            armTimer(pending);
        return pending == 0;
    }

    void cancelDrain() { draining_ = false; }

    bool relaxDelayElapsed() const { return !relaxTicks_; }
    void postponeRelaxation() { relaxTicks_ = 70; }

    void onIdleTick() {
        if (relaxTicks_) {
            --relaxTicks_;
        } else if (leadSteps_) {
            setLeadSteps(0);
        }
    }

    // Cold publication under IRQ exclusion; no float math in the ISR.
    void setStepInterval(uint32_t ticks);
    void resetDirection() { direction_ = 0; resetClock(); }
    void serviceTimerCompare();

private:
    INLINE void armTimer(int16_t pending) {
        const uint8_t mask = EXTRUDER_TIMSK;
        if (!(mask & _BV(EXTRUDER_OCIE)))
            startTimer(pending, mask);
    }
    void startTimer(int16_t pending, uint8_t mask);
    static void stopTimer();
    static constexpr uint8_t advanceDirectionDelay = 40;
    void resetClock() {
        uint32_t wait = stepInterval_;
        // A drained balance does not prove that the last DIR write has
        // settled. While the clock is armed or a prior reset left a wait,
        // restart at least the direction delay for a known direction.
        // Unknown direction will be published and aligned before any pulse.
        if (wait < advanceDirectionDelay && direction_ &&
            (cooldownRemaining_ || (EXTRUDER_TIMSK & _BV(EXTRUDER_OCIE))))
            wait = advanceDirectionDelay;
        stopTimer();
        cooldownRemaining_ = wait;
    }
    bool canChangeDirection(int16_t pending) const {
        return !advanceEnabled_ || pending >= 2 || pending <= -2 || draining_;
    }

    volatile int16_t pendingSteps_ = 0;
    volatile int16_t leadSteps_ = 0;
    volatile uint8_t relaxTicks_ = 0;
    uint32_t stepInterval_ = 0;
    uint32_t cooldownRemaining_ = 0;
    int8_t direction_ = 0;
    volatile bool draining_ = false;
    volatile bool advanceEnabled_ = false;
    volatile uint8_t inhibitMask_ = 0;
};

