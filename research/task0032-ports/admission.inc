// Arithmetic only. No configured interval, so addSteps cannot start a
// timer. Exercise the exact signed q admission predicate over all public
// host lead values and the entire reachable nominal balance interval.
static void signedAdmission() {
    TestTimer::init(0, 0);
    const int maximum = int(31250UL * 32768 / 65536);
    static_assert(15625 == 31250UL * 32768 / 65536, "host lead bound");
    const int extra = 7; // upper bound for each family checked in profile98
    unsigned long count = 0;
    for (int lead = 0; lead <= maximum; ++lead) {
        ExtrusionOutput output;
        output.setAdvanceEnabled(true);
        output.setLeadSteps(lead);
        output.addSteps(-32767);
        for (int q = -32767; q <= 16384; ++q) {
            assert(output.pendingSteps() == q + lead && output.nominalBalanceLocked() == q);
            const bool pos = output.canAcceptBaseSteps(true);
            const bool neg = output.canAcceptBaseSteps(false);
            assert(pos == (q + 2 <= 16384) && neg == (q - 2 >= -32767));
            if (std::abs(q + lead) <= maximum + extra) assert(pos && neg);
            ++count;
            if (q < 16384) output.addSteps(1);
        }
        assert(!armed());
    }
    assert(count == 49152UL * (maximum+1));
    printf("E admission: %lu signed balance / lead pairs PASS\n", count);
}

// Without Advance even a single pending step must block the next base
// slot. Probe both directions at every service boundary, including the
// last cooldown. Only the time of balance release is measured here.
static void nominalRetries() {
    using namespace TestTimer;
    struct Price { unsigned admission, response; };
    const Price prices[] = {{3831,4096}, {3963,4225}, {4390,4673}};
    const unsigned intervals[] = {18,20,36,40,72,79,254,255,256,289,290,508,509};
    for (const auto& price : prices) {
        unsigned count = 0;
        uint64_t worst36 = 0;
        for (unsigned i : intervals) for (unsigned phase=0; phase<64; ++phase)
        for (int start : {0,1,2}) for (int old : {-1,1})
        for (int sign : {-1,1}) for (int n : {1,2}) for (int order = -1; order<=1; ++order) {
            if (!start && old == -1) continue;
            init(phase, uint8_t(phase*13+i), phase & 1);
            retainOld = phase & 2;
            eventWinsClear = phase & 4;
            signedPulses = dir = 0;
            pulses = 0;
            lastEdge = lastDirection = 0;
            physicalPeriod = i;
            ExtrusionOutput output;
            output.setStepInterval(i);
            assert(!output.advanceEnabled() && !output.blocked());
            unsigned visits = 0;
            auto serve = [&]() {
                assert(armed() && ++visits < 32);
                const uint64_t waiting = pendingSince == never ? 0 : now-std::max(pendingSince,enableTime);
                assert(waiting <= price.admission);
                service(output, price.admission-unsigned(waiting));
                assert(now-std::max(seenWake,enableTime) <= price.response);
            };
            if (start) {
                output.addSteps(old);
                while (output.pendingSteps()) serve();
                if (start==2) while (armed()) serve();
            }
            const uint64_t flag = nextFlag();
            advance(order < 0 ? flag-1 : flag+unsigned(order));
            assert(output.canAcceptBaseSteps(true) && output.canAcceptBaseSteps(false));
            const int prior = signedPulses;
            const unsigned previous = pulses;
            output.addSteps(sign);
            if (n==2) output.addSteps(sign);
            const uint64_t published = now;
            do {
                const int pending = output.pendingSteps();
                assert((pending == sign || pending == 2*sign) && output.nominalDebtLocked());
                assert(!output.canAcceptBaseSteps(true) && !output.canAcceptBaseSteps(false));
                assert(output.pendingSteps()==pending && pending+signedPulses-prior==sign*n);
                serve();
            } while (output.pendingSteps());
            const uint64_t lag = now - published;
            const uint64_t k = (i+253)/254;
            const uint64_t block = 64*(i + 2*k) + k*price.response;
            const uint64_t align = 42*64 + price.response;
            const uint64_t first = price.response + 129 + std::max(block,align)-block + align;
            assert(lag <= first+n*block);
            if (i==36) worst36 = std::max(worst36,lag);
            assert(!output.nominalDebtLocked() && output.canAcceptBaseSteps(true)
                   && output.canAcceptBaseSteps(false));
            assert(signedPulses-prior==sign*n && pulses-previous==unsigned(n));
            while (armed()) serve();
            assert(signedPulses-prior==sign*n && pulses-previous==unsigned(n));
            ++count;
        }
        assert(count==49920);
        printf("E retries: R=%u cases=%u max I36=%llu PASS\n", price.response,count,
               (unsigned long long)worst36);
    }
}
