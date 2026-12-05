#include "PartFanSetup.h"

#include <cassert>
#include <cstdio>

using namespace PartFanControl;

struct TestPort {
    Carrier carrier = Carrier::Pdm;
    uint8_t level = 0;
    unsigned calls = 0;

    void preview(Carrier next, uint8_t raw) {
        // A zero command first forces the active output LOW, also on entry
        // when another owner previously used an unknown carrier.
        if (raw == 0) level = 0;
        if (next != carrier) assert(level == 0 && raw == 0);
        carrier = next;
        level = raw;
        ++calls;
    }
};

using Setup = FanSetup<TestPort>;
constexpr Profile previous = {Carrier::Pwm3, 37, 176};

static void checkPrevious(const Profile& stored) {
    assert(stored.carrier == previous.carrier);
    assert(stored.minimum == previous.minimum && stored.maximum == previous.maximum);
}

static void moveTo(Setup& setup, TestPort& port, unsigned target) {
    while (setup.level() != target) {
        const int8_t direction = setup.level() < target ? 1 : -1;
        const int before = setup.level();
        assert(setup.adjust(direction) && setup.level() == before + direction);
        assert(port.level == setup.level() && port.carrier == setup.carrier());
    }
}

static void candidateLists() {
    for (unsigned initial = 0; initial <= 7; ++initial) {
        for (unsigned mask = 0; mask < 256; ++mask) {
            uint8_t limits[8];
            for (unsigned i = 0; i < 8; ++i)
                limits[i] = mask & (1u << i) ? 254 - i : i % 2;
            TestPort port;
            Setup setup(port, limits);
            Profile stored = previous;
            bool active = setup.begin(static_cast<Carrier>(initial));
            if (mask & (1u << initial)) assert(setup.carrier() == static_cast<Carrier>(initial));
            unsigned seen = 0;
            while (active) {
                const unsigned index = static_cast<unsigned>(setup.carrier());
                assert(index < 8 && (mask & (1u << index)) && !(seen & (1u << index)));
                seen |= 1u << index;
                assert(setup.step() == Step::CarrierTest && setup.level() == 0 && port.level == 0);
                assert(!setup.acceptCarrier() && !setup.save(stored));
                assert(!setup.stopForStartTest() && !setup.restartMinimum() && !setup.acceptMinimum());
                moveTo(setup, port, limits[index]);
                setup.adjust(1);
                assert(setup.level() == limits[index] && port.level == limits[index]);
                active = setup.nextCarrier();
            }
            assert(mask == seen && setup.step() == Step::Idle && port.level == 0);
            assert(!setup.save(stored));
            checkPrevious(stored);
        }
    }
}

static void manualSetup() {
    const uint8_t limits[8] = {135, 0, 0, 112, 0, 0, 0, 0};
    TestPort port;
    Setup setup(port, limits);
    Profile stored = previous;
    assert(setup.begin(Carrier::Pwm3));
    moveTo(setup, port, 90);
    assert(setup.nextCarrier() && setup.carrier() == Carrier::Pdm);
    // Narrow useful band: the observer can revisit individual adjacent codes.
    moveTo(setup, port, 103);
    moveTo(setup, port, 108);
    moveTo(setup, port, 103);
    const unsigned beforeAccept = port.calls;
    assert(setup.acceptCarrier() && setup.step() == Step::Minimum);
    assert(port.level == 103 && setup.level() == 103 && port.calls == beforeAccept);
    assert(!setup.nextCarrier() && !setup.save(stored));
    moveTo(setup, port, 104);
    assert(!setup.acceptMinimum());
    assert(setup.stopForStartTest() && setup.step() == Step::WaitStopped && port.level == 0);
    assert(!setup.save(stored) && !setup.acceptMinimum());
    assert(setup.restartMinimum() && setup.step() == Step::Starting && port.level == 104);
    // A changed minimum invalidates the operator's previous restart observation.
    assert(setup.adjust(-1) && setup.step() == Step::Minimum && port.level == 103);
    assert(!setup.acceptMinimum() && setup.stopForStartTest() && port.level == 0);
    assert(setup.restartMinimum() && port.level == 103);
    assert(setup.acceptMinimum() && setup.step() == Step::Maximum);
    assert(!setup.save(stored));
    checkPrevious(stored);
    moveTo(setup, port, 108);
    assert(port.level == 108 && setup.save(stored));
    assert(stored.carrier == Carrier::Pdm && stored.minimum == 103 && stored.maximum == 108);
    assert(setup.step() == Step::Idle && port.level == 0 && !setup.save(stored));
}

