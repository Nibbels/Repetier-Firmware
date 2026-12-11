#pragma once

// Task0043 host-only proposal: schedule a short low/high/low experiment
// within an existing M3912 line. This is a geometric budget, not motion
// admission, a measured dwell guarantee, or a new firmware setting.
#include <stdint.h>

namespace SenseOffsetResearch {

struct PrimeSchedule {
    enum class Stage : uint8_t { Ordinary, Low, High, Anchor };
    static constexpr uint16_t segments = 400;
    uint16_t low;
    uint16_t high;

    static PrimeSchedule plan(float xSpanMm, uint8_t requestedFeed,
                              uint16_t idealDwellMs, bool conditioned) {
        if (!conditioned || !(xSpanMm >= 1.0f && xSpanMm < 65536.0f)
            || requestedFeed < 5 || requestedFeed > 50
            || !idealDwellMs || idealDwellMs > 3000)
            return {0, 0};

        // Use the rounded-down X length, not a possibly longer diagonal.
        // The extra segment in each budget covers the nominal progress
        // grid rounding in the source-derived geometry tests. Physical
        // acceleration, queue and aperture settling still need witnesses.
        const uint32_t denominator = uint32_t(uint16_t(xSpanMm)) * 1000UL;
        const uint32_t numerator = uint32_t(requestedFeed) * idealDwellMs * segments;
        const uint32_t highCount = (numerator + denominator - 1) / denominator + 1;
        const uint32_t lowCount = (highCount + 1) / 2 + 1;
        if (2 * lowCount + highCount > segments)
            return {0, 0};
        return {uint16_t(lowCount), uint16_t(highCount)};
    }

    bool active() const { return low && high; }
    Stage stage(uint16_t segment) const {
        if (!active()) return Stage::Ordinary;
        if (segment < low) return Stage::Low;
        if (segment < low + high) return Stage::High;
        if (segment < 2 * low + high) return Stage::Anchor;
        return Stage::Ordinary;
    }

    float feed(uint16_t segment, uint8_t ordinaryFeed) const {
        const auto phase = stage(segment);
        return (phase == Stage::Low || phase == Stage::Anchor)
            ? 0.5f * ordinaryFeed : float(ordinaryFeed);
    }
};

} // namespace SenseOffsetResearch
