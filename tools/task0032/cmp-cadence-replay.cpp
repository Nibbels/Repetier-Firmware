#include "cmp-cadence.h"
#include <cassert>
#include <cstdint>
#include <iostream>

namespace {
uint32_t random32(uint32_t& x) {
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    return x;
}

// Independent absolute-time reference with service callbacks at deliberately
// different, often irregular, spacings. The cadence must not consume
// credit or change on an unsuccessful callback.
struct Axis {
    CmpCadence cadence;
    int32_t target = 0, applied = 0, nominal = 0, motor = 0;
    uint64_t now = 0, last = 0;
    bool hadPulse = false;
    unsigned pulses = 0, deferred = 0;
    uint8_t lastLevel = CmpCadence::slow;
    int8_t lastDirection = 0;

    uint32_t age() const {
        if (!hadPulse || now - last > 0xffffffUL)
            return 0xffffffUL;
        return uint32_t(now - last);
    }

    bool service(uint32_t ticks, bool limited = false) {
        now += ticks;
        const int32_t pending = target - applied;
        if (!pending) {
            cadence.reset();
            return false;
        }
        const int8_t dir = pending < 0 ? -1 : 1;
        const uint32_t elapsed = age();
        const uint8_t level = cadence.level(pending, elapsed);
        assert(level <= CmpCadence::slow);
        const uint16_t interval = CmpCadence::ticks(level);
        assert(interval >= CmpCadence::fastestTicks && interval <= CmpCadence::slowestTicks);
        if (dir != lastDirection || elapsed >= CmpCadence::idleResetTicks)
            assert(level == CmpCadence::slow);
        if (pending == 1 || pending == -1)
            assert(level == CmpCadence::slow);
        if (hadPulse && dir == lastDirection && elapsed < CmpCadence::idleResetTicks)
            assert(level + 1U >= lastLevel);
        if (elapsed < interval) {
            ++deferred;
            assert(cadence.level(pending, elapsed) == level);
            return false;
        }
        if (limited) {
            cadence.reset();
            lastDirection = 0;
            lastLevel = CmpCadence::slow;
            return false;
        }
        assert(!hadPulse || now - last >= interval);
        cadence.emitted(pending, level);
        applied += dir;
        motor += dir;
        assert(motor == nominal + applied);
        assert(dir > 0 ? applied <= target : applied >= target);
        hadPulse = true;
        last = now;
        lastDirection = dir;
        lastLevel = level;
        ++pulses;
        return true;
    }

    // Nominal Z steps and opposing corrections share the physical owner.
    // This is a geometry reference, not a substitute for the actual-source
    // ZMotion and linked electrical replays.
    void nominalStep(int8_t dir) {
        cadence.reset();
        lastDirection = 0;
        lastLevel = CmpCadence::slow;
        nominal += dir;
        const int32_t pending = target - applied;
        if (pending && (pending > 0) != (dir > 0))
            applied -= dir;
        else {
            now += CmpCadence::slowestTicks;
            motor += dir;
            hadPulse = true;
            last = now;
        }
        assert(motor == nominal + applied);
    }
};
}

int main() {
    static_assert(sizeof(CmpCadence) == 1, "one byte, replacing two legacy bytes");
    static_assert(CmpCadence::slowestTicks == 51017 && CmpCadence::fastestTicks == 6002, "legacy idle envelope");
    uint64_t pulses = 0, deferrals = 0, profiles = 0;
    // On a fixed target, a ramp begins/ends at level 15, with no sudden
    // change of more than one level between emitted pulses. Test ideal
    // deadline service as well as very fast and irregular callback rates.
    for (int32_t distance = -256; distance <= 256; ++distance) {
        if (!distance) continue;
        for (unsigned mode=0; mode<6; ++mode) {
            Axis z; z.target = distance;
            uint32_t rng = 0x9e3779b9U ^ uint32_t(distance) ^ mode;
            unsigned iterations = 0;
            uint8_t previous = CmpCadence::slow;
            while (z.applied != z.target) {
                assert(++iterations < 200000);
                uint32_t dt = mode == 0 ? 3001 : mode == 1 ? 512 :
                    mode == 2 ? 6002 : mode == 3 ? 12004 :
                    mode == 4 ? 1 + random32(rng)%16000 : 1 + random32(rng)%30000;
                if (z.service(dt)) {
                    assert(z.lastLevel <= previous+1U && z.lastLevel+1U >= previous);
                    previous = z.lastLevel;
                }
            }
            assert(z.lastLevel == CmpCadence::slow);
            assert(z.pulses == uint32_t(distance < 0 ? -distance : distance));
            for (unsigned j=0; j<20; ++j) assert(!z.service(3001));
            pulses += z.pulses; deferrals += z.deferred; ++profiles;
        }
    }

    // Explicit reversal after acceleration, deferred callbacks, then
    // return to rest; changing target must never induce a burst.
    for (int8_t dir : {int8_t(-1), int8_t(1)}) {
        Axis z; z.target = dir*100;
        while (z.pulses < 40) z.service(3001);
        assert(z.lastLevel == 0);
        z.target = z.applied - dir*80;
        assert(z.cadence.level(z.target-z.applied, z.age()) == CmpCadence::slow);
        while (z.applied != z.target) z.service(3001);
        assert(z.lastLevel == CmpCadence::slow);
        const int32_t oldNominal = z.nominal;
        for (unsigned j=0;j<20;++j) z.nominalStep(dir);
        for (unsigned j=0;j<20;++j) z.nominalStep(-dir);
        assert(z.nominal == oldNominal);
        pulses += z.pulses; deferrals += z.deferred; ++profiles;
    }

    for (uint32_t seed=1;seed<=32;++seed) {
        Axis z; uint32_t rng=seed*0x85ebca6bU;
        for(unsigned i=0;i<100000;++i) {
            const uint32_t event=random32(rng);
            if ((event & 255U)==0) z.target = int32_t(random32(rng)%2001)-1000;
            else if ((event & 255U)==1) z.nominalStep((event & 256U)?1:-1);
            else z.service(1+random32(rng)%30000, (event & 511U)==2);
        }
        z.target=0;
        while (z.applied) z.service(3001);
        assert(z.motor==z.nominal);
        pulses+=z.pulses;deferrals+=z.deferred;++profiles;
    }

    // Large pending magnitudes need not be negated/narrowed.
    CmpCadence c;
    assert(c.level(INT32_MIN, 0) == CmpCadence::slow);
    assert(c.level(INT32_MAX, 0) == CmpCadence::slow);
    std::cout << "CMP cadence " << profiles << " profiles, " << pulses
              << " physical correction pulses, " << deferrals
              << " deferred callbacks, 3200000 dynamic events; no early pulse or ledger mismatch\n";
}
