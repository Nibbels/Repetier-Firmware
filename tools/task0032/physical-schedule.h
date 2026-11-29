#pragma once
#include <stdint.h>

namespace MotionAdmission {
// Candidate selector, not yet enabled in firmware. All costs and timing
// limits must be supplied by a reviewed, board-specific workload envelope.
// A zero cost/floor means no qualified entry, not free execution.
constexpr uint8_t MaxSlots = 20;
struct GroupCost {
    uint32_t regularOwn, publicationOwn;
    uint32_t regularMinPeriod, publicationMinPeriod;
};
struct Envelope {
    const GroupCost* groups; // indices 1..maxGroup; index 0 unused
    uint32_t maxCompareTicks;
    uint16_t ownNumerator, ownDenominator; // qualified finite-window share
    uint8_t maxGroup, maxProfileSlots;
};
struct Schedule {
    uint32_t period;
    uint8_t slots, groups, smaller, largerCount;
    uint8_t maxPhysical() const { return smaller + (largerCount != 0); }
    bool valid() const { return slots != 0; }
    // Put the publication on a largest group; distribute extra slots
    // over the other groups by integer cumulative rounding.
    // Requires valid() and i < groups.
    uint8_t groupAt(uint8_t i) const {
        return smaller + uint8_t(((uint16_t(i)+1)*largerCount)/groups
                                  != (uint16_t(i)*largerCount)/groups);
    }
};

// Bounded reference implementation for foreground or table generation,
// not the ISR hotpath. Average own-work share alone is NOT admission:
// each floor must separately include the applicable service/response bound.
inline Schedule select(const Envelope& e, uint32_t requested,
                       uint32_t phaseRemaining) {
    Schedule best{};
    if (!requested || !phaseRemaining || !e.groups || !e.maxCompareTicks ||
        !e.ownNumerator || e.ownNumerator > e.ownDenominator ||
        !e.maxGroup || e.maxGroup > MaxSlots ||
        !e.maxProfileSlots || e.maxProfileSlots > MaxSlots) return best;
    const uint8_t horizon = phaseRemaining < e.maxProfileSlots
        ? uint8_t(phaseRemaining) : e.maxProfileSlots;
    for (uint8_t h=1; h<=horizon; ++h) {
        for (uint8_t count=1; count<=h; ++count) {
            // Intermediate logical publications are exact multiples of
            // the physical group. Only the real phase boundary can split.
            if (h < phaseRemaining && h%count) continue;
            const uint8_t q = h/count, extra = h%count;
            const uint8_t largest = q + (extra != 0);
            if (largest>e.maxGroup) continue;
            const uint8_t largeRegular = extra ? extra-1 : 0;
            const uint8_t smallRegular = count-extra-(extra==0);
            const GroupCost& p = e.groups[largest];
            if (!p.publicationOwn || !p.publicationMinPeriod) continue;
            uint32_t floor = requested > p.publicationMinPeriod
                ? requested : p.publicationMinPeriod;
            uint64_t own = p.publicationOwn;
            if (smallRegular) {
                const GroupCost& c=e.groups[q];
                if (!c.regularOwn || !c.regularMinPeriod) continue;
                if (floor<c.regularMinPeriod) floor=c.regularMinPeriod;
                own+=uint64_t(smallRegular)*c.regularOwn;
            }
            if (largeRegular) {
                if (!p.regularOwn || !p.regularMinPeriod) continue;
                if (floor<p.regularMinPeriod) floor=p.regularMinPeriod;
                own+=uint64_t(largeRegular)*p.regularOwn;
            }
            const uint64_t denominator=uint64_t(h)*e.ownNumerator;
            const uint64_t need=(own*e.ownDenominator+denominator-1)/denominator;
            if (need>e.maxCompareTicks/largest || floor>e.maxCompareTicks/largest)
                continue;
            if (floor<need) floor=uint32_t(need);
            const bool better=!best.valid() || floor<best.period ||
                (floor==best.period && (largest<best.maxPhysical() ||
                 (largest==best.maxPhysical() && h>best.slots)));
            if (better) best={floor,h,count,q,extra};
        }
    }
    return best;
}
} // namespace MotionAdmission
