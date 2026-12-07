// Included by the existing producer replay after its fixture definitions.
// This extra test rasterizes the submitted XY targets on an ideal unclipped
// path. It does NOT run the planner, Timer1 or the ADC. The independent
// reference checks each segment's producer stage, not a second classifier.
struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };
#include "../research/task0043/PrimeStageGeometry.h"
using SenseOffsetResearch::PrimeStageGeometry;
using SenseOffsetResearch::primeXYConsistentLocked;

XYMotion::Steps xyPoint(const Record& r, float sx, float sy) {
    // Same rounding as roundStep for the finite small fixture inputs.
    return {int32_t(std::lround(r.draft.axes[X_AXIS] * sx)),
            int32_t(std::lround(r.draft.axes[Y_AXIS] * sy))};
}

struct StageCounts {
    uint64_t checked = 0, interior = 0, recognized = 0, wrongXOnly = 0;
    unsigned traces = 0, unsupported = 0;
} stageCounts;

void stageGeometryCase(float length, float offset, uint8_t feed, float sx, float sy) {
    const auto path = run(true, length, offset, feed, 20, 5, true, Fault::None, 0);
    const auto plan = PrimeSchedule::plan(length - 30.0f - (NUM_EXTRUDER > 1 ? offset : 0),
                                          feed, 1726, true);
    if (!plan.active()) return;
    assert(path.records.size() == 1 + 5 * 401);
    // Second line begins after record 401. In the actual-source comparison
    // these exact endpoints are available offline. Production must publish
    // a checked projection before the first stage can execute.
    PrimeStageGeometry g{{xyPoint(path.records[401], sx, sy),
                          xyPoint(path.records[401 + plan.low], sx, sy),
                          xyPoint(path.records[401 + plan.low + plan.high], sx, sy),
                          xyPoint(path.records[401 + 2 * plan.low + plan.high], sx, sy)}, INT32_MAX};
    // Compute a conservative fence from the known later reverse line's
    // endpoint. For this fixture its Y is monotone. No future ADC data.
    g.laterReverseY = xyPoint(path.records[1603], sx, sy).y;
    if (!g.valid()) { ++stageCounts.unsupported; return; }
    ++stageCounts.traces;
    XYMotion xy;
    const XYMotion::Steps bias{-13, 17}; // nonzero tool-frame difference
    auto p = xyPoint(path.records[0], sx, sy);
    xy.setNominalSteps(0, p.x); xy.setNominalSteps(1, p.y);
    xy.setMotorSteps(0, p.x + bias.x); xy.setMotorSteps(1, p.y + bias.y);
    for (unsigned i = 1; i < path.records.size(); ++i) {
        const auto target = xyPoint(path.records[i], sx, sy);
        const int32_t dx = target.x - p.x, dy = target.y - p.y;
        const uint32_t ax = uint32_t(dx < 0 ? -dx : dx), ay = uint32_t(dy < 0 ? -dy : dy);
        const uint32_t primary = ax > ay ? ax : ay;
        if (!primary) continue;
        const bool reverse = dx < 0 && path.records[i].draft.axes[E_AXIS] > path.records[i - 1].draft.axes[E_AXIS];
        const Stage expected = i >= 402 && i < 802 ? plan.stage(uint16_t(i - 402)) : Stage::Ordinary;
        int32_t errorX = int32_t(primary >> 1), errorY = errorX;
        for (uint32_t slot = 0; slot < primary; ++slot) {
            // Source-derived queued Bresenham arithmetic; only XY axes.
            if ((errorX -= int32_t(ax)) < 0) {
                errorX += int32_t(primary);
                const int8_t sign = dx < 0 ? -1 : 1;
                xy.recordMotorStep(0, sign); xy.advanceNominal(0, sign);
            }
            if ((errorY -= int32_t(ay)) < 0) {
                errorY += int32_t(primary);
                const int8_t sign = dy < 0 ? -1 : 1;
                xy.recordMotorStep(1, sign); xy.advanceNominal(1, sign);
            }
            assert(primeXYConsistentLocked(xy, bias));
            const auto observed = xy.nominalSnapshot();
            const auto label = g.classify(observed, reverse);
            ++stageCounts.checked;
            if (expected != Stage::Ordinary) ++stageCounts.interior;
            if (label != Stage::Ordinary) {
                assert(label == expected);
                ++stageCounts.recognized;
            }
            // Negative control: X and reverse direction alone mislabel
            // later return passes, even with no clipping or reentry.
            if (expected == Stage::Ordinary && reverse)
                for (uint8_t k = 0; k < 3; ++k)
                    if (observed.x < g.edges[k].x && observed.x > g.edges[k+1].x)
                        ++stageCounts.wrongXOnly;
        }
        p = xy.nominalSnapshot();
        assert(p.x == target.x && p.y == target.y);
    }
}

