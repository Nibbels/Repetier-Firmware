#pragma once

// Research diagnostic only. This is not a DMS admission or material model.
#include "DemandObservation.h"
#include "PrimeAperture.h"

namespace SenseOffsetResearch {

struct DemandRateEvidence {
    DemandInterval motion;
    ApertureDuration duration;
    uint16_t qSpan;
    bool baseInBand, signedInBand;
};

// Called outside owner lock on an already closed, coherent observation.
// This helper cannot witness continuity, actual timing or a true count
// bound. Those independent premises are required before finish succeeds.
// In particular, both rate predicates concern the whole observation
// bracket, not each subinterval or the ADC's unknown physical weighting.
inline bool describeDemandWindow(DemandObservation& captured, int16_t pending,
                                 int16_t lead, uint16_t provenBaseBound,
                                 bool continuous, uint32_t startBefore,
                                 uint32_t startAfter, uint32_t endBefore,
                                 uint32_t endAfter, const RateBand& band,
                                 DemandRateEvidence& result) {
    DemandInterval motion{};
    // Consume on all exits, even if the timestamps are malformed.
    if (!captured.finish(pending, lead, provenBaseBound, continuous, motion))
        return false;
    ApertureDuration duration{};
    if (!enclosingDuration(startBefore, startAfter, endBefore, endAfter, duration))
        return false;
    const uint16_t span = uint16_t(int32_t(motion.maximumQ) - motion.minimumQ);
    // The existing time-bound check is a physical-edge premise. For a
    // signed net count, its magnitude cannot exceed the total edge bound.
    const int32_t edgeBound = int32_t(duration.maximumUs / clockResolutionUs + 1U);
    if (motion.signedPulses < -edgeBound || motion.signedPulses > edgeBound)
        return false;
    const bool base = rateInBand({motion.baseSteps, duration.minimumUs, duration.maximumUs}, band);
    const bool net = motion.signedPulses > 0 && rateInBand(
        {uint16_t(motion.signedPulses), duration.minimumUs, duration.maximumUs}, band);
    result = {motion, duration, span, base, net};
    return true;
}

} // namespace SenseOffsetResearch
