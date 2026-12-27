// Unit arithmetic on the production class. Synthetic TOP=0 advances one
// mathematical tick. No claim about the feasibility of that ISR period.
#include "ComparePhaseClock.h"
#include <cassert>
#include <cstdint>
#include <cstdio>

static uint64_t checked = 0;
static void check(const ComparePhaseClock& clock, int32_t age, uint16_t minimum) {
    const int64_t difference = int64_t(minimum) - age;
    assert(clock.edgeDeadline(minimum) == difference);
    const uint16_t phase = uint16_t(difference);
    const bool ready = int64_t(age) + phase >= minimum;
    assert(clock.admits(phase, false, minimum) == ready);
    assert(!clock.admits(phase, true, minimum));
    assert(clock.retryAt(phase, true, minimum) == uint32_t(phase) + minimum);
    assert(clock.retryAt(phase, false, minimum) == (ready ? 0u : uint32_t(difference)));
    ++checked;
}

int main() {
    ComparePhaseClock clock;
    const int32_t limit = 0xffffff;
    static_assert(ComparePhaseClock::maxAge == 0xffffffL, "age domain");
    check(clock, limit, 3200);
    for (int32_t age = -65535; age <= limit; ++age) {
        if (age <= 0) clock.afterPhysicalEdge(uint16_t(-age), false);
        else clock.onCompare(0);
        check(clock, age, 1);
        check(clock, age, 3200);
        check(clock, age, 65535);
        check(clock, age, uint16_t((uint32_t(age) % 65535) + 1));
    }
    clock.onCompare(65535);
    check(clock, limit, 65535);
    for (uint32_t x = 1; x <= 65535; ++x) {
        clock.afterPhysicalEdge(uint16_t(x), true);
        clock.onCompare(65535);
        check(clock, -int32_t(x), uint16_t(x));
        clock.onCompare(uint16_t(2*x-1));
        check(clock, int32_t(uint16_t(2*x-1)) + 1 - int32_t(x), uint16_t(x));
    }
    std::printf("SOLO_Z_DEADLINE %llu arithmetic checks\n", (unsigned long long)checked);
}
