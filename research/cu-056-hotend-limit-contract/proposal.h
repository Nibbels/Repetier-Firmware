#pragma once
#include <stdint.h>
// Test-private design, not a production header or hardware qualification.
namespace HotendLimitProposal {
constexpr uint16_t marginC = 5;
constexpr uint16_t targetMaximum(uint16_t cutoffC) {
    return cutoffC > marginC ? uint16_t(cutoffC - marginC) : 0;
}
constexpr uint16_t sharedMaximum(uint16_t a, uint16_t b) {
    return targetMaximum(a < b ? a : b);
}
// With the present converted-sensor validity interval, a credible sample
// strictly above cutoff must be representable. Menu and preheat must have
// a valid active choice. Factory values are checked separately.
constexpr bool validProfile(uint16_t cutoffC, uint16_t minimumC, int32_t plausibleMaxC) {
    return targetMaximum(cutoffC) >= minimumC && int32_t(cutoffC) < plausibleMaxC;
}
}