static void orderingAndEndpoints() {
    const uint8_t limits[8] = {255, 254, 254, 254, 254, 2, 254, 254};
    const Carrier order[] = { Carrier::Pwm5, Carrier::Pdm, Carrier::Pwm1,
        Carrier::Pwm7, Carrier::Pwm3, Carrier::Pwm2, Carrier::Pwm4, Carrier::Pwm6 };
    TestPort port;
    port.carrier = Carrier::Pwm4;
    port.level = 73; // Already running, with a different previous carrier.
    Setup setup(port, limits);
    Profile stored = previous;
    assert(!setup.begin(static_cast<Carrier>(8)));
    assert(port.level == 73);
    assert(setup.begin(Carrier::Pwm5) && !setup.begin(Carrier::Pwm3));
    assert(port.calls != 0 && port.level == 0 && port.carrier == Carrier::Pwm5);
    for (unsigned index = 0; index < 8; ++index) {
        assert(setup.carrier() == order[index]);
        if (index == 1) {
            moveTo(setup, port, 255);
            assert(!setup.adjust(1) && port.level == 255);
        }
        assert(setup.nextCarrier() == (index < 7));
    }

    // The tightest admissible ceiling still leaves distinct min and max.
    assert(setup.begin(Carrier::Pwm5) && setup.adjust(1) && setup.adjust(1));
    assert(setup.acceptCarrier() && port.level == 1 && setup.level() == 1);
    assert(setup.adjust(-1) && port.level == 0 && !setup.stopForStartTest());
    assert(!setup.adjust(-1) && !setup.adjust(0) && !setup.adjust(2));
    assert(setup.adjust(1) && !setup.adjust(1));
    assert(setup.stopForStartTest() && !setup.adjust(1) && setup.restartMinimum());
    assert(setup.acceptMinimum() && !setup.adjust(-1));
    assert(!setup.save(stored));
    assert(setup.adjust(1) && !setup.adjust(1) && setup.save(stored));
    assert(stored.carrier == Carrier::Pwm5 && stored.minimum == 1 && stored.maximum == 2);

    // Both endpoints of an explicitly approved 254..255 pair are reachable.
    assert(setup.begin(Carrier::Pdm));
    moveTo(setup, port, 255);
    assert(setup.acceptCarrier() && port.level == 254 && setup.level() == 254);
    assert(setup.stopForStartTest() && setup.restartMinimum() && setup.acceptMinimum());
    assert(setup.adjust(1) && port.level == 255 && setup.save(stored));
    assert(stored.carrier == Carrier::Pdm && stored.minimum == 254 && stored.maximum == 255);
}

static void cancelEachStep() {
    const uint8_t limits[8] = {0, 40, 0, 0, 0, 0, 0, 0};
    for (unsigned stage = 1; stage <= 5; ++stage) {
        Profile stored = previous;
        TestPort port;
        Setup setup(port, limits);
        assert(setup.begin(Carrier::Pwm1));
        moveTo(setup, port, 22);
        if (stage >= 2) assert(setup.acceptCarrier());
        if (stage >= 3) {
            moveTo(setup, port, 18);
            assert(setup.stopForStartTest());
        }
        if (stage >= 4) assert(setup.restartMinimum());
        if (stage >= 5) { assert(setup.acceptMinimum()); moveTo(setup, port, 30); }
        setup.cancel();
        assert(setup.step() == Step::Idle && port.level == 0 && !setup.save(stored));
        checkPrevious(stored);
    }
}

static void storedProfiles() {
    for (unsigned mode=0; mode<4; ++mode) {
        for (unsigned divisor=1; divisor<=7; ++divisor) {
            for (unsigned lo=1; lo<254; ++lo) {
                for (unsigned hi=lo+1; hi<=254; ++hi) {
                    const StoredProfile p{uint8_t(mode),uint8_t(divisor),uint8_t(lo),uint8_t(hi)};
                    assert(p.valid() == (mode>=2 || hi-lo>=16));
                    if (!p.valid()) continue;
                    assert(p.duty(0)==0 && p.duty(255)==(mode>=2 ? hi : 255));
                    assert(p.duty(1)==lo);
                    uint8_t previous=0;
                    for (unsigned s=1; s<=255; ++s) {
                        const auto raw=p.duty(uint8_t(s));
                        assert(raw>=previous && raw>=lo && (raw<=hi || (mode<2 && s==255)));
                        const unsigned reference=mode>=2
                            ? lo+(s-1)*(hi-lo)/254 : s==255 ? 255 : lo+s*(hi-lo)/255;
                        assert(raw==reference);
                        previous=raw;
                    }
                }
            }
        }
    }
    assert(!(StoredProfile{2,1,1,255}).valid());
    assert(!(StoredProfile{2,1,0,50}).valid());
    assert(!(StoredProfile{2,1,20,20}).valid());
    assert(!(StoredProfile{4,1,1,254}).valid());
    assert(!(StoredProfile{2,0,1,254}).valid());
    assert(!(StoredProfile{2,8,1,254}).valid());
}
int main() {
    storedProfiles();
    candidateLists();
    manualSetup();
    cancelEachStep();
    orderingAndEndpoints();
    std::puts("PASS: 2048 initial carrier/eligibility combinations; distinct carriers, bounded raw preview, narrow band, cold restart, manual limits, cancel and complete profile handoff");
}
