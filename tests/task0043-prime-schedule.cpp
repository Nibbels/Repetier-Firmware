#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include <limits>
#include <vector>

#include "../research/task0043/PrimeSchedule.h"
using SenseOffsetResearch::PrimeSchedule;
using Stage = PrimeSchedule::Stage;

// Exact StartLine.cpp producer functions extracted into two namespaces.
// These mocks record submitted commands and simulate cancellation at
// service/queue-admission boundaries; they do not execute Timer1 or E.
constexpr uint8_t X_AXIS = 0, Y_AXIS = 1, Z_AXIS = 2, E_AXIS = 3;
constexpr int Processing = 1;
enum class QueueMoveMode { Ordinary };
enum class QueueMoveResult { Rejected, Published, NoMotion };

namespace DigitCompensation {
struct FlowProfile { int16_t minimum, maximum; int8_t e, speed; };
}
namespace RMath {
float min(float a, float b) { return a < b ? a : b; }
}

struct MoveTarget {
    float axes[4]{};
    void setMachineMM(uint8_t axis, float v) { axes[axis] = v; }
};
struct Record {
    MoveTarget draft;
    float feed;
    uint8_t xyMask;
    bool accepted;
};
enum class Fault { None, SkipDuringService, StopDuringService, SkipDuringWait,
                   StopDuringWait, RejectOneMove, NoMotionOneMove };
struct Fixture {
    std::vector<Record> submitted;
    MoveTarget target;
    float length = 245;
    bool conditioned = false;
    bool skip = false, blocked = false;
    Fault fault = Fault::None;
    unsigned faultAt = 0, services = 0, waits = 0, activities = 0;
    bool rejected = false;
    unsigned noMotionResults = 0;
} f;
struct Tool { float offsetMM[2]; } extruder[2]{};

struct Printer {
    struct Job { bool commandsBlocked() const { return f.blocked; } };
    struct Prime { bool skipRequested() const { return f.skip; } };
    struct Idle { void recordActivity(uint32_t) { ++f.activities; } };
    static Job printJob;
    static Prime startLine;
    static Idle inactivity;
    static MoveTarget& moveTarget;
    static float axisLengthMm(uint8_t axis) {
        assert(axis == X_AXIS);
        return f.length;
    }
    static float axisHomingFeedrate(uint8_t axis) { return axis == X_AXIS ? 40 : 35; }
};
Printer::Job Printer::printJob;
Printer::Prime Printer::startLine;
Printer::Idle Printer::inactivity;
MoveTarget& Printer::moveTarget = f.target;

struct Commands {
    static void checkForPeriodicalActions(int state) {
        assert(state == Processing);
        if (++f.services == f.faultAt) {
            if (f.fault == Fault::SkipDuringService) f.skip = true;
            if (f.fault == Fault::StopDuringService) f.blocked = true;
        }
    }
};
struct PrintLine {
    static bool waitForXFreeLines(uint8_t n) {
        assert(n == 1);
        if (++f.waits == f.faultAt) {
            if (f.fault == Fault::SkipDuringWait) f.skip = true;
            if (f.fault == Fault::StopDuringWait) f.blocked = true;
        }
        return !f.blocked;
    }
    static QueueMoveResult prepareQueueMove(MoveTarget draft, QueueMoveMode mode,
                                            bool optimize, float feed, bool wobble,
                                            uint8_t xyMask) {
        assert(mode == QueueMoveMode::Ordinary && optimize && !wobble);
        const bool ok = !(f.fault == Fault::RejectOneMove && f.waits == f.faultAt);
        f.submitted.push_back({draft, feed, xyMask, ok});
        if (!ok) return QueueMoveResult::Rejected;
        f.target = draft;
        return f.fault == Fault::NoMotionOneMove && f.waits == f.faultAt
            ? QueueMoveResult::NoMotion : QueueMoveResult::Published;
    }
};
struct HAL { static uint32_t timeInMilliseconds() { return f.services; } };

// Called at the actual producer's returned admission result, not from
// the independent fixture's submitted-command record. Sticky within
// a research session; no shipping state or change to the producer.
static void task0043ObservePrimeResult(QueueMoveResult result) {
    if (result == QueueMoveResult::Rejected) f.rejected = true;
    else if (result == QueueMoveResult::NoMotion) ++f.noMotionResults;
}

namespace original {
#include "prime-original.inc"
}
namespace scheduled {
#include "prime-scheduled.inc"
}

struct Result {
    std::vector<Record> records;
    MoveTarget finalTarget;
    unsigned services, waits, activities;
    bool skipped, blocked;
    bool rejected;
    unsigned noMotionResults;
};

