#include "Ramp.h"

#include <cassert>
#include <cstdio>

namespace {
using partfan::Ramp;
using Stage = Ramp::Stage;

struct User {
    Ramp ramp;
    uint32_t now;
    bool down = true;
    explicit User(uint32_t start = 0) : now(start) {}
    void send(uint32_t delta, bool pressed) {
        now += delta;
        down = pressed;
        ramp.update(now, down);
    }
    void waitStep() { send(ramp.dwellMs(), down); }
    void rough() {
        assert(ramp.begin(now, 3, 80));
        send(1000, true);
        assert(ramp.q() == 0 && ramp.stage() == Stage::ReleaseStart);
        send(1, false);
        waitStep(); waitStep(); waitStep();
        assert(ramp.q() == 12 && ramp.stage() == Stage::FindStart);
        // Both button edges win over a step due in the same service call.
        send(ramp.dwellMs(), true);
        assert(ramp.startLevel() == 12 && ramp.q() == 12);
        for (int i = 0; i < 7; ++i) waitStep();
        send(ramp.dwellMs(), false);
        assert(ramp.roughMaximum() == 40 && ramp.q() == 40 && ramp.stage() == Stage::RoughTop);
    }
};

void roundTrip(uint32_t start) {
    User u(start);
    u.rough();
    assert(!u.ramp.beginMinimum(u.now, 1));
    assert(!u.ramp.beginMinimum(u.now, 81));
    assert(u.ramp.beginMinimum(u.now, 40));
    for (int i = 0; i < 7; ++i) u.waitStep();
    assert(u.ramp.q() == 12);
    u.send(u.ramp.dwellMs(), true);
    assert(u.ramp.stage() == Stage::CheckMinimum && u.ramp.q() == 12);
    u.send(5, false);
    assert(!u.ramp.trimMinimum(u.now, 3));
    assert(u.ramp.trimMinimum(u.now, 1));
    assert(u.ramp.q() == 13);
    u.send(10, true);
    assert(u.ramp.stage() == Stage::CheckMinimum);
    u.waitStep();
    assert(u.ramp.stage() == Stage::CheckMinimum); // held confirmation cannot repeat
    u.send(1, false); u.send(1, true);
    assert(u.ramp.stage() == Stage::Complete && u.ramp.minimum() == 13 && u.ramp.q() == 0);
}

void recovery() {
    User u;
    u.rough();
    assert(u.ramp.beginMinimum(u.now, 10)); // selected top can be below known start
    u.waitStep(); u.waitStep();
    assert(u.ramp.q() == 2 && u.ramp.reportStall(u.now));
    assert(u.ramp.q() == 12 && u.ramp.stage() == Stage::RecoverRotor);
    assert(!u.ramp.confirmRunning(u.now) && !u.ramp.trimMinimum(u.now, 1));
    u.waitStep();
    assert(u.ramp.confirmRunning(u.now));
    assert(u.ramp.q() == 9 && u.ramp.stage() == Stage::CheckMinimum);
    assert(!u.ramp.trimMinimum(u.now,1));
    assert(u.ramp.trimMinimum(u.now,-1));
    assert(u.ramp.reportStall(u.now) && u.ramp.q() == 12);
    u.send(u.ramp.dwellMs(), true); // after observed restart the press cannot also accept minimum
    assert(u.ramp.q() == 9 && u.ramp.stage() == Stage::CheckMinimum && u.ramp.minimum() == 0);
    assert(u.ramp.reportStall(u.now));
    assert(u.ramp.stage() == Stage::NoRange && u.ramp.q() == 0 && u.ramp.minimum() == 0);
}

void limitsAndTime() {
    Ramp r;
    assert(!r.begin(0, 0, 256) && !r.begin(0, 8, 1) && !r.begin(0, 7, 257));
    for (unsigned k = 1; k <= 7; ++k) {
        for (unsigned cap = 2; cap <= 256; ++cap) {
            uint32_t now = 0xfffff000UL;
            assert(r.begin(now, k, cap, false));
            assert(!r.begin(now, k, cap));
            assert(r.dwellMs() >= 600 && r.dwellMs()*1000UL >= 3UL*65536*k);
            while (r.q() != cap) {
                unsigned q = r.q();
                now += r.dwellMs(); r.update(now, false);
                assert(r.q() > q && r.q() <= q + Ramp::coarseStep && r.q() <= cap);
            }
            r.update(now+20000U, false);
            assert(r.q() == cap && r.stage() == Stage::FindStart);
            r.update(now+Ramp::responseMs, false);
            assert(!r.q() && !r.minimum() && r.stage() == Stage::TimedOut);
        }
    }
    User delayed;
    assert(delayed.ramp.begin(0, 1, 200, false));
    delayed.send(10000,false);
    assert(delayed.ramp.q() == 4); // no catch-up
    delayed.send(0,false);
    assert(delayed.ramp.q() == 4);
    delayed.send(Ramp::responseMs,true); // timeout takes priority over button
    assert(delayed.ramp.q() == 0 && delayed.ramp.stage() == Stage::TimedOut);
    User stopped;
    stopped.rough(); stopped.ramp.abort(); stopped.send(10000, true);
    assert(stopped.ramp.stage() == Stage::Cancelled && stopped.ramp.q() == 0);
    assert(!stopped.ramp.beginMinimum(stopped.now, 40));
    User atFloor;
    atFloor.rough(); assert(atFloor.ramp.beginMinimum(atFloor.now, 3));
    atFloor.waitStep(); assert(atFloor.ramp.stage() == Stage::CheckMinimum && atFloor.ramp.q() == 1);
    assert(!atFloor.ramp.trimMinimum(atFloor.now, -1) && atFloor.ramp.minimum() == 0);
    atFloor.send(Ramp::responseMs, false);
    assert(atFloor.ramp.stage() == Stage::TimedOut && atFloor.ramp.q() == 0);
}
}

int main() {
    roundTrip(0); roundTrip(0xffffff00UL); recovery(); limitsAndTime();
    std::puts("PASS: held-entry key, edge priority, bounded +4/-4 ramp, fine trim, explicit settling, stall recovery, timeout and all 1785 divisor/ceiling pairs through clock wrap");
}
