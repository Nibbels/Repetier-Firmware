// Use the same physical E owner and Timer0 model as follow.inc. Exercise
// the boundary AFTER the old motion has stopped publishing. No CPU timing
// guarantee for the enclosing UI, waitForMotion or offset transaction.
static void handoffs() {
    using namespace TestTimer;
    const unsigned intervals[] = {18,20,36,40,72,79,254,255,256,289,290,508,509};
    unsigned trials = 0, cold = 0, reversals = 0, preserved = 0, stale = 0;
    for (unsigned old : intervals) for (unsigned next : intervals)
    for (unsigned phase = 0; phase < 64; ++phase)
    for (int state = 0; state < 4; ++state)
    for (int mode = 0; mode < 3; ++mode)
    for (int order = -1; order <= 1; ++order)
    for (int sign : {-1,1}) for (bool useLead : {false,true}) {
        init(phase, uint8_t(phase * 37 + old + next), phase & 1);
        retainOld = phase & 2;
        eventWinsClear = phase & 4;
        dir = signedPulses = 0;
        pulses = 0;
        lastEdge = lastDirection = 0;
        physicalPeriod = old;
        ExtrusionOutput output;
        output.setStepInterval(old);
        output.setAdvanceEnabled(true);

        auto serve = [&]() {
            assert(armed());
            const uint64_t waiting = pendingSince == never ? 0 : now - std::max(pendingSince, enableTime);
            assert(waiting <= 3963);
            service(output, phase & 8 ? 3963 - unsigned(waiting) : 0);
            assert(now - std::max(seenWake, enableTime) <= 4225);
        };
        // Cancel lead during DIR setup, drain a single reverse pulse, or
        // finish two nominal pulses with the last cooldown active/expired.
        const int base = state < 2 ? 0 : 2;
        output.addSteps(base);
        output.setLeadSteps(2);
        unsigned visits = 0;
        while (!dir || pulses < unsigned(state < 2 ? state : 2)) {
            serve();
            assert(++visits < 16);
        }
        const unsigned before = pulses;
        while (!output.drain()) {
            serve();
            assert(++visits < 32);
        }
        assert(!output.pendingSteps() && output.nominalBalanceLocked() == 0);
        assert(signedPulses == base && pulses == before + unsigned(state == 1));
        reversals += state == 1;
        if (state == 3) {
            while (armed()) {
                serve();
                assert(++visits < 48);
            }
            advance(now + 65536);  // masked old flag
        }
        const uint64_t wake = nextFlag();
        advance(order < 0 ? wake - 1 : wake + unsigned(order));
        stale += pendingSince != never;
        const uint8_t previousTarget = target;
        const uint64_t previousFlag = pendingSince;
        const bool active = armed();
        const uint64_t publish = now;
        using Inhibit = ExtrusionOutput::Inhibit;
        if (mode == 2) assert(output.inhibit(Inhibit::MotorsDisabled) == 0);
        if (mode) output.resetDirection();
        output.setAdvanceEnabled(useLead);
        physicalPeriod = next;
        output.setStepInterval(next);
        if (mode == 2) {
            assert(output.blocked() && !armed());
            output.allow(Inhibit::MotorsDisabled);
        }
        if (!mode && old == next) {
            assert(now == publish && armed() == active);
            assert(target == previousTarget && pendingSince == previousFlag);
            ++preserved;
        } else {
            assert(!armed());
            ++cold;
        }

        // Two new steps are admissible without forcing a reversal of a
        // held singleton. Time starts at effective publication to the timer.
        assert(output.canAcceptBaseSteps(sign > 0) && !output.blocked());
        const unsigned done = pulses;
        output.addSteps(2 * sign);
        const uint64_t start = now;
        const uint64_t chunks = (next + 253) / 254;
        const uint64_t block = 64 * (next + 2 * chunks) + chunks * 4225;
        const uint64_t align = 42 * 64 + 4225;
        const uint64_t setup = 4225 + 129 + std::max(align, block) - block + align;
        visits = 0;
        while (output.pendingSteps()) {
            serve();
            assert(++visits < 16);
            assert(output.pendingSteps() + signedPulses == base + 2 * sign);
            if (pulses != done) {
                assert(lastEdge >= start && lastEdge - start <= setup + block * (pulses - done));
                if (mode || old != next) assert(lastEdge - publish >= 64 * next);
                if (mode) assert(lastDirection >= publish);
            }
        }
        assert(pulses == done + 2 && dir == sign && output.drain());
        while (armed()) {
            serve();
            assert(++visits < 32);
        }
        assert(pulses == done + 2 && signedPulses == base + 2 * sign);
        ++trials;
    }
    assert(trials == 13*13*64*4*3*3*2*2 && cold + preserved == trials);
    assert(reversals * 4 == trials && preserved * 39 == trials && stale > 0);
    printf("E handoff: %u trials, %u cold, %u unchanged, %u old reversals, "
           "%u pending old flags PASS\n", trials, cold, preserved, reversals, stale);
}
