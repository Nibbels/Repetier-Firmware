// X44 host check against the two unchanged production headers.
// Compare-phase credits, never wall time. No firmware instrumentation.
#include "ComparePhaseClock.h"
#include "CmpCadence.h"
#include <cassert>
#include <initializer_list>
#include <cstdio>
#include <limits.h>

#ifdef NDEBUG
#error Enable assertions
#endif

static const int32_t idle = CmpCadence::idleTicks;
static const int32_t slow = CmpCadence::slowestTicks;
static const int32_t prepared = 2507;
static_assert(idle == 3001 && slow == 51017, "review the correction profile");
static_assert(ComparePhaseClock::maxAge >= slow, "saturated clock too small");

static int32_t epoch(const ComparePhaseClock& c) {
    return slow - c.edgeDeadline(slow);
}

static void history(uint16_t phase, bool skipped) {
    ComparePhaseClock c;
    c.afterPhysicalEdge(phase, skipped);
    if (skipped) {
        c.onCompare(3000);
        assert(epoch(c) == -int32_t(phase));
    }
    for (int32_t n=1; n<=39; ++n) {
        c.onCompare(3000);
        const int32_t a = n*idle-phase;
        assert(epoch(c) == a);
        assert(c.elapsedLowerBound(0,false) == uint32_t(a < 0 ? 0 : a));
        if (n >= 23) assert(a > prepared);
        if (n == 39) {
            assert(a >= slow);
            assert(c.retryAt(0,false,slow) == 0);
        }
    }
}

int main() {
    // All possible post-edge samples, including one suppressed credit.
    for (unsigned long p=0; p<=UINT16_MAX; ++p) {
        history(uint16_t(p),false);
        history(uint16_t(p),true);
    }
    // Both signs and all cadence states reachable after emitted().
    const int32_t requests[] = {INT32_MIN,-17,-16,-15,-2,-1,1,2,15,16,17,INT32_MAX};
    const uint32_t ages[] = {0,2507,51016,51017,102033,102034,16777215};
    for (int dir : {-1,1}) {
        for (int state=-1; state<=15; ++state) {
            CmpCadence d;
            d.reset();
            if (state>=0) d.emitted(dir,uint8_t(state));
            for (int32_t n : requests) for (uint32_t t : ages) {
                const uint8_t level = d.level(n,t);
                assert(level<=15 && d.ticks(level)<=slow);
                if (n==1 || n==-1) assert(d.ticks(level)==slow);
            }
        }
    }
    // Sharpness in the clock domain. Neither sample is a print witness.
    ComparePhaseClock c;
    c.afterPhysicalEdge(uint16_t(22*idle-prepared),false);
    for (int i=0; i<22; ++i) c.onCompare(3000);
    assert(epoch(c)==prepared);
    c.afterPhysicalEdge(UINT16_MAX,false);
    for (int i=0; i<38; ++i) c.onCompare(3000);
    assert(c.elapsedLowerBound(0,false)==48503 && c.retryAt(0,false,slow)==2514);
    c.afterTopWrite(true);
    c.onCompare(3000);
    assert(epoch(c)==48503);  // 39 calls, only 38 credits
    c.onCompare(3000);
    assert(epoch(c)==51504);
    assert(c.elapsedLowerBound(0,true)==0 && c.retryAt(0,true,slow)>0);
    // Shortened phases and skipped compares do not count as full credits.
    c.afterPhysicalEdge(0,false);
    for (int i=0; i<39; ++i) c.onCompare(999);
    assert(epoch(c)==39000 && c.retryAt(0,false,slow)>0);
    for (int i=0; i<300; ++i) c.onCompare(UINT16_MAX);
    assert(epoch(c)==ComparePhaseClock::maxAge);
    std::puts("65536 phases x 2 skip states, 23 credits > 2507, 39 credits >= 51017");
}
