// Host comparison of one ordinary arm and two stop observations per boundary.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include "PreparedDirectProfile.h"
#include "ExactQueuedPeriod.h"
#include "phase.inc"
#include "clock.inc"

namespace HAL {
uint16_t integerSqrt(int32_t n) {
    assert(n >= 0);
    uint32_t r = uint32_t(std::sqrt(double(n)));
    assert(r*r <= uint32_t(n) && (r+1)*(r+1) > uint32_t(n));
    return uint16_t(r);
}
}

static StepClock stepClocks[1];
struct PrintLine {
    PreparedDirectProfile::Limits directProfile;
    struct { uint16_t vMax, vEnd; } stepProfile;
    int32_t stepsRemaining;
    struct {
        unsigned stopRead, reads;
        const StepClock* original;
        operator char() {
            const auto& c = stepClocks[FOR_DIRECT];
            assert(c.ticks == original->ticks && c.peak == original->peak && c.steps == original->steps);
            return ++reads >= stopRead ? DIRECT_RUNNING_STOPPABLE_STOPPING : DIRECT_RUNNING_STOPPABLE;
        }
    } task;
    #include "stopping.inc"
};
struct StepExecutor { static uint32_t armDirectStep(PrintLine& move); };
#include "arm.inc"

static unsigned profiles, boundaries, brake, refusal, changed;
static void check(uint16_t top, uint16_t exit, uint32_t acceleration, int32_t length, bool panel) {
    const auto lim = PreparedDirectProfile::prepare(top, exit, acceleration, panel);
    const uint64_t drop = std::min<uint64_t>(UINT32_MAX, 2ull*acceleration);
    const uint64_t rise = panel ? std::min<uint64_t>(drop, std::max(8u, 4u*top/3)) : drop;
    assert(lim.valid && lim.rise == rise && lim.drop == drop);
    PrintLine move{lim, {top, exit}, length, {0, 0, nullptr}};
    auto& clock = stepClocks[FOR_DIRECT];
    clock.start(exit);
    clock.ticks = uint32_t(exit)*exit;
    while (move.stepsRemaining > 0) {
        const auto before = clock;
        const uint64_t e = before.ticks, floor = uint32_t(exit)*exit;
        const uint64_t cap = std::min<uint64_t>(uint32_t(top)*top, floor + drop*(move.stepsRemaining-1));
        const auto normal = PreparedDirectProfile::next(lim, e, before.peak, move.stepsRemaining, 1, HAL::integerSqrt);
        assert(normal.steps == 1 && normal.energy == std::min(cap, e+rise));
        const auto need = uint32_t((e-floor + drop-1)/drop);
        assert(e >= floor && need <= uint32_t(move.stepsRemaining));
        StopTailEnergy::Plan plan{before.ticks, uint32_t(floor), lim.drop, need, true};
        const auto stop = StopTailEnergy::next(plan, before.peak, 1, HAL::integerSqrt);
        if (need) {
            assert(before.steps && stop.steps == 1 && stop.energy == e-std::min(drop, e-floor));
            ++brake;
            changed += stop.energy != normal.energy;
        } else {
            assert(!stop.steps && !stop.ticks && stop.energy == e);
            ++refusal;
        }
        // Each read schedule starts at the same completed boundary. Only
        // the ordinary arm advances the model into the next iteration.
        for (unsigned trigger : {1u, 2u, 3u}) {
            clock = before;
            move.task = {trigger, 0, &before};
            const auto& want = trigger == 3 ? normal : stop;
            assert(StepExecutor::armDirectStep(move) == want.ticks);
            assert(move.task.reads == (trigger == 1 ? 1u : 2u));
            assert(clock.ticks == want.energy && clock.peak == want.root && clock.steps == before.steps);
        }
        ++boundaries;
        ++clock.steps;
        --move.stepsRemaining;
    }
    const auto last = clock;
    move.task = {3, 0, &last};
    assert(clock.ticks == lim.exitEnergy && !StepExecutor::armDirectStep(move));
    ++profiles;
}

int main() {
    for (uint16_t top = 1; top <= 31250; ++top) {
        check(top, 0, 228570, 7, true);
        check(top, top/4, 128000, 7, false);
        check(top, top, 1, 2, false);
    }
    for (uint16_t top : {1, 192, 3048, 11520, 15238, 31250})
        for (uint32_t a : {1u, 4u, 25600u, 128000u, 228570u, UINT32_MAX})
            for (int n : {1, 2, 31, 32, 33, 506, 519, 5000}) {
                check(top, 0, a, n, true);
                check(top, 0, a, n, false);
                check(top, top/4, a, n, false);
            }
    assert(profiles == 94614 && boundaries == 1161392 && brake + refusal == boundaries);
    assert(brake == 1035528 && changed == 771101);
    printf("armDirectStep: %u profiles, %u boundaries, %u brake, %u decline, %u different energies\n",
           profiles, boundaries, brake, refusal, changed);
}
