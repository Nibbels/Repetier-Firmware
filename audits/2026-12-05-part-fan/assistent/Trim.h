#ifndef RFX000_FAN_WIZARD_TRIM_H
#define RFX000_FAN_WIZARD_TRIM_H

#include "PartFanDrive.h"

namespace partfan {

// A plan is an input to the existing observation and trial workflow. Nothing
// here owns the output, publishes a profile or confirms mechanical motion.
enum class TrimRoute : uint8_t { Unchanged, Verify, Relearn, Refit };
enum class TrimBasis : uint8_t { OperatingEndpoints, VoltageOrUnknown };
struct TrimPlan {
    TrimRoute route;
    bool checkMinimum;   // Start from physical rest, then observe steady running.
    bool checkMaximum;   // Show the actual candidate and obtain confirmation.
    Profile candidate;  // Provisional. Empty for Refit: new voltage data required.
};

inline bool linearAnchors(const Profile& profile) {
    for (uint8_t i = 1; i < 4; ++i)
        if (profile.level[i] != interpolate(profile.level[0], profile.level[4],
                                            1, 255, anchor(i))) return false;
    return true;
}

// Position on the old five-anchor curve in S * 256 units. Pick the end of
// an interior plateau at the lower trim, the beginning at the upper trim.
inline uint16_t trimPosition(const Profile& p, uint16_t q, bool lower) {
    for (uint8_t i = 1; i < 5; ++i) {
        if (p.level[i] < q || (lower && p.level[i] == q)) continue;
        const uint16_t x0 = uint16_t(anchor(i - 1)) * 256u;
        const uint16_t width = uint16_t(anchor(i) - anchor(i - 1)) * 256u;
        const uint16_t rise = p.level[i] - p.level[i - 1];
        if (!rise) return x0;
        return x0 + uint32_t(q - p.level[i - 1]) * width / rise;
    }
    return uint16_t(255) * 256u;
}

inline uint16_t trimSample(const Profile& p, uint16_t x) {
    uint8_t i = 1;
    while (x > uint16_t(anchor(i)) * 256u) ++i;
    const uint16_t x0 = uint16_t(anchor(i - 1)) * 256u;
    const uint16_t width = uint16_t(anchor(i) - anchor(i - 1)) * 256u;
    const uint16_t rise = p.level[i] - p.level[i - 1];
    return p.level[i - 1] + (uint32_t(x - x0) * rise + width / 2) / width;
}

inline bool planTrim(const Profile& old, uint16_t lo, uint16_t hi, TrimPlan& out,
                     TrimBasis basis = TrimBasis::VoltageOrUnknown) {
    if (!valid(old) || lo == 0 || lo >= hi || hi > old.ceiling) return false;
    const bool minChanged = lo != old.level[0];
    const bool maxChanged = hi != old.level[4];
    if (!minChanged && !maxChanged) {
        out = {TrimRoute::Unchanged, false, false, old};
        return true;
    }
    const bool expands = lo < old.level[0] || hi > old.level[4];
    const bool linear = linearAnchors(old);
    if (expands && (!linear || basis != TrimBasis::OperatingEndpoints)) {
        // Never invent calibrated voltage anchors outside observed coverage.
        out = {TrimRoute::Refit, minChanged, maxChanged, {}};
        return true;
    }
    Profile next;
    if (!makeLinear(next, lo, hi, old.divisor, old.ceiling)) return false;
    if (!linear) {
        const uint16_t left = minChanged ? trimPosition(old, lo, true) : 256u;
        const uint16_t right = maxChanged ? trimPosition(old, hi, false) : 65280u;
        for (uint8_t i = 1; i < 4; ++i) {
            const uint16_t x = left + (uint32_t(right - left) * (anchor(i) - 1) + 127) / 254;
            const uint16_t q = trimSample(old, x);
            next.level[i] = q < lo ? lo : (q > hi ? hi : q);
        }
    }
    // Reuse a previously qualified boost only if it can still help at the
    // new minimum. Its ceiling stays fixed even if the running top contracts.
    if (old.kickLevel > lo) {
        next.kickLevel = old.kickLevel;
        next.kickTicks = old.kickTicks;
    }
    out = {expands ? TrimRoute::Relearn : TrimRoute::Verify, minChanged, maxChanged, next};
    return true;
}

} // namespace partfan
#endif
