#pragma once

// Task0043 research only. One foreground reader, externally witnessed
// continuous context; never linked into the shipping image by this test.
#include <stdint.h>

namespace SenseOffsetResearch {

struct PulseSnapshot {
    uint16_t count;
    bool eligible;
    bool invalidated; // sticky events since previous destructive snapshot
};

struct TimedPulseSnapshot {
    uint32_t beforeUs;
    uint32_t afterUs;
    PulseSnapshot pulse;
};

struct PulseInterval {
    uint16_t pulses;
    uint32_t minimumUs;
    uint32_t maximumUs;
};

// Conditional on the qualified /64 Timer0 clock, micros() integrity,
// >=64 CPU clocks between actual rising E edges in uninterrupted context,
// and a session shorter than a full uint32 micros wrap. The two time
// readings bracket the short pulse snapshot; no time arithmetic under
// the pulse-snapshot lock. Max interval is an observation policy, not a
// new motion/ADC limit. Longer intervals produce no estimate.
constexpr uint32_t clockResolutionUs = 4;
constexpr uint32_t maximumSnapshotSpanUs = 100;
constexpr uint32_t maximumIntervalUs = 200000;
static_assert(maximumIntervalUs / clockResolutionUs + 1 < 65536UL,
              "unambiguous unsigned modulo pulse count");

// Coherent timestamp brackets enclose an observation boundary. This
// common check says nothing about pulse direction, motion or material.
struct ApertureDuration {
    uint32_t minimumUs, maximumUs;
};

inline bool enclosingDuration(uint32_t startBefore, uint32_t startAfter,
                             uint32_t endBefore, uint32_t endAfter,
                             ApertureDuration& result) {
    const uint32_t a = startAfter - startBefore;
    const uint32_t b = endAfter - endBefore;
    const uint32_t outer = endAfter - startBefore;
    const uint32_t inner = endBefore - startAfter;
    if (a > maximumSnapshotSpanUs || b > maximumSnapshotSpanUs
        || outer > maximumIntervalUs - clockResolutionUs
        || inner <= clockResolutionUs || inner > outer
        || a + inner + b != outer)
        return false;
    result = {inner - clockResolutionUs, outer + clockResolutionUs};
    return true;
}

inline bool forwardPulseInterval(const TimedPulseSnapshot& start,
                                 const TimedPulseSnapshot& end,
                                 PulseInterval& result) {
    // The start snapshot consumes previous invalidation. The end snapshot
    // must contain every invalidation since start, without another reader.
    if (!start.pulse.eligible || !end.pulse.eligible || end.pulse.invalidated)
        return false;
    ApertureDuration duration{};
    if (!enclosingDuration(start.beforeUs, start.afterUs, end.beforeUs, end.afterUs, duration))
        return false;
    const uint32_t lower = duration.minimumUs;
    const uint32_t upper = duration.maximumUs;
    const uint16_t count = uint16_t(end.pulse.count - start.pulse.count);
    // Allow a boundary pulse; never interpret an impossible difference as
    // a rate. Zero pulses is no positive-extrusion observation.
    if (!count || uint32_t(count) > upper / clockResolutionUs + 1)
        return false;
    result = {count, lower, upper};
    return true;
}

} // namespace SenseOffsetResearch
