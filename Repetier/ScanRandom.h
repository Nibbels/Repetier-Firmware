#ifndef SCAN_RANDOM_H
#define SCAN_RANDOM_H

#include <stdint.h>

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
}

#endif
