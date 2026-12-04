// Timer0A register adapter for the actual E owner source.
// Normal /64 operation with direct OCR, sticky OCF, and independent mask.
// Advance to actual flag visibility one tick after equality, including wrap.
#pragma once
#include <cassert>
#include <cstdint>
#include <algorithm>

namespace TestTimer {
constexpr uint64_t never = UINT64_MAX;
uint64_t now, pendingSince, retainedAt, sample;
uint8_t target, mask;
bool retainOld, eventWinsClear;
unsigned accessDelay = 12, retargets, writes, clearTies;
uint64_t seenWake, enableTime;

uint8_t counter(uint64_t time) { return uint8_t(time / 64); }
uint64_t nextNatural() {
    const uint8_t distance = uint8_t(target - counter(now));
    return (now / 64 + distance + 1) * 64;
}
uint64_t nextFlag() { return std::min(nextNatural(), retainedAt); }

// Return whether a compare flag occurs exactly at the final CPU cycle.
// Repeated hardware matches coalesce while OCF is already latched.
bool advance(uint64_t end) {
    assert(end >= now);
    const uint64_t natural = nextNatural();
    const uint64_t first = std::min(natural, retainedAt);
    if (first <= end && pendingSince == never) pendingSince = first;
    const bool coincident = (natural <= end && (end - natural) % 16384 == 0)
                          || retainedAt == end;
    if (retainedAt <= end) retainedAt = never;
    now = end;
    return coincident;
}
void init(uint64_t time, uint8_t old, bool sticky = false) {
    now = time; target = old; mask = 5;
    retainedAt = sample = enableTime = seenWake = never;
    pendingSince = sticky ? time : never;
    writes = retargets = clearTies = 0;
}
}

struct Counter {
    operator uint8_t() const {
        using namespace TestTimer;
        advance(now + 1);
        sample = now;
        return counter(now);
    }
} TCNT0;

struct Compare {
    operator uint8_t() const {
        TestTimer::advance(TestTimer::now + 1);
        return TestTimer::target;
    }
    Compare& operator=(uint8_t value) {
        using namespace TestTimer;
        advance(now + accessDelay);
        if (target != value && counter(now) == target) {
            ++retargets;
            if (retainOld) retainedAt = (now / 64 + 1) * 64;
        }
        target = value;
        ++writes;
        return *this;
    }
} EXTRUDER_OCR;

struct Flag {
    Flag& operator=(uint8_t bits) {
        using namespace TestTimer;
        assert(bits == _BV(OCF0A));
        const bool coincident = advance(now + 2);
        clearTies += coincident;
        pendingSince = coincident && eventWinsClear ? now : never;
        return *this;
    }
} TIFR0;

struct Mask {
    operator uint8_t() const { return TestTimer::mask; }
    Mask& operator=(uint8_t value) {
        using namespace TestTimer;
        advance(now + 2);
        if ((mask & 2) == 0 && (value & 2) != 0) enableTime = now;
        mask = value;
        return *this;
    }
    Mask& operator&=(unsigned bits) { return *this = uint8_t(TestTimer::mask & bits); }
} EXTRUDER_TIMSK;
