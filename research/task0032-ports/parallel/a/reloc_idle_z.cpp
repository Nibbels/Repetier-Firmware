// Host boundary checks on the archived X44 timing headers, no peripherals.
#include "CmpCadence.h"
#include "ComparePhaseClock.h"
#include "CompareDeadline.h"
#include <cassert>
#include <cstdint>
#include <initializer_list>

static_assert(CmpCadence::slowestTicks==51017,"idle ceiling");
static_assert(CmpCadence::idleResetTicks==102034,"ramp reset");
static_assert(ComparePhaseClock::maxAge>CmpCadence::slowestTicks,"age capacity");

int main() {
    // All the levels and both directions, including changes and braking.
    for (int dir=-1;dir<=1;dir+=2) {
        CmpCadence c;
        for (int i=0;i<32;++i) {
            for (int n=-17;n<=17;++n) {
                for (uint32_t t : {0u,51016u,51017u,102033u,102034u,0xffffffu}) {
                    auto level=c.level(n,t);
                    assert(level<=15 && CmpCadence::ticks(level)<=51017);
                }
            }
            c.emitted(dir*64,c.level(dir*64,0));
        }
    }
    // A prior edge may have left age -65535 and an ambiguous old match.
    // Skip the first credit. At 65535 + 51016 a last step may still wait.
    ComparePhaseClock clock;
    clock.afterPhysicalEdge(65535,true);
    clock.onCompare(3000);
    clock.onCompare(42660);
    clock.onCompare(42660);
    assert(clock.elapsedLowerBound(31229,false)==51016);
    assert(clock.elapsedLowerBound(31230,false)==51017);
    assert(!clock.elapsedLowerBound(31230,true));
    for (uint32_t top=0;top<3001;++top) {
        // Test the biggest nominal wait, reduced continuations, clamping,
        // zero correction, a short correction and the upper range.
        for (uint32_t cut : {0u,1u,3000u,51017u,116552u}) {
            auto first=CompareDeadline::firstTop(top,cut);
            assert(first<=top);
            for (uint32_t phase : {0u,128u,3000u,42500u}) {
                uint16_t actual=first<phase+128 ? uint16_t(phase+128):first;
                assert(uint32_t(actual)+1<=42661);
                assert(CompareDeadline::remaining(top,actual,false)<=3000);
                assert(CompareDeadline::remaining(top,actual,true)==top+1);
            }
        }
    }
    // At a clean epoch containing the last pulse, the first subsequent
    // compare already covers the physical sample, even at the last phase.
    for (uint32_t phase=0;phase<=42660;++phase) {
        ComparePhaseClock p;
        p.afterPhysicalEdge(uint16_t(phase),false);
        p.onCompare(42660);
        assert(p.elapsedLowerBound(0,false)==42661-phase);
    }
}
