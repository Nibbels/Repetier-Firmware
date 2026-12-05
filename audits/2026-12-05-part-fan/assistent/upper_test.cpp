#include "UpperComparison.h"

#include <cassert>
#include <cstdio>
#include <initializer_list>

namespace {
using Compare = partfan::UpperComparison;
using Answer = Compare::Answer;
using Outcome = Compare::Outcome;

// Capture what was actually commanded, independently of internal phase state.
uint16_t completePair(Compare& test, uint32_t& now, uint16_t dwell, uint16_t ref) {
    const uint16_t a = test.level();
    assert(!test.canAnswer() && !test.answer(Answer::Same, now));
    test.service(now + dwell - 1);
    assert(test.level() == a);
    now += dwell;
    test.service(now);
    const uint16_t b = test.level();
    assert(!test.canAnswer() && a != b);
    assert((a == ref || b == ref) && a && b && a <= ref && b <= ref);
    now += dwell;
    test.service(now);
    assert(test.canAnswer() && test.level() == a);
    return a < b ? a : b;
}

void monotoneOracles(bool panelResolution) {
    unsigned long cases = 0;
    unsigned maxPairs = 0;
    for (unsigned ref = 2; ref <= 256; ++ref) {
        for (unsigned min = 1; min < ref; ++min) {
            for (unsigned threshold = min; threshold <= ref; ++threshold) {
                Compare test;
                uint32_t now = 0;
                const unsigned tolerance = panelResolution ? (ref - min + 31) / 32 : 1;
                if (panelResolution) assert(test.begin(min, ref, 256, 1500, now, tolerance));
                else assert(test.begin(min, ref, 256, 1500, now));
                unsigned pairs = 0;
                while (test.outcome() == Outcome::Comparing) {
                    const unsigned q = completePair(test, now, 1500, ref);
                    assert(q >= min && q < ref);
                    assert(test.answer(q >= threshold ? Answer::Same : Answer::Different, now));
                    assert(++pairs <= (panelResolution ? 8u : 11u));
                }
                if (pairs > maxPairs) maxPairs = pairs;
                assert(!test.level());
                if (threshold == min) assert(test.outcome() == Outcome::NoContrast && !test.result());
                else {
                    assert(test.result() >= threshold && test.result() - threshold < tolerance);
                    if (test.result() == ref) assert(test.outcome() == Outcome::ReferenceWithinResolution);
                    else assert(test.outcome() == Outcome::Plateau);
                }
                ++cases;
            }
        }
    }
    std::printf("%lu complete min/reference/threshold combinations at %s resolution, up to %u answered pairs PASS\n",
                cases, panelResolution ? "panel" : "one-code", maxPairs);
}

void humanAnswersAndTiming() {
    Compare test;
    uint32_t now = 0xfffffff0UL;
    assert(!test.level() && !test.result());
    assert(!test.begin(0, 40, 100, 100, now));
    assert(!test.begin(20, 20, 100, 100, now));
    assert(!test.begin(20, 60, 59, 100, now));
    assert(!test.begin(20, 60, 257, 100, now));
    assert(!test.begin(20, 60, 60, 0, now));
    assert(!test.begin(20, 60, 60, 100, now, 0));
    assert(!test.begin(20, 60, 60, 100, now, 257));
    assert(test.begin(20, 60, 60, 100, now));
    assert(!test.begin(2, 8, 8, 1, now));
    assert(test.level() == 60);
    now += 9000; // Across clock wrap, one output change even if many dwells elapsed.
    test.service(now);
    assert(test.level() == 20 && !test.canAnswer());
    test.service(now);
    assert(!test.canAnswer());
    now += 100;
    test.service(now);
    assert(!test.answer(static_cast<Answer>(255), now));
    assert(test.canAnswer() && test.answer(Answer::Repeat, now));
    assert(test.level() == 20); // Reverse the presentation order on replay.
    for (int i = 0; i < 3; ++i) {
        assert(completePair(test, now, 100, 60) == 20);
        assert(test.answer(Answer::Repeat, now));
    }
    completePair(test, now, 100, 60);
    assert(test.answer(Answer::UseReference, now));
    assert(test.outcome() == Outcome::ReferenceChosen && test.result() == 60 && !test.level());

    assert(test.begin(20, 60, 60, 100, now));
    completePair(test, now, 100, 60);
    assert(test.answer(Answer::Same, now));
    completePair(test, now, 100, 60);
    assert(test.answer(Answer::Different, now)); // Flat result contradicted on confirmation.
    assert(test.outcome() == Outcome::Inconsistent && !test.result() && !test.level());

    // Different at 20, same at 21; contradict either of those judgements.
    for (bool lower : {false, true}) {
        assert(test.begin(20, 22, 60, 100, now));
        completePair(test, now, 100, 22);
        assert(test.answer(Answer::Different, now));
        completePair(test, now, 100, 22);
        assert(test.answer(Answer::Same, now));
        assert(completePair(test, now, 100, 22) == 20);
        assert(test.answer(lower ? Answer::Same : Answer::Different, now));
        if (!lower) {
            assert(completePair(test, now, 100, 22) == 21);
            assert(test.answer(Answer::Different, now));
        }
        assert(test.outcome() == Outcome::Inconsistent && !test.result() && !test.level());
    }
    assert(test.begin(20, 60, 60, 100, now));
    test.cancel();
    test.service(now + 100);
    assert(!test.answer(Answer::Same, now) && test.outcome() == Outcome::Cancelled && !test.level());
    std::puts("dwell, delayed service, wrap, replay, explicit fallback, contradictions and cancellation PASS");
}
}

int main() {
    humanAnswersAndTiming();
    monotoneOracles(false);
    monotoneOracles(true);
}