#include "task0043-prime-frame.inc"

void stageGeometryWitness() {
    stageFrameWitness();
    // Bounds and external validity, including signed extremes.
    const PrimeStageGeometry g{{{100, 40}, {80, 35}, {50, 30}, {30, 25}}, 40};
    assert(g.valid());
    assert(g.classify({90, 38}, true) == Stage::Low);
    assert(g.classify({60, 33}, true) == Stage::High);
    assert(g.classify({40, 28}, true) == Stage::Anchor);
    assert(g.classify({80, 35}, true) == Stage::Ordinary);
    assert(g.classify({60, 33}, false) == Stage::Ordinary);
    assert(g.classify({90, 40}, true) == Stage::Ordinary);
    auto bad = g; bad.edges[1].x = 100;
    assert(!bad.valid() && bad.classify({90, 38}, true) == Stage::Ordinary);
    bad = g; bad.edges[1].y = 41; assert(!bad.valid());
    XYMotion xy;
    assert(primeXYConsistentLocked(xy, {0, 0}));
    xy.requestDirect(0, 1);
    assert(!primeXYConsistentLocked(xy, {0, 0}));
    xy.resetDirect(0);
    xy.advanceNominal(0, -1); xy.recordSkippedStep(0, -1);
    assert(!primeXYConsistentLocked(xy, {0, 0}));
    // A clipped excursion and its repayment can restore equal endpoints.
    assert(xy.repayQueuedOvertravel(0, 1)); xy.advanceNominal(0, 1);
    assert(primeXYConsistentLocked(xy, {0, 0}));
    // Endpoint geometry is not the required continuous invalidation witness.
    xy.setNominalSteps(0, INT32_MIN); xy.setMotorSteps(0, INT32_MAX);
    assert(primeXYConsistentLocked(xy, {-1, 0})); // modulo arithmetic, not domain admission
    for (unsigned i = 0; i < 5; ++i) {
        const float lengths[] = {170, 180, 230, 245, 72.25f};
        const float offsets[] = {33.6f, 33.9f, 0, 0, 11.25f};
        for (uint8_t feed : {5, 15, 50})
            for (float sx : {5.0f, 80.0f, 80.25f, 160.0f})
                for (float sy : {5.0f, 100.5f, 160.0f})
                    stageGeometryCase(lengths[i], offsets[i], feed, sx, sy);
    }
    assert(stageCounts.traces && stageCounts.recognized && stageCounts.wrongXOnly);
    std::printf("Task0043 stage geometry: tools=%d traces=%u unsupported=%u slots=%llu scheduledSlots=%llu recognized=%llu wrongXOnly=%llu PASS\n",
                NUM_EXTRUDER, stageCounts.traces, stageCounts.unsupported,
                static_cast<unsigned long long>(stageCounts.checked),
                static_cast<unsigned long long>(stageCounts.interior),
                static_cast<unsigned long long>(stageCounts.recognized),
                static_cast<unsigned long long>(stageCounts.wrongXOnly));
}
