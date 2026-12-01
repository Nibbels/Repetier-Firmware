#ifndef RF_PREPARED_QUEUED_PROFILE_H
#define RF_PREPARED_QUEUED_PROFILE_H

#include "PreparedDirectProfile.h"

// Single-primary-slot distance-domain candidate. This arithmetic is
// independent of the interrupt admission policy. Never arm it for a
// cancelled/inhibited path and never consume a rejected or retried slot.
namespace PreparedQueuedProfile {
constexpr uint32_t invalidEnergy=UINT32_MAX;
struct Limits {
    uint32_t ceiling, exitEnergy, drop, horizon;
};
template<bool FixedExit=true>
inline Limits prepare(uint16_t maximum,uint16_t exit,uint32_t acceleration) {
    // The existing 16-bit exact period kernel needs the sum of two roots
    // to fit. This is a representational ceiling, not a CPU speed proof.
    if(!maximum || maximum>31250 || exit>maximum ||
       acceleration<1 || acceleration>=1024000000UL)
        return {0,0,0,0};
    const uint32_t ceiling=uint32_t(maximum)*maximum;
    const uint32_t end=uint32_t(exit)*exit;
    const uint32_t drop=acceleration<<1;
    const uint32_t rise=ceiling-end;
    const uint32_t span=FixedExit && end>rise?end:rise;
    return {ceiling,end,drop,span/drop+uint32_t(span%drop!=0)};
}

// Flexible-exit scalar kernel. Once the upper stopping envelope is
// prepared, the reachable interval is the previous boundary +/- drop,
// intersected with [0, cap]. No addition can exceed cap or underflow.
inline uint32_t boundedReducedEnergy(uint32_t before,uint32_t drop,
                                     uint32_t cap,uint32_t target) {
    if(target>cap)target=cap;
    if(target>=before) {
        const uint32_t diff=target-before;
        return diff<=drop?target:before+drop;
    }
    const uint32_t diff=before-target;
    const uint32_t end=diff<=drop?target:before-drop;
    return end<=cap?end:invalidEnergy;
}

// Given the last admitted boundary and remaining distance AFTER the next
// slot, intersect its one-step reachable interval with both sides of
// the final-exit corridor. No broad multiplication: below the prepared
// horizon, drop*remaining is strictly less than span <= ceiling.
template<bool FixedExit=true>
inline uint32_t nextEnergy(const Limits& lim,uint32_t before,
                           uint32_t remainingAfter,uint32_t target) {
    if(!lim.drop || before>lim.ceiling)return invalidEnergy;
    uint32_t low=0,high=lim.ceiling;
    if(remainingAfter<lim.horizon) {
        const uint32_t reach=lim.drop*remainingAfter;
        if(FixedExit && lim.exitEnergy>reach)low=lim.exitEnergy-reach;
        if(reach<lim.ceiling-lim.exitEnergy)high=lim.exitEnergy+reach;
    }
    if(!FixedExit)return boundedReducedEnergy(before,lim.drop,high,target);
    const uint32_t reachableLow=before>lim.drop?before-lim.drop:0;
    const uint32_t reachableHigh=lim.ceiling-before<=lim.drop?
        lim.ceiling:before+lim.drop;
    if(low<reachableLow)low=reachableLow;
    if(high>reachableHigh)high=reachableHigh;
    if(low>high)return invalidEnergy;
    return target<low?low:target>high?high:target;
}

// Root must return the exact floor square root. Caller owns the current
// armed boundary and may publish this result only for one admitted slot.
// Retry leaves energy/root/remaining unchanged. This computes a nominal
// period, not a bound on actual edge timing under preemption.
template<bool FixedExit=true,class Root>
inline StopTailEnergy::Group arm(const Limits& lim,uint32_t before,
    uint16_t beforeRoot,uint32_t remaining,uint32_t target,Root root,
    uint32_t restFloor=0) {
    if(!remaining)return {before,0,beforeRoot,0};
    const uint32_t end=nextEnergy<FixedExit>(lim,before,remaining-1,target);
    if(end==invalidEnergy)return {before,0,beforeRoot,0};
    const uint16_t nextRoot=end==before?beforeRoot:root(end);
    uint16_t denom=uint16_t(beforeRoot+nextRoot);
    // Rest-to-rest single-step triangle. No artificial nonzero speed
    // floor on the published endpoints, even at very low requested rates.
    const bool rest=!denom;
    if(rest) {
        const uint32_t half=lim.drop/2;
        denom=root(half<lim.ceiling?half:lim.ceiling);
    }
    if(!denom)return {before,0,beforeRoot,0};
    const uint32_t ticks=PreparedDirectProfile::ceilEnergyPeriod(denom);
    // A rest-to-rest slot may use a longer dwell to respect a reduced
    // sub-unit step-rate request. Never lengthen an advancing ramp in
    // this way: it would claim boundary energy not represented by time.
    return {end,rest && restFloor>ticks?restFloor:ticks,nextRoot,1};
}
// Flexible terminal interval [0, nominal exit energy]. A reduction
// request must never be overridden merely to recover a nominal exit
// from below. The next segment inherits a common reduced join fraction.
// These helpers are integer-only and should execute at activation or a
// changed regulator publication, not once per physical pulse.
inline uint16_t continuationRate(uint16_t nextNominal,
                                uint16_t previousNominal,uint16_t previousActual) {
    if(!previousActual || !previousNominal)return 0;
    if(previousActual>=previousNominal)return nextNominal;
    return uint16_t(uint32_t(nextNominal)*previousActual/previousNominal);
}
inline uint32_t targetEnergy(uint16_t nominalMaximum,uint16_t intervalScale) {
    // Scale is zero or an admitted Q10 value in [1024,20480].
    const uint16_t rate=intervalScale
        ? uint16_t((uint32_t(nominalMaximum)*1024U)/intervalScale)
        : nominalMaximum;
    return uint32_t(rate)*rate;
}
// Exact conservative rest-triangle duration at the requested cap,
// including a fractional rate below one step/s. Since 2*F_CPU/1024
// is exactly 31250 at 16MHz, the largest numerator is 640000000.
// Compute only on a rest-to-rest arm or cache at a changed publication.
// A slow request is not a request to inject an extra physical pulse.
inline uint32_t reductionRestFloor(uint16_t nominalMaximum,uint16_t intervalScale) {
    if(!nominalMaximum)return 0;
    const uint32_t numerator=31250UL*(intervalScale?intervalScale:1024U);
    return numerator/nominalMaximum+uint32_t(numerator%nominalMaximum!=0);
}
} // namespace PreparedQueuedProfile

#endif
