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
    const uint32_t span=end>rise?end:rise;
    return {ceiling,end,drop,span/drop+uint32_t(span%drop!=0)};
}

// Given the last admitted boundary and remaining distance AFTER the next
// slot, intersect its one-step reachable interval with both sides of
// the final-exit corridor. No broad multiplication: below the prepared
// horizon, drop*remaining is strictly less than span <= ceiling.
inline uint32_t nextEnergy(const Limits& lim,uint32_t before,
                           uint32_t remainingAfter,uint32_t target) {
    if(!lim.drop || before>lim.ceiling)return invalidEnergy;
    uint32_t low=0,high=lim.ceiling;
    if(remainingAfter<lim.horizon) {
        const uint32_t reach=lim.drop*remainingAfter;
        if(lim.exitEnergy>reach)low=lim.exitEnergy-reach;
        if(reach<lim.ceiling-lim.exitEnergy)high=lim.exitEnergy+reach;
    }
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
template<class Root>
inline StopTailEnergy::Group arm(const Limits& lim,uint32_t before,
    uint16_t beforeRoot,uint32_t remaining,uint32_t target,Root root) {
    if(!remaining)return {before,0,beforeRoot,0};
    const uint32_t end=nextEnergy(lim,before,remaining-1,target);
    if(end==invalidEnergy)return {before,0,beforeRoot,0};
    const uint16_t nextRoot=end==before?beforeRoot:root(end);
    uint16_t denom=uint16_t(beforeRoot+nextRoot);
    // Rest-to-rest single-step triangle. No artificial nonzero speed
    // floor on the published endpoints, even at very low requested rates.
    if(!denom) {
        const uint32_t half=lim.drop/2;
        denom=root(half<lim.ceiling?half:lim.ceiling);
    }
    if(!denom)return {before,0,beforeRoot,0};
    return {end,PreparedDirectProfile::ceilEnergyPeriod(denom),nextRoot,1};
}
} // namespace PreparedQueuedProfile

#endif