Result run(bool candidate, float length, float offset, uint8_t feed,
           uint8_t amount, uint8_t lines, bool conditioned, Fault fault, unsigned at) {
    f = Fixture{};
    f.length = length;
    f.target.axes[Z_AXIS] = 9;
    f.conditioned = conditioned;
    f.fault = fault;
    f.faultAt = at;
    extruder[1].offsetMM[X_AXIS] = offset;
    if (candidate)
        scheduled::queueLines({{1500, 4500, -70, -83}, amount, feed, lines, 23.0f});
    else
        original::queueLines({{1500, 4500, -70, -83}, amount, feed, lines, 23.0f});
    return {f.submitted, f.target, f.services, f.waits, f.activities, f.skip, f.blocked,
            f.rejected, f.noMotionResults};
}

void sameTarget(const MoveTarget& a, const MoveTarget& b) {
    for (unsigned i = 0; i < 4; ++i) assert(a.axes[i] == b.axes[i]);
}

struct Totals {
    unsigned cases = 0, scheduledCases = 0, unchangedCases = 0, faultCases = 0;
    unsigned long records = 0, changedFeeds = 0;
    double minimumIdealDwell = std::numeric_limits<double>::infinity();
    double maximumAddedIdealSeconds = 0;
} totals;

void compare(float length, float offset, uint8_t feed, uint8_t amount, uint8_t lines,
             bool conditioned, Fault fault = Fault::None, unsigned at = 0) {
    const auto a = run(false, length, offset, feed, amount, lines, conditioned, fault, at);
    const auto b = run(true, length, offset, feed, amount, lines, conditioned, fault, at);
    assert(a.records.size() == b.records.size());
    assert(a.waits == b.waits && a.services == b.services && a.activities == b.activities);
    assert(a.skipped == b.skipped && a.blocked == b.blocked);
    sameTarget(a.finalTarget, b.finalTarget);
    const float span = length - 30.0f - (NUM_EXTRUDER > 1 ? offset : 0.0f);
    const auto plan = PrimeSchedule::plan(span, feed, 1726, conditioned && lines >= 2);
    unsigned changed = 0;
    double dwell[3]{}, added = 0;
    for (size_t i = 0; i < a.records.size(); ++i) {
        const auto& x = a.records[i];
        const auto& y = b.records[i];
        sameTarget(x.draft, y.draft);
        assert(x.xyMask == y.xyMask && x.accepted == y.accepted);
        assert(y.feed <= x.feed && y.feed > 0);
        // For a complete or prefix-only trace there is one reposition,
        // 400 deposition segments, one Y transition, then the second
        // line's 400 segments. Rejected submissions are still recorded.
        Stage stage = Stage::Ordinary;
        if (i >= 402 && i < 802) stage = plan.stage(uint16_t(i - 402));
        const float expected = stage == Stage::Low || stage == Stage::Anchor
            ? 0.5f * x.feed : x.feed;
        // A skip during queue wait terminates submissions, not just moves.
        assert(y.feed == expected);
        if (x.feed != y.feed) ++changed;
        if (fault == Fault::None && i && stage != Stage::Ordinary) {
            const auto& p = b.records[i - 1].draft;
            const double dx = double(y.draft.axes[X_AXIS]) - p.axes[X_AXIS];
            const double dy = double(y.draft.axes[Y_AXIS]) - p.axes[Y_AXIS];
            const double distance = std::hypot(dx, dy);
            dwell[unsigned(stage) - 1] += distance / y.feed;
            added += distance / y.feed - distance / x.feed;
        }
    }
    if (!conditioned || lines < 2 || !plan.active()) assert(changed == 0);
    if (fault == Fault::None) {
        assert(a.records.size() == 1 + unsigned(lines) * 401);
        if (plan.active()) {
            assert(changed == 2 * unsigned(plan.low));
            for (double t : dwell) {
                assert(t >= 1.726);
                if (t < totals.minimumIdealDwell) totals.minimumIdealDwell = t;
            }
            if (added > totals.maximumAddedIdealSeconds) totals.maximumAddedIdealSeconds = added;
            ++totals.scheduledCases;
        } else ++totals.unchangedCases;
    } else ++totals.faultCases;
    ++totals.cases;
    totals.records += a.records.size();
    totals.changedFeeds += changed;
}


