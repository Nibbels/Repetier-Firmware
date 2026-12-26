// Appended to the production-source register adapter in tests/e-clock-owner.py.
// Times are host-model clocks. The IRQ-response bound is a premise here.
static uint64_t cases, events, drains, reversals, held, factoryLast, maxResponse;
static uint32_t seed = 0x516742;
static uint32_t draw() {
    seed = seed * 1664525u + 1013904223u;
    return seed;
}

static void attempt(uint32_t interval, unsigned phase, int sign, unsigned action) {
    using namespace TestTimer;
    init(phase, uint8_t(phase * 47 + action * 53 + interval), action & 1);
    retainOld = action & 2;
    eventWinsClear = phase & 1;
    dir = signedPulses = 0;
    pulses = 0;
    lastEdge = lastDirection = 0;
    physicalPeriod = interval;
    const uint64_t response = 4225, chunks = (interval + 253ull) / 254;
    const uint64_t block = (interval + 2 * chunks) * 64 + chunks * response;
    const uint64_t alignment = 42 * 64 + response;
    const uint64_t setup = response + 129 + std::max(alignment, block) - block + alignment;
    ExtrusionOutput output;
    output.setStepInterval(interval);
    output.setAdvanceEnabled(true);
    int target = 0;

    auto serve = [&]() {
        const int before = output.pendingSteps(), previous = signedPulses;
        service(output, action % 2 ? 3963 : draw() % 3964);
        const uint64_t elapsed = now - std::max(seenWake, enableTime);
        maxResponse = std::max(maxResponse, elapsed);
        assert(elapsed <= response && target - signedPulses == output.pendingSteps());
        const int pulse = signedPulses - previous;
        assert(!pulse || (std::abs(pulse) == 1 && pulse * before > 0));
        ++events;
    };

    // Unknown or opposite direction, active alignment, previous cooldown
    // and settled but opposite output. The first pair waits over an hour.
    if (action < 2) {
        if (action == 1) {
            target = -2 * sign;
            output.addSteps(target);
            while (armed()) serve();
        }
        output.addSteps(sign);
        target += sign;
        assert(!armed() && output.pendingSteps() == sign);
        advance(now + (1ull << 36));
        output.onIdleTick();
        assert(!armed() && output.pendingSteps() == sign);
        ++held;
    } else {
        target = -2 * sign;
        output.addSteps(target);
        while (!dir) serve();
        if (action >= 4) while (pulses < 2) serve();
        if (action >= 6) while (armed()) serve();
    }
    const int amount = action < 2 ? 1 : 2 + int(draw() % 21);
    output.addSteps(sign * amount - output.pendingSteps());
    target = signedPulses + sign * amount;
    if (action < 2) {
        assert(!output.drain());
        ++drains;
    }
    const uint64_t start = now;
    const int initial = signedPulses;
    while (output.pendingSteps()) {
        assert(armed());
        serve();
        const int progressed = (signedPulses - initial) * sign;
        assert(0 <= progressed && progressed <= amount);
        if (progressed) assert(lastEdge - start <= setup + block * unsigned(progressed));
    }
    assert(signedPulses == target && lastEdge >= start);
    if (interval == 36) factoryLast = std::max(factoryLast, lastEdge - start);
    output.cancelDrain();

    // Demand may reverse. An earlier level is retired once the actuator
    // comes within one step or the request retreats past that level.
    int lead = 0;
    struct Obligation { uint64_t deadline; int level, direction; };
    std::vector<Obligation> obligations;
    auto observe = [&]() {
        const int error = target - signedPulses;
        assert(error == output.pendingSteps());
        auto retired = [&](const Obligation& o) {
            if (o.direction * (o.level - signedPulses) <= 0 ||
                o.direction * (target - o.level) < 1) return true;
            assert(now < o.deadline);
            return false;
        };
        obligations.erase(std::remove_if(obligations.begin(), obligations.end(), retired),
                          obligations.end());
        if (std::abs(error) > 1) {
            const int direction = error > 0 ? 1 : -1;
            const auto deadline = now + setup + block * unsigned(std::abs(error) - 1);
            obligations.push_back({deadline, target - direction, direction});
        }
    };
    for (unsigned j = 0; j < 20; ++j) {
        const int old = target - signedPulses;
        if (j % 3 == 1) {
            const int next = draw() % 18;
            output.setLeadSteps(next);
            target += next - lead;
            lead = next;
        } else {
            const int direction = (draw() & 128) ? 1 : -1;
            const int base = direction * (1 + int(draw() % 2));
            output.addSteps(base);
            target += base;
        }
        if ((target - signedPulses) * old < 0) ++reversals;
        observe();
        for (unsigned n = (draw() >> 16) % 6; n && armed(); --n) {
            serve();
            observe();
        }
    }
    target -= lead;
    output.drain();
    observe();
    const int debt = std::abs(output.pendingSteps());
    const uint64_t from = now;
    while (output.pendingSteps()) {
        assert(armed());
        serve();
        observe();
        assert(now - from <= setup + block * unsigned(debt));
    }
    assert(obligations.empty() && output.nominalBalanceLocked() == 0 && signedPulses == target);
    ++drains;
    ++cases;
}

// Only autonomous COMPA selections use this spacing. Initial arm and
// restart attempts are charged separately by the joint Timer0 analysis.
static bool spaced(uint32_t interval) {
    uint32_t left = interval;
    uint64_t ticks = 0, count = 0;
    bool longEnough = true;
    while (left) {
        const uint32_t before = left;
        const unsigned offset = PhysicalEClock::takeOffset(left);
        assert(offset >= 2 && offset <= 255 && before - left == offset - 1);
        assert(!left || offset == 255);
        longEnough = longEnough && offset >= 37;
        ticks += offset - 1;
        ++count;
    }
    assert(ticks == interval && count == (interval + 253ull) / 254);
    assert(longEnough == ((interval - 1) % 254 + 1 >= 36));
    return longEnough;
}

int main() {
    signedAdmission();
    nominalRetries();
    handoffs();
    unsigned admitted = 0;
    for (uint32_t interval = 1; interval <= 32 * 254; ++interval)
        admitted += unsigned(spaced(interval));
    assert(admitted == 32 * 219);
    for (uint32_t interval : {65535u, 65536u, 0x7fffffffu, 0x80000000u, 0xffffffffu})
        spaced(interval);
    assert(spaced(40) && spaced(254) && !spaced(255) && !spaced(289) && spaced(290));
    printf("E chunks: %u of 8128 regular periods meet 36-tick spacing PASS\n", admitted);
    std::vector<unsigned> intervals;
    for (unsigned i = 1; i <= 510; ++i) intervals.push_back(i);
    for (unsigned i : {761u, 762u, 763u, 1024u, 4096u}) intervals.push_back(i);
    for (unsigned i : intervals)
        for (unsigned phase = 0; phase < 64; ++phase)
            for (int sign : {-1, 1})
                for (unsigned action = 0; action < 8; ++action)
                    attempt(i, phase, sign, action);
    assert(cases == 527360 && drains == 659200 && held == 131840 && reversals);
    printf("E follow: %llu cases, %llu services, %llu drains, %llu reversals, "
           "%llu held, last at I36 <= %llu, response <= %llu PASS\n",
           (unsigned long long)cases, (unsigned long long)events, (unsigned long long)drains,
           (unsigned long long)reversals, (unsigned long long)held,
           (unsigned long long)factoryLast, (unsigned long long)maxResponse);
}
