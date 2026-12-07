#pragma once

// Research only. The caller must establish the actual integer boundaries
// in the unclipped queued frame, BEFORE execution reaches them.
#include "PrimeSchedule.h"
#include "XYMotion.h"

namespace SenseOffsetResearch {

struct PrimeStageGeometry {
    using Stage = PrimeSchedule::Stage;
    XYMotion::Steps edges[4]; // start, end low, end high, end anchor
    int32_t laterReverseY;    // conservative lower Y bound of later reverse lines

    bool valid() const {
        for (uint8_t i = 0; i < 3; ++i)
            if (edges[i].x <= edges[i + 1].x
                || uint32_t(edges[i].x) - uint32_t(edges[i + 1].x) < 2
                || edges[i].y < edges[i + 1].y)
                return false;
        return true;
    }

    // Only meaningful during the admitted prime transaction and an actual
    // moving, queued negative-X/positive-E path. This is a geometric label,
    // NOT proof of steady speed, uninterrupted motion or delivered material.
    Stage classify(XYMotion::Steps p, bool reverseDeposition) const {
        if (!reverseDeposition || !valid() || p.y >= laterReverseY)
            return Stage::Ordinary;
        for (uint8_t i = 0; i < 3; ++i)
            if (p.x < edges[i].x && p.x > edges[i + 1].x
                && p.y <= edges[i].y && p.y >= edges[i + 1].y)
                return static_cast<Stage>(i + 1);
        return Stage::Ordinary;
    }
};

// Snapshot predicate under the caller's short interrupt lock. Motor and
// nominal coordinates need not have the same origin (e.g. tool offset).
// Compare the preserved difference without signed overflow. First candidate
// excludes any nonzero or pending direct XY displacement.
inline bool primeXYConsistentLocked(const XYMotion& xy, XYMotion::Steps bias) {
    if (xy.hasQueuedOvertravel()) return false;
    for (uint8_t axis = 0; axis < 2; ++axis) {
        const auto& direct = xy.directPosition(axis);
        if (direct.steps() || direct.target()) return false;
        const uint32_t difference = uint32_t(xy.motorStepsLocked(axis))
                                  - uint32_t(xy.nominalStepsLocked(axis));
        if (difference != uint32_t(axis ? bias.y : bias.x)) return false;
    }
    return true;
}

} // namespace SenseOffsetResearch
