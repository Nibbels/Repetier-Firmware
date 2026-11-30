#pragma once
#include <stdint.h>

namespace MotionAdmission {
// Candidate selector and segment cadence primitives, not yet enabled in firmware. All costs and timing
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
// Two immutable bytes in a prepared segment. Store the number of full
// physical groups, rather than a slot count: ordinary horizon arming
// then needs neither division nor a remainder calculation.
struct PreparedCadence {
    uint8_t physical, groups;
    // Reserved marker for the exact-source/linked one-slot energy
    // candidate. The normal planner still publishes {0,0}; no production
    // policy selects this marker before the joint timing qualification.
    bool distanceCandidate() const { return !physical && groups==1; }
    uint8_t slots() const { return physical*groups; }
    bool enabled() const {
        return physical && groups && physical <= MaxSlots &&
               groups <= MaxSlots && uint16_t(physical)*groups <= MaxSlots;
    }
};

// Only a full, equal-group horizon can become the segment's recurring
// cadence. A phase-tail schedule is not reusable across a new phase.
inline PreparedCadence prepareCadence(const Schedule& schedule) {
    if (!schedule.valid() || !schedule.smaller || schedule.largerCount ||
        !schedule.groups || uint16_t(schedule.smaller)*schedule.groups!=schedule.slots ||
        schedule.slots>MaxSlots)
        return {0,0};
    return {schedule.smaller,schedule.groups};
}

// Timer1-owned cursor for the *active queued* segment. Neither foreground
// replan nor direct/guarded motion may change it. Every completed physical
// slot contributes exactly once, including a rejected suffix or final
// short group. No group advances simply because a compare was armed.
struct CadenceCursor {
    uint8_t small, smallLeft, largeLeft, completed;
    void reset() { small=smallLeft=largeLeft=completed=0; }
    bool active() const { return small != 0; }
    uint8_t armed() const { return smallLeft ? small : largeLeft ? small+1 : 0; }

    // Precondition: valid prepared cadence, nonzero phase distance, no
    // pending publication. Full horizons need only byte stores. The
    // exceptional real phase tail uses bounded 8-bit division.
    // Keep the exceptional tail division and cursor temporaries out of
    // the register-constrained physical pulse executor.
    __attribute__((noinline)) void start(PreparedCadence cadence, uint32_t phaseRemaining) {
        reset();
        if (!cadence.enabled() || !phaseRemaining) return;
        const uint8_t full=cadence.slots();
        if (phaseRemaining>=full) {
            small=cadence.physical;
            smallLeft=cadence.groups;
            return;
        }
        const uint8_t tail=uint8_t(phaseRemaining);
        const uint8_t n=(tail+cadence.physical-1)/cadence.physical;
        small=tail/n;
        largeLeft=tail%n;
        smallLeft=n-largeLeft;
    }

    // Returns the count to publish to the logical ramp/Advance owner.
    // 0 means no publication. A zero-progress retry leaves the entire
    // cursor intact. A nonzero truncated prefix closes this horizon;
    // no stale scheduled slots are subsequently charged as completed.
    // Precondition: actual <= armed().
    __attribute__((noinline)) uint8_t consume(uint8_t actual, bool close=false) {
        const uint8_t expected=armed();
        if (!actual && !close) return 0;
        completed+=actual;
        if (!close && actual==expected && expected) {
            if (smallLeft) --smallLeft; else --largeLeft;
            if (armed()) return 0;
        }
        const uint8_t publish=completed;
        reset();
        return publish;
    }
};
static_assert(sizeof(PreparedCadence)==2, "Prepared cadence must fit two bytes");
static_assert(sizeof(CadenceCursor)==4, "Active cursor must fit four bytes");

} // namespace MotionAdmission
