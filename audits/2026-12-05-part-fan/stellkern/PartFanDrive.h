#ifndef RFX000_RESEARCH_PART_FAN_DRIVE_H
#define RFX000_RESEARCH_PART_FAN_DRIVE_H

#include <stdint.h>

namespace partfan {

// q is the HIGH slot count of a 256-slot frame: zero is off, 256 full.
// A higher drive index extends one contiguous pulse at fixed frequency.
inline bool gate(uint16_t q, uint8_t phase) {
    return phase < q;
}

struct Profile {
    uint16_t level[5]; // Drive indices at S = 1, 65, 128, 192, 255.
    uint16_t ceiling;  // Highest qualified modulation index, not a voltage clamp.
    uint8_t divisor;   // Serviced 256-us ticks per slot; invariant while running.
    uint16_t kickLevel;
    uint16_t kickTicks; // Both kick fields zero: no qualified start boost.
};

// Representation/admission bound for this prototype, not a recommendation for
// a motor. 2000 serviced ticks are nominally 512 ms. Physical time depends on
// timer service; this core neither measures elapsed time nor detects stalls.
constexpr uint16_t maxKickTicks = 2000;

inline bool valid(const Profile& profile) {
    if (profile.divisor < 1 || profile.divisor > 7 ||
        profile.ceiling < 1 || profile.ceiling > 256 ||
        profile.level[0] == 0 || profile.level[0] >= profile.level[4] ||
        profile.level[4] > profile.ceiling) return false;
    for (uint8_t i = 1; i < 5; ++i) {
        if (profile.level[i] < profile.level[i - 1]) return false;
    }
    if (profile.kickTicks == 0) return profile.kickLevel == 0;
    return profile.kickTicks <= maxKickTicks && profile.kickLevel > profile.level[0] &&
           profile.kickLevel <= profile.ceiling;
}

inline uint8_t anchor(uint8_t index) {
    switch (index) {
    case 0: return 1;
    case 1: return 65;
    case 2: return 128;
    case 3: return 192;
    default: return 255;
    }
}

// Valid profile, x0 <= x <= x1. The largest possible numerator is
// 255 * 254 + 127 and fits unsigned 16-bit arithmetic on AVR.
inline uint16_t interpolate(uint16_t q0, uint16_t q1, uint8_t x0, uint8_t x1, uint8_t x) {
    const uint16_t width = static_cast<uint16_t>(x1 - x0);
    const uint16_t numerator = (q1 - q0) * static_cast<uint16_t>(x - x0) + width / 2;
    return q0 + numerator / width;
}

inline uint16_t driveIndex(const Profile& profile, uint8_t s) {
    if (s == 0) return 0;
    uint8_t right = 1;
    while (s > anchor(right)) ++right;
    return interpolate(profile.level[right - 1], profile.level[right],
                       anchor(right - 1), anchor(right), s);
}

// Convenience profile for a two-endpoint calibration. No inferred motor or
// voltage data; interior anchors simply follow rounded linear interpolation.
inline bool makeLinear(Profile& result, uint16_t minimum, uint16_t maximum,
                       uint16_t divisor, uint16_t ceiling) {
    if (minimum == 0 || minimum >= maximum || maximum > ceiling || ceiling > 256 ||
        divisor < 1 || divisor > 7) return false;
    Profile candidate = {{}, ceiling, static_cast<uint8_t>(divisor), 0, 0};
    for (uint8_t i = 0; i < 5; ++i) {
        candidate.level[i] = interpolate(minimum, maximum, 1, 255, anchor(i));
    }
    result = candidate;
    return true;
}

// Single-owner reference. Calls are serialized. A firmware integration must
// provide coherent foreground/ISR publication and its own timing qualification.
// request() prepares the duty outside tick(); no interpolation runs per timer tick.
class Drive {
public:
    const Profile& configuredProfile() const { return profile_; }
    bool idle() const { return !running_ && !demand_ && !stopPending_; }

    bool configure(const Profile& next) {
        if (!idle() || !valid(next)) return false;
        profile_ = next;
        configured_ = true;
        return true;
    }

    bool request(uint8_t s) {
        if (s == 0) { stop(); return true; }
        if (!configured_) return false;
        publish(driveIndex(profile_, s), true);
        return true;
    }

    // Raw electrical-index sweep. Does not arm a boost. While running it
    // keeps the frame phase, or ends an active boost on the next serviced tick.
    // Rejecting an out-of-range value leaves the accepted request intact.
    bool calibrationRequest(uint16_t q) {
        if (q == 0) { stop(); return true; }
        if (!configured_ || q > profile_.ceiling) return false;
        publish(q, false);
        return true;
    }

    // One serviced timer event. Returns the requested logical gate level.
    bool tick() {
        if (stopPending_ || !demand_) {
            running_ = false;
            stopPending_ = false;
            kickRemaining_ = 0;
            endKick_ = false;
            alignFrame();
            return false;
        }
        if (!running_) {
            running_ = true;
            alignFrame();
            if (eligibleForKick_) kickRemaining_ = profile_.kickTicks;
        } else if (endKick_ || (kickRemaining_ && !eligibleForKick_)) {
            // Start the regular OFF interval immediately after the final kick
            // tick. Resolve the latest target here, including changes between
            // that tick and this one. Only full duty continues uninterrupted.
            kickRemaining_ = 0;
            endKick_ = false;
            phase_ = requested_ < 256 ? static_cast<uint8_t>(requested_) : 0;
            slotTicks_ = 0;
        }
        const bool high = gate(kickRemaining_ ? profile_.kickLevel : requested_, phase_);
        if (++slotTicks_ == profile_.divisor) {
            slotTicks_ = 0;
            ++phase_;
        }
        if (kickRemaining_ && --kickRemaining_ == 0) endKick_ = true;
        return high;
    }

private:
    void alignFrame() { phase_ = 0; slotTicks_ = 0; }

    void stop() {
        if (running_ || demand_) stopPending_ = true;
        demand_ = false;
        eligibleForKick_ = false;
    }

    void publish(uint16_t q, bool permitKick) {
        requested_ = q;
        demand_ = true;
        eligibleForKick_ = permitKick && profile_.kickTicks && q < profile_.kickLevel;
    }

    Profile profile_ = {};
    uint16_t requested_ = 0;
    uint16_t kickRemaining_ = 0;
    uint8_t phase_ = 0, slotTicks_ = 0;
    bool configured_ = false, running_ = false, demand_ = false;
    bool stopPending_ = false, eligibleForKick_ = false, endKick_ = false;
};

} // namespace partfan

#endif
