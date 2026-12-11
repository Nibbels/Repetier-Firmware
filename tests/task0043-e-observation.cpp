struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };
#include "task0043-e-device.h"

void pulseOwnerWitness() {
    output.setStepInterval(12);
    output.setAdvanceEnabled(false);
    output.resetDirection();
    two(1);
    assert(edges == 2);
#ifdef E_OBSERVATION_CANDIDATE
    const auto first = snap();
    assert(first.eligible && first.invalidated);
    assert(!snap().invalidated);
#endif
    // Accumulate more than one full 16-bit wrap using real owner calls.
    // Read the modulo counter before and after the crossing.
    for (unsigned i = 0; i < 32770; ++i) {
        two(1);
#ifdef E_OBSERVATION_CANDIDATE
        if (i == 32765 || i == 32766 || i == 32767 || i == 32769) {
            const auto s = snap();
            assert(s.eligible && !s.invalidated);
        }
#endif
    }
    assert(edges == 65542);
#ifdef E_OBSERVATION_CANDIDATE
    const auto start = snap();
    assert(start.eligible && !start.invalidated);
#endif
    const uint32_t reverseBefore = reverseEdges;
    two(-1);
    two(1);
    assert(reverseEdges == reverseBefore + 2);
#ifdef E_OBSERVATION_CANDIDATE
    const auto end = snap();
    assert(end.eligible && end.invalidated); // equal endpoint direction is insufficient
    PulseInterval rejected{};
    assert(!forwardPulseInterval({100, 104, start}, {125100, 125104, end}, rejected));
#endif

    // A pressure inhibit discards pending debt, not physical pulses.
    const uint32_t before = edges;
    output.addSteps(2);
    assert(output.inhibit(ExtrusionOutput::Inhibit::Pressure) == 2);
    assert(!armed() && output.pendingSteps() == 0 && edges == before);
#ifdef E_OBSERVATION_CANDIDATE
    assert(snap().invalidated);
#endif
    output.allow(ExtrusionOutput::Inhibit::Pressure);
    two(1);
#ifdef E_OBSERVATION_CANDIDATE
    (void)snap();
#endif
    assert(output.drain());
#ifdef E_OBSERVATION_CANDIDATE
    assert(snap().invalidated);
#endif
    output.cancelDrain();
    output.setAdvanceEnabled(true);
    output.setLeadSteps(4);
    settle();
    assert(output.pendingSteps() == 0);
    assert(!output.drain());
    settle();
    assert(output.pendingSteps() == 0);
    output.cancelDrain();
    output.setAdvanceEnabled(false);
    two(1);
#ifdef E_OBSERVATION_CANDIDATE
    (void)snap();
#endif
    output.setStepInterval(7);
#ifdef E_OBSERVATION_CANDIDATE
    assert(snap().invalidated);
#endif
    two(1);
#ifdef E_OBSERVATION_CANDIDATE
    (void)snap();
#endif
    output.addSteps(2);
    heaterLeaseFailed = true;
    fire();
    assert(!armed());
#ifdef E_OBSERVATION_CANDIDATE
    assert(snap().invalidated);
#endif
    heaterLeaseFailed = false;
    output.clearSteps();

#if NUM_EXTRUDER > 1
    tool.id = 1;
    output.resetDirection();
    two(1);
    assert(pinEdges[1] == 2);
#ifdef E_OBSERVATION_CANDIDATE
    (void)snap();
#endif
    // Deliberately violate tool ownership in the fixture. The original
    // timedStep default consumes debt without a pin pulse. The candidate
    // must not count this as E motion, even without a direction reset.
    tool.id = 99;
    const uint32_t validEdges = edges;
    two(1);
    assert(edges == validEdges);
#ifdef E_OBSERVATION_CANDIDATE
    assert(snap().invalidated);
#endif
#endif
    std::printf("owner tool-count=%d visits=%u pulses=%lu reverse=%lu pin0=%lu pin1=%lu trace=%016llx\n",
                NUM_EXTRUDER, visits, static_cast<unsigned long>(edges),
                static_cast<unsigned long>(reverseEdges),
                static_cast<unsigned long>(pinEdges[0]),
                static_cast<unsigned long>(pinEdges[1]),
                static_cast<unsigned long long>(trace));
}

TimedPulseSnapshot at(uint32_t before, uint32_t width, uint16_t count,
                      bool eligible = true, bool invalidated = false) {
    return {before, before + width, {count, eligible, invalidated}};
}

void intervalWitness() {
    PulseInterval r{};
    const auto first = at(UINT32_MAX - 15, 12, 65530, true, true);
    auto last = at(first.beforeUs + 125000, 12, 20);
    assert(forwardPulseInterval(first, last, r));
    assert(r.pulses == 26 && r.minimumUs == 124984 && r.maximumUs == 125016);
    last.pulse.invalidated = true;
    assert(!forwardPulseInterval(first, last, r));
    assert(r.pulses == 26); // rejected calls do not publish a new estimate
    last.pulse.invalidated = false;
    last.pulse.eligible = false;
    assert(!forwardPulseInterval(first, last, r));
    last = at(first.beforeUs + 200000, 0, 20);
    assert(!forwardPulseInterval(first, last, r)); // quantization allowance included
    last = at(first.beforeUs + 199996, 0, uint16_t(65530 + 50001));
    assert(forwardPulseInterval(first, last, r) && r.pulses == 50001);
    ++last.pulse.count;
    assert(!forwardPulseInterval(first, last, r)); // impossible count at 4us floor
    assert(!forwardPulseInterval(first, at(first.beforeUs + 125000, 101, 20), r));
    assert(!forwardPulseInterval(first, at(first.beforeUs + 8, 12, 20), r));
    assert(!forwardPulseInterval(first, at(first.beforeUs + 125000, 12, 65530), r));
    assert(!forwardPulseInterval(first, at(first.beforeUs - 4, 12, 20), r));

    unsigned checked = 0;
    // Independent integer oracle at all four timestamp phases and short
    // snapshot brackets, including uint32 and uint16 wrap. The synthetic
    // event stream spaces edges by >=4us, never relies on the tested bound.
    for (uint32_t duration : {1000UL, 125000UL, 199000UL})
        for (uint32_t a = 0; a <= 16; a += 4)
            for (uint32_t b = 0; b <= 16; b += 4)
                for (uint32_t sa = 0; sa <= a; sa += 4)
                    for (uint32_t eb = 0; eb <= b; eb += 4)
                        for (uint32_t phase0 = 0; phase0 < 4; ++phase0)
                            for (uint32_t phase1 = 0; phase1 < 4; ++phase1) {
                                const uint32_t actual = duration + eb + phase1 - sa - phase0;
                                const uint16_t count = uint16_t(actual / 4);
                                assert(forwardPulseInterval(
                                    at(UINT32_MAX - 15, a, 65510),
                                    at(UINT32_MAX - 15 + duration, b, uint16_t(65510 + count)), r));
                                assert(r.pulses == count && r.minimumUs <= actual && r.maximumUs >= actual);
                                ++checked;
                            }
    std::printf("pulse interval bounds: %u timestamp/phase/wrap cases PASS\n", checked);
}

int main() {
    intervalWitness();
    pulseOwnerWitness();
}
