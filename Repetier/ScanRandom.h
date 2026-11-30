#ifndef SCAN_RANDOM_H
#define SCAN_RANDOM_H

#include <stdint.h>
#include <float.h>

// Scan-point wear spreading ONLY. This is a deterministic clock-derived
// mapping, not a PRNG, not statistically independent over time, and NOT
// cryptographically secure. Do not use it for security, identifiers,
// safety decisions or general-purpose randomness. Repeated timing can
// repeat positions. No seed, persistent state or libc random() required.
namespace ScanPointSpread {
struct Sample {
    uint8_t x;
    uint8_t y;
};

// Compact the even bits of a 16-bit word into one byte.
inline uint8_t evenBits(uint16_t bits) {
    bits &= 0x5555u;
    bits = (bits | (bits >> 1)) & 0x3333u;
    bits = (bits | (bits >> 2)) & 0x0f0fu;
    return uint8_t(bits | (bits >> 4));
}

inline Sample fromMillis(uint32_t uptimeMs) {
    // Fold the high word so the same low word at different elapsed
    // minutes does not necessarily produce the same displacement.
    const uint16_t bits = uint16_t(uptimeMs) ^ uint16_t(uptimeMs >> 16);
    return {evenBits(bits), evenBits(bits >> 1)};
}

// Only signed millimetre offsets and byte-sized matrix indices are
// supported (0..255 span). Scaling by multiply-high avoids division;
// all values in a nonempty interval are reachable.
inline int16_t inRange(uint8_t sample, int16_t first, int16_t end) {
    if (end <= first) return first;
    const uint8_t span = uint8_t(end - first);
    return first + int16_t((uint16_t(sample) * span) >> 8);
}
 
// Geometry settings can represent lengths beyond the signed 16-bit
// matrix header format (notably Y retrofits). Clip the usable upper
// bound before narrowing, never wrap a valid length into a negative
// or unrelated coordinate. Invalid lengths admit no support.
inline int16_t safeUpperMm(float length, int16_t margin) {
    if (!(length >= 0.0f && length <= FLT_MAX) || margin < 0)
        return -1;
    const float upper = length - float(margin);
    if (upper < 0.0f) return -1;
    if (upper >= float(INT16_MAX)) return INT16_MAX;
    return int16_t(upper);
}

// Matrix headers are the authoritative coordinates, not the current default
// stride. Caller excludes potentially copied boundary headers and supplies
// the current mechanically permissible interval. Do not select a point if
// no valid measured interior exists. All distances below are in integer mm.
struct Neighborhood {
    uint8_t anchor;
    int16_t position;
    bool valid;
};

template<class Coordinate>
Neighborhood nearSupport(uint8_t sample, uint8_t requested, uint8_t last,
                         int16_t safeMin, int16_t safeMax, Coordinate coordinate) {
    constexpr int16_t jitter = 2;
    constexpr int16_t maxGap = 40 - 2*jitter;
    uint8_t first = 0, end = 0;
    int16_t previous = -1;
    for (uint16_t i = 1; i <= last; ++i) {
        const int16_t mm = coordinate(uint8_t(i));
        // A corrupt or unordered header must not define a probe region.
        if (mm < 0 || (i > 1 && mm <= previous))
            return {0, 0, false};
        previous = mm;
        // Prepared matrices always have outer boundary headers. The
        // persisted format cannot tell whether those were measured or
        // copied, even if the configured axis length has since changed.
        if (i > 1 && i < last && mm >= safeMin && mm <= safeMax) {
            if (!first) first = uint8_t(i);
            end = uint8_t(i);
        }
    }
    if (!first) return {0, 0, false};

    const uint8_t anchor = requested < first ? first : requested > end ? end : requested;
    uint8_t a = anchor, b = anchor;
    const int16_t center = coordinate(anchor);
    // Prefer the next real support; at the far edge or across an unusually
    // large gap use the previous support instead. At most 40 mm envelope.
    if (anchor < end && int32_t(coordinate(anchor+1)) - center <= maxGap)
        b = anchor+1;
    else if (anchor > first && int32_t(center) - coordinate(anchor-1) <= maxGap)
        a = anchor-1;

    const int16_t lower = coordinate(first), upper = coordinate(end);
    const int16_t ca = coordinate(a), cb = coordinate(b);
    // Stay inside the measured hull as well as the current travel margins.
    // Count only allowed offsets, avoiding repeated/clamped endpoint bins.
    const int16_t loA = ca-lower < jitter ? lower : ca-jitter;
    const int16_t hiA = upper-ca < jitter ? upper : ca+jitter;
    const int16_t loB = cb-lower < jitter ? lower : cb-jitter;
    const int16_t hiB = upper-cb < jitter ? upper : cb+jitter;
    const uint8_t countA = uint8_t(hiA-loA+1);
    // If the tiny neighborhoods overlap, count their union only once.
    const int16_t secondStart = loB <= hiA ? hiA+1 : loB;
    const uint8_t countB = a == b || secondStart > hiB ? 0 : uint8_t(hiB-secondStart+1);
    const int16_t bin = inRange(sample, 0, countA+countB);
    return {anchor, int16_t(bin < countA ? loA+bin : secondStart+bin-countA), true};
}
}

#endif
