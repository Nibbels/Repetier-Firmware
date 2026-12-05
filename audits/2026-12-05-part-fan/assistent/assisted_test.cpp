#include "AssistedSetup.h"

#include <cassert>
#include <cstdio>

namespace {
using namespace partfan;
using Step = AssistedSetup::Step;
using Result = AssistedSetup::Result;
using Answer = UpperComparison::Answer;

// Driven continuously at one 256-us Timer0 tick and one foreground poll per ms.
// A real user supplies all observations. The tests script their responses.
struct Rig {
    AssistedSetup wizard;
    uint32_t now = 0, lastEdge = 0;
    unsigned microseconds = 0, gateTicks = 0, onTicks = 0;
    KeyLevel key = KeyLevel::Ok;

    void advance(unsigned ms, unsigned* remaining = nullptr, unsigned* measured = nullptr) {
        while (ms--) {
            microseconds += 1000;
            while (microseconds >= 256) {
                microseconds -= 256;
                ++gateTicks;
                const bool high = wizard.tick();
                if (high) ++onTicks;
                if (remaining && *remaining) {
                    --*remaining;
                    if (high) ++*measured;
                }
            }
            wizard.poll(++now, key, lastEdge);
        }
    }

    // Count the true gate output over one whole 256-slot frame, in any phase.
    unsigned frameDose() {
        unsigned count = 0, remaining = 256;
        while (remaining) advance(1, &remaining, &count);
        return count;
    }

    void edge(KeyLevel next) {
        key = next;
        lastEdge = now;
        advance(12);
    }

    void waitLevel(unsigned wanted) {
        for (unsigned i = 0; wizard.ramp().q() != wanted && i < 20000; ++i) advance(1);
        assert(wizard.ramp().q() == wanted);
    }

    void range() {
        assert(wizard.begin(now,1,48));
        advance(1200); // Keep the selecting OK held; zero output throughout.
        assert(onTicks == 0 && wizard.ramp().stage() == Ramp::Stage::ReleaseStart);
        edge(KeyLevel::None);
        assert(wizard.ramp().stage() == Ramp::Stage::FindStart);
        waitLevel(12);
        edge(KeyLevel::Ok);
        assert(wizard.ramp().startLevel() == 12);
        waitLevel(24);
        edge(KeyLevel::None);
        assert(wizard.ramp().roughMaximum() == 24);
        advance(750);
        assert(wizard.ramp().q() == 24 && frameDose() == 24);
        assert(wizard.beginLower(now));
        waitLevel(8);
        edge(KeyLevel::Ok);
        assert(wizard.ramp().stage() == Ramp::Stage::CheckMinimum);
        edge(KeyLevel::None);
        advance(650);
        edge(KeyLevel::Ok);
        assert(wizard.step() == Step::ChooseUpper && wizard.ramp().minimum() == 8);
        edge(KeyLevel::None);
        assert(frameDose() == 8);
    }

