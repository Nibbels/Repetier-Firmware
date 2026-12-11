#pragma once

// Task0043 research only. This is not a shipping E-owner implementation.
#include <stdint.h>

namespace SenseOffsetResearch {

struct DemandInterval {
    uint16_t baseSteps;
    int32_t signedPulses;
    int16_t minimumQ, maximumQ;
};

// Conditional contract: one caller-owned coherent observation window; all
// base/ECMP additions are positive individual steps; lead publications
// change pending and lead together; no discard, reset, owner/tool change
// or loss of physical pulse accounting. The caller must witness this
// context and bound the *true* base integral, not infer either from results.
// A single post-add observation covers both base and lead publications.
class DemandObservation {
public:
    static constexpr int16_t minimumQ = -32767, maximumQ = 16384;
    static constexpr int16_t maximumLead = 16383;
    // B + delta(lead) must have a unique signed 16-bit interpretation.
    static constexpr uint16_t maximumBaseSteps = 16384;

    bool begin(int16_t pending, int16_t lead) {
        // Combined publish/start events close the old window first.
        // An overlapping begin must not silently overwrite its evidence.
        if (state_ == State::Active) {
            invalidate();
            return false;
        }
        state_ = State::Invalid;
        int16_t q;
        if (!balance(pending, lead, q)) return false;
        startPending_ = pending;
        startLead_ = lead;
        added_ = 0;
        low_ = high_ = q;
        state_ = State::Active;
        return true;
    }

    // Called after the actual owner's pending publication, with the same
    // IRQ exclusion as that publication. Do NOT observe the transient
    // state between a lead write and its corresponding pending write.
    void noteAddition(int16_t steps, int16_t pendingAfter, int16_t leadAfter) {
        if (state_ != State::Active) return;
        if (!include(pendingAfter, leadAfter)) {
            invalidate();
            return;
        }
        added_ = uint16_t(added_ + uint16_t(steps));
    }

    void invalidate() { state_ = State::Invalid; }

    // The true base-count bound and uninterrupted context are independent
    // premises. Merely seeing a plausible modulo difference is insufficient.
    // Consumes the window even on failure; leave result unchanged on reject.
    bool finish(int16_t pending, int16_t lead, uint16_t provenBaseBound,
                bool uninterrupted, DemandInterval& result) {
        const bool active = state_ == State::Active;
        state_ = State::Invalid;
        if (!active || !uninterrupted || provenBaseBound > maximumBaseSteps
            || !include(pending, lead)) return false;
        const int32_t added = int32_t(added_) - (added_ >= 32768U ? 65536L : 0L);
        const int32_t base = added - (int32_t(lead) - startLead_);
        if (base < 0 || base > provenBaseBound) return false;
        // Pre-add q <= post-add q <= pre-add q + 1 in the scoped domain.
        // Between adds q is monotone. The upper extreme is exact, while
        // subtracting one from the sampled minimum encloses the lower
        // extreme (at most one extra step). Zero base needs no allowance.
        const int16_t low = base && low_ > minimumQ ? int16_t(low_ - 1) : low_;
        result = {uint16_t(base), added - (int32_t(pending) - startPending_), low, high_};
        return true;
    }

private:
    enum class State : uint8_t { Invalid, Active };
    static bool balance(int16_t pending, int16_t lead, int16_t& q) {
        const int32_t value = int32_t(pending) - lead;
        if (lead < 0 || lead > maximumLead || value < minimumQ || value > maximumQ)
            return false;
        q = int16_t(value);
        return true;
    }
    bool include(int16_t pending, int16_t lead) {
        int16_t q;
        if (!balance(pending, lead, q)) return false;
        if (q < low_) low_ = q;
        if (q > high_) high_ = q;
        return true;
    }

    uint16_t added_ = 0;
    int16_t startPending_ = 0, startLead_ = 0, low_ = 0, high_ = 0;
    State state_ = State::Invalid;
};

} // namespace SenseOffsetResearch
