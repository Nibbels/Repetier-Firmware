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

    // Cold publication before any scheduled second-line segment. The caller
    // supplies the last requested AND accepted prefix point, a coherent queued
    // endpoint, and an unclipped projection using the existing planner's
    // coordinate conversion. No future executed points are read.
    // The later reverse fence is a conservative lower Y bound in the same frame.
    // A false result erases the prior geometry; it never changes motion.
    template<class Project>
    bool prepare(PrimeSchedule schedule, XYMotion::Steps queuedStart,
                 float previousX, float startX, float startY,
                 float endX, float endY, bool hasLaterReverse, float laterY,
                 Project project) {
        *this = {};
        const uint32_t highEnd = uint32_t(schedule.low) + schedule.high;
        const uint32_t anchorEnd = highEnd + schedule.low;
        if (!schedule.active() || anchorEnd > PrimeSchedule::segments
            || !(startX > endX) || !(startY >= endY))
            return false;
        PrimeStageGeometry next{};
        if (!project(previousX, startY, next.edges[0])
            || next.edges[0].x != queuedStart.x || next.edges[0].y != queuedStart.y)
            return false;

        // Preserve the actual producer's repeated binary32 addition. index *
        // 0.0025f is NOT generally the same coordinate near a step boundary.
        float progress = 0.0f;
        uint8_t edge = 1;
        for (uint16_t i = 1; i <= anchorEnd; ++i) {
            progress += 0.0025f;
            if (i != schedule.low && i != highEnd && i != anchorEnd) continue;
            if (!project(startX + (endX - startX) * progress,
                         startY + (endY - startY) * progress, next.edges[edge++]))
                return false;
        }
        next.laterReverseY = INT32_MAX;
        if (hasLaterReverse) {
            XYMotion::Steps fence{};
            if (!project(endX, laterY, fence)) return false;
            next.laterReverseY = fence.y;
        }
        if (!next.valid()) return false;
        // An entire stage at or beyond the Y fence cannot produce evidence.
        for (uint8_t i = 1; i < 4; ++i)
            if (next.edges[i].y >= next.laterReverseY) return false;
        *this = next;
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
// Compare the preserved difference without signed overflow. The caller also
// supplies the fixed settled direct origin (e.g. an accepted tool offset).
// Neither a pending move nor a changed settled origin is admissible.
// This is an endpoint check, not a witness of uninterrupted ownership.
inline bool primeXYConsistentLocked(const XYMotion& xy, XYMotion::Steps bias,
                                    XYMotion::Steps directOrigin = {0, 0}) {
    if (xy.hasQueuedOvertravel()) return false;
    for (uint8_t axis = 0; axis < 2; ++axis) {
        const auto& direct = xy.directPosition(axis);
        const int32_t origin = axis ? directOrigin.y : directOrigin.x;
        if (direct.steps() != origin || direct.target() != origin) return false;
        const uint32_t difference = uint32_t(xy.motorStepsLocked(axis))
                                  - uint32_t(xy.nominalStepsLocked(axis));
        if (difference != uint32_t(axis ? bias.y : bias.x)) return false;
    }
    return true;
}

} // namespace SenseOffsetResearch