    void coldTrialAndSave(unsigned upper) {
        assert(wizard.step() == Step::RestartTrial);
        assert(!wizard.startMinimumAfterStandstill(now)); // No emitted OFF yet.
        advance(1000); // Simulated operator confirms mechanical rest separately.
        assert(wizard.startMinimumAfterStandstill(now));
        assert(!wizard.sawStart(now));
        advance(2);
        assert(wizard.sawStart(now));
        assert(!wizard.sawSustainedRunning(now));
        advance(1000);
        assert(wizard.sawSustainedRunning(now));
        advance(2);
        assert(wizard.step() == Step::Idle && wizard.result() == Result::Saved);
        assert(wizard.hasProfile() && wizard.active().level[0] == 8 && wizard.active().level[4] == upper);
        assert(wizard.request(255));
        assert(frameDose() == upper);
        assert(wizard.request(0));
        advance(1);
        assert(frameDose() == 0);
    }
};

void subjectiveRange() {
    Rig rig;
    rig.range();
    assert(rig.wizard.useRoughTop(rig.now));
    rig.coldTrialAndSave(24);
}

void fineTuneMaximum() {
    Rig rig;
    rig.range();
    assert(rig.wizard.desiredMaximum() == 24);
    assert(!rig.wizard.refineMaximum(rig.now, 0));
    for (unsigned q = 25; q <= 48; ++q) {
        assert(rig.wizard.refineMaximum(rig.now, 1));
        assert(rig.frameDose() == q);
    }
    assert(!rig.wizard.refineMaximum(rig.now, 1));
    assert(rig.frameDose() == 48);
    for (unsigned q = 47; q > 8; --q) {
        assert(rig.wizard.refineMaximum(rig.now, -1));
        assert(rig.frameDose() == q);
    }
    assert(!rig.wizard.refineMaximum(rig.now, -1));
    assert(rig.wizard.desiredMaximum() == 9);
    const auto changedAt = rig.now;
    assert(rig.wizard.refineMaximum(rig.now, 1));
    assert(!rig.wizard.useRoughTop(rig.now));
    assert(rig.frameDose() == 10);
    rig.advance(rig.wizard.ramp().dwellMs() - (rig.now - changedAt) - 1);
    assert(!rig.wizard.useRoughTop(rig.now));
    rig.advance(1);
    assert(rig.wizard.useRoughTop(rig.now));
    rig.coldTrialAndSave(10);
}

void upperComparison(bool usePort) {
    Rig rig;
    rig.range();
    const uint16_t reference = usePort ? 48 : 24;
    const uint16_t threshold = usePort ? 32 : 20;
    assert(rig.wizard.compareUpper(rig.now, usePort, 2000));
    unsigned pairs = 0;
    while (rig.wizard.step() == Step::Comparing) {
        assert(++pairs <= 11);
        assert(!rig.wizard.answer(rig.now, Answer::Same, true));
        const auto first = rig.wizard.comparison().level();
        const auto time = rig.now;
        assert(rig.frameDose() == first);
        rig.advance(2000 - (rig.now - time));
        assert(!rig.wizard.answer(rig.now, Answer::Same, true));
        const auto second = rig.wizard.comparison().level();
        assert(first != second && (first == reference || second == reference));
        assert(rig.frameDose() == second);
        rig.advance(4000 - (rig.now - time));
        assert(!rig.wizard.answer(rig.now, Answer::Same, false)); // LCD question hasn't appeared.
        const auto candidate = first == reference ? second : first;
        assert(rig.wizard.answer(rig.now, candidate >= threshold ? Answer::Same : Answer::Different, true));
    }
    const unsigned selected = rig.wizard.comparison().result();
    const unsigned tolerance = (reference - 8 + 31) / 32;
    assert(selected >= threshold && selected - threshold < tolerance);
    rig.coldTrialAndSave(selected);
}

void oldProfileSurvivesStops() {
    for (unsigned cause = 0; cause < 3; ++cause) {
        Rig rig;
        Profile old;
        assert(makeLinear(old, 4, 17, 1, 48));
        assert(rig.wizard.install(old));
        rig.range();
        if (cause == 0) {
            assert(rig.wizard.compareUpper(rig.now,true,2000));
            rig.advance(60010);
            assert(rig.wizard.result() == Result::TimedOut);
        } else if (cause == 1) {
            assert(rig.wizard.compareUpper(rig.now,false,2000));
            rig.edge(KeyLevel::Back);
            assert(rig.wizard.result() == Result::Cancelled);
        } else {
            assert(rig.wizard.useRoughTop(rig.now));
            rig.advance(1000);
            assert(rig.wizard.startMinimumAfterStandstill(rig.now,100));
            assert(rig.wizard.request(0));
            assert(!rig.wizard.request(255)); // No stale candidate can be restarted before next tick.
            assert(rig.wizard.result() == Result::Cancelled);
        }
        rig.advance(20);
        assert(rig.wizard.step() == Step::Idle && rig.wizard.hasProfile());
        assert(rig.wizard.active().level[0] == 4 && rig.wizard.active().level[4] == 17);
        assert(rig.frameDose() == 0);
    }
}
}

int main() {
    subjectiveRange();
    fineTuneMaximum();
    upperComparison(false);
    upperComparison(true);
    oldProfileSurvivesStops();
    std::puts("PASS: selecting key, observed ramp, held minimum, personal top and +/-1 preview bounds/dwell, both A/B references and dwell windows, physical frame doses, cold trial, timeout, BACK and host stop preserve settings");
}
