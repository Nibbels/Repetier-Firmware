#include "Trim.h"
#include <cassert>
#include <cstdio>

using namespace partfan;

int main() {
    Profile linear;
    assert(makeLinear(linear, 20, 200, 3, 240));
    linear.kickLevel = 65;
    linear.kickTicks = 300;
    TrimPlan plan{};
    assert(planTrim(linear, 20, 200, plan));
    assert(plan.route == TrimRoute::Unchanged && !plan.checkMinimum && !plan.checkMaximum);
    assert(planTrim(linear, 20, 196, plan));
    assert(plan.route == TrimRoute::Verify && !plan.checkMinimum && plan.checkMaximum);
    assert(plan.candidate.kickLevel == 65 && plan.candidate.kickTicks == 300);
    assert(planTrim(linear, 70, 180, plan));
    assert(plan.checkMinimum && plan.checkMaximum && plan.candidate.kickTicks == 0);
    // The failed edit leaves the previous preview and active source intact.
    assert(!planTrim(linear, 0, 100, plan) && !planTrim(linear, 60, 60, plan));
    assert(!planTrim(linear, 40, 241, plan) && plan.candidate.level[0] == 70);
    assert(valid(linear) && linear.level[0] == 20 && linear.level[4] == 200);
    assert(planTrim(linear, 19, 201, plan));
    assert(plan.route == TrimRoute::Refit && !valid(plan.candidate));
    assert(planTrim(linear, 19, 201, plan, TrimBasis::OperatingEndpoints));
    assert(plan.route == TrimRoute::Relearn && valid(plan.candidate));
    assert(plan.candidate.ceiling == 240 && plan.candidate.divisor == 3);

    const Profile curves[] = {
        {{20, 20, 70, 190, 200}, 240, 1, 0, 0},
        {{20, 90, 90, 200, 200}, 240, 5, 65, 50},
        {{1, 1, 255, 255, 256}, 256, 7, 0, 0},
        {{1, 100, 103, 105, 230}, 256, 1, 0, 0}
    };
    unsigned ranges = 0;
    for (const Profile& p : curves) {
        assert(valid(p));
        for (unsigned lo = p.level[0]; lo < p.level[4]; ++lo) {
            for (unsigned hi = lo + 1; hi <= p.level[4]; ++hi) {
                assert(planTrim(p, lo, hi, plan) && valid(plan.candidate));
                assert(plan.candidate.level[0] == lo && plan.candidate.level[4] == hi);
                assert(plan.checkMinimum == (lo != p.level[0]));
                assert(plan.checkMaximum == (hi != p.level[4]));
                for (uint8_t i = 1; i < 5; ++i)
                    assert(plan.candidate.level[i] >= plan.candidate.level[i-1]);
                ++ranges;
            }
        }
        if (p.level[4] < p.ceiling) {
            assert(planTrim(p, p.level[0], p.level[4]+1, plan, TrimBasis::OperatingEndpoints));
            assert(plan.route == TrimRoute::Refit && !valid(plan.candidate));
        }
    }
    const Profile measured = {{10,20,40,120,240},256,3,0,0};
    assert(planTrim(measured, 20, 120, plan));
    // The two trims hit old anchors S=65/192; the new 50% is at former S=128.5.
    assert(plan.candidate.level[2] == 41);
    assert(measured.level[2] == 40);
    std::printf("PASS: %u nested trim ranges, measured curve reparameterization, independent observations and expansion/refit\n",ranges);
}
