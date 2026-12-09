#pragma once

// Private capture/replay contract. This is not a shipping job identity or
// a wall-clock proof. X describes the actual prime exit in the ideal trace;
// it never creates another ADC conversion or advances simulated motion.
#include <stdint.h>
#include "../research/task0043/PrimePreset.h"

struct PrimeTraceExit {
    uint64_t ticks=0;
    uint32_t owner=0;
    unsigned published=0;
    bool captured=false,settled=false,skipped=false,printing=false;
    bool blocked=false,homed=false,compensating=false;
};

inline bool completeTraceExit(const PrimeTraceExit& exit, unsigned expectedPublished) {
    return exit.captured && exit.settled && !exit.skipped && exit.printing && !exit.blocked
        && exit.homed && exit.compensating && exit.published==expectedPublished;
}

// Only the already established 16 MHz ideal trace clock is used here.
// Compare full-width capture times before converting to the modular ADC
// time domain; an exit record is not an ADC service boundary.
inline bool traceExitTime(const PrimeTraceExit& exit,uint64_t originTicks,uint64_t lastTicks,
                          uint32_t originMs,uint32_t& now) {
    if(!exit.captured || lastTicks<originTicks || exit.ticks<lastTicks
        || exit.ticks-originTicks>=uint64_t(0x80000000UL)*16000) return false;
    now=originMs+uint32_t((exit.ticks-originTicks)/16000);
    return true;
}

template<class Gauge>
bool traceExitFresh(const Gauge& gauge,const PrimeTraceExit& exit,uint64_t originTicks,
                    uint64_t lastTicks,uint32_t originMs,uint16_t maxGapMs,uint16_t limitDigits) {
    uint32_t now;
    typename Gauge::Sample sample{};
    if(!traceExitTime(exit,originTicks,lastTicks,originMs,now)
        || gauge.latest(now,sample)!=Gauge::Availability::Ready
        || now-sample.readAtMs>maxGapMs) return false;
    const int32_t digits=gauge.correctedDigits(sample);
    return sample.rawDigits>-27768 && sample.rawDigits<27767
        && digits<int32_t(limitDigits) && digits>-int32_t(limitDigits);
}

// This is an offline publication to an actual controller instance, not a
// second production controller. Numerical proposal still uses the real
// collector. The captured owner generation is only a trace premise.
template<class Reference,class Target>
bool publishTracePreset(const Reference& ref,Target& target,const PrimeTraceExit& exit,
                        unsigned expectedPublished,uint32_t owner,bool fresh,bool enabled,
                        uint16_t rate,uint16_t ceiling) {
    if(!enabled || !fresh || !completeTraceExit(exit,expectedPublished) || exit.owner!=owner)
        return false;
    SenseOffsetResearch::PresetProposal p{};
    if(!SenseOffsetResearch::proposePresetAtRate(ref,rate,SenseOffsetResearch::Allowance::AddDigits,500,ceiling,p))
        return false;
    target.setThresholdDigits(p.digits);
    return true;
}