// All 803 calls of an actual two-line producer: independently inject
// one failed admission or one valid zero-step return. Queue results
// are fixture premises; NoMotion does not establish physical deposition.
void admissionWitness() {
    const auto baseline = run(false,170,33.6f,15,20,2,true,Fault::None,0);
    assert(baseline.records.size()==803 && baseline.activities==803);
    unsigned hidden=0;
    for (unsigned at=1; at<=803; ++at) {
        for (auto fault : {Fault::RejectOneMove, Fault::NoMotionOneMove}) {
            const auto v=run(true,170,33.6f,15,20,2,true,fault,at);
            const bool rejected=fault==Fault::RejectOneMove;
            assert(v.records.size()==803 && v.waits==803 && v.services==800);
            assert(!v.skipped && !v.blocked);
            assert(v.rejected==rejected && v.noMotionResults==unsigned(!rejected));
            assert(v.activities==803-unsigned(rejected));
            for (unsigned i=0; i<803; ++i)
                assert(v.records[i].accepted==!(rejected && i+1==at));
            bool finalMatches=true;
            for (unsigned axis=0; axis<4; ++axis)
                finalMatches=finalMatches &&
                    v.finalTarget.axes[axis]==baseline.finalTarget.axes[axis];
            // Independent command geometry: approach alone sets Z;
            // the penultimate command sets final X/E, final one sets Y.
            // Every other rejected absolute target can be overwritten.
            if (rejected) {
                assert(finalMatches==(at>1 && at<802));
                hidden+=finalMatches;
            } else assert(finalMatches);
        }
    }
    assert(hidden==800);
    std::printf("Task0043 producer admission: tools=%d reject=803 noMotion=803 hiddenEndpointReject=800 PASS\n",
                NUM_EXTRUDER);
}

void bounds() {
    assert(!PrimeSchedule::plan(106.4f, 50, 1726, true).active());
    assert(!PrimeSchedule::plan(106.4f, 15, 1726, false).active());
    assert(!PrimeSchedule::plan(0.99f, 15, 1726, true).active());
    assert(!PrimeSchedule::plan(std::numeric_limits<float>::quiet_NaN(), 15, 1726, true).active());
    assert(!PrimeSchedule::plan(std::numeric_limits<float>::infinity(), 15, 1726, true).active());
    assert(!PrimeSchedule::plan(106.4f, 4, 1726, true).active());
    assert(!PrimeSchedule::plan(106.4f, 51, 1726, true).active());
    assert(!PrimeSchedule::plan(106.4f, 15, 0, true).active());
    assert(!PrimeSchedule::plan(106.4f, 15, 3001, true).active());
    for (uint16_t x : {1, 10, 106, 215, 65535})
        for (uint8_t feed = 5; feed <= 50; ++feed)
            for (uint16_t dwell : {1, 251, 876, 1226, 1726, 2226, 3000}) {
                const auto p = PrimeSchedule::plan(float(x), feed, dwell, true);
                if (!p.active()) continue;
                assert(2u * p.low + p.high <= 400);
                assert(uint64_t(p.high) * x * 1000 >= uint64_t(feed) * dwell * 400);
                assert(uint64_t(p.low) * x * 2000 >= uint64_t(feed) * dwell * 400);
            }
}

#include "task0043-prime-stage-geometry.inc"

#include "task0043-prime-projection.inc"

int main() {
    coldProjectionWitness();
    stageGeometryWitness();
    bounds();
    const float lengths[] = {170, 180, 230, 245, 72.25f};
    const float offsets[] = {33.6f, 33.9f, 0, 0, 11.25f};
    for (unsigned g = 0; g < 5; ++g)
        for (uint8_t feed : {5, 15, 50})
            for (uint8_t amount : {10, 20, 30})
                for (uint8_t lines : {1, 2, 5})
                    for (bool conditioned : {false, true})
                        compare(lengths[g], offsets[g], feed, amount, lines, conditioned);
    for (auto fault : {Fault::SkipDuringService, Fault::StopDuringService,
                       Fault::SkipDuringWait, Fault::StopDuringWait, Fault::RejectOneMove})
        for (unsigned at : {1u, 24u, 399u, 400u, 401u, 402u, 403u, 430u, 550u, 801u, 802u})
            compare(170, 33.6f, 15, 20, 2, true, fault, at);
    assert(totals.scheduledCases && totals.unchangedCases && totals.changedFeeds);
    std::printf("Task0043 actual StartLine producer: tools=%d cases=%u scheduled=%u unchanged=%u fault=%u records=%lu changedFeeds=%lu minIdealDwell=%.6f maxAddedIdealSeconds=%.6f PASS\n",
                NUM_EXTRUDER, totals.cases, totals.scheduledCases, totals.unchangedCases,
                totals.faultCases, totals.records, totals.changedFeeds,
                totals.minimumIdealDwell, totals.maximumAddedIdealSeconds);
    admissionWitness();
}
