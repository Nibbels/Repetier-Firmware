#include "PartFanDrive.h"

#include <cassert>
#include <cstdio>

namespace {
using namespace partfan;

void pulseFamily() {
    unsigned checks = 0;
    for (unsigned q = 0; q <= 256; ++q) {
        unsigned high = 0;
        for (unsigned phase = 0; phase < 256; ++phase) {
            const bool level = gate(q, phase);
            assert(level == (phase < q));
            high += level;
            if (q) assert(!gate(q - 1, phase) || level);
            ++checks;
        }
        assert(high == q);
    }
    assert(checks == 65792);
    std::printf("pulse family: %u gate positions, exact duty and nesting PASS\n", checks);
}

void profileDomain() {
    Profile profile = {};
    assert(!valid(profile));
    // Cover every pair of endpoints with constant ceiling and every raw S.
    unsigned pairs = 0;
    for (unsigned lo = 1; lo < 256; ++lo) {
        for (unsigned hi = lo + 1; hi <= 256; ++hi) {
            assert(makeLinear(profile, lo, hi, 1, 256) && valid(profile));
            assert(driveIndex(profile, 0) == 0 && driveIndex(profile, 1) == lo);
            unsigned previous = lo;
            for (unsigned s = 1; s <= 255; ++s) {
                const unsigned q = driveIndex(profile, s);
                assert(q >= previous && q <= hi);
                previous = q;
            }
            for (uint8_t i = 0; i < 5; ++i) {
                assert(driveIndex(profile, anchor(i)) == profile.level[i]);
            }
            assert(previous == hi);
            ++pairs;
        }
    }
    assert(pairs == 32640);
    assert(makeLinear(profile, 38, 39, 7, 42));
    assert(!makeLinear(profile, 0, 40, 1, 42));
    assert(!makeLinear(profile, 40, 40, 1, 42));
    assert(!makeLinear(profile, 41, 40, 1, 42));
    assert(!makeLinear(profile, 1, 43, 1, 42));
    assert(!makeLinear(profile, 1, 42, 256, 42));
    assert(!makeLinear(profile, 1, 42, 1, 257));
    assert(profile.level[0] == 38 && profile.level[4] == 39);
    assert(makeLinear(profile, 1, 180, 3, 220));
    Profile bad = profile;
    bad.level[2] = 229; assert(!valid(bad));
    bad = profile; bad.level[1] = 0; assert(!valid(bad));
    bad = profile; bad.level[4] = 221; assert(!valid(bad));
    bad = profile; bad.ceiling = 257; assert(!valid(bad));
    bad = profile; bad.divisor = 0; assert(!valid(bad));
    bad = profile; bad.divisor = 8; assert(!valid(bad));
    bad = profile; bad.kickLevel = 100; assert(!valid(bad));
    bad = profile; bad.kickTicks = 1; assert(!valid(bad));
    bad = profile; bad.kickTicks = 1; bad.kickLevel = 221; assert(!valid(bad));
    bad = profile; bad.kickTicks = maxKickTicks + 1; bad.kickLevel = 200; assert(!valid(bad));
    bad = profile; bad.kickTicks = 1; bad.kickLevel = 1; assert(!valid(bad));
    std::printf("calibration: %u endpoint pairs x 255 nonzero S, anchors and rejection PASS\n", pairs);
}

void frame(uint16_t q, unsigned divisor, Drive& drive, unsigned initialPhase = 0) {
    for (unsigned slot = 0; slot < 256; ++slot) {
        const uint8_t phase = static_cast<uint8_t>(initialPhase + slot);
        for (unsigned j = 0; j < divisor; ++j) {
            assert(drive.tick() == gate(q, phase));
        }
    }
}

void rawAndNormalRequests() {
    Profile profile = {};
    Drive drive;
    assert(!drive.request(1) && !drive.calibrationRequest(1) && !drive.tick());
    assert(drive.calibrationRequest(0) && !drive.tick());
    for (unsigned divisor = 1; divisor <= 7; ++divisor) {
        assert(makeLinear(profile, 1, 220, divisor, 256) && drive.configure(profile));
        for (unsigned q = 1; q <= 256; ++q) {
            assert(drive.calibrationRequest(q));
            frame(q, divisor, drive);
        }
        assert(!drive.configure(profile));
        assert(!drive.calibrationRequest(257));
        assert(drive.request(255));
        frame(220, divisor, drive); // S=255 honors the calibrated top.
        assert(drive.request(0) && !drive.tick());
        assert(drive.request(1));
        frame(1, divisor, drive);
        assert(drive.request(0) && !drive.tick());
    }
    assert(makeLinear(profile, 5, 120, 1, 145));
    assert(drive.configure(profile) && drive.calibrationRequest(20));
    assert(!drive.calibrationRequest(146));
    frame(20, 1, drive);

    // Live updates retain the running frame phase across both interfaces.
    for (unsigned t = 0; t < 1024; ++t) {
        const uint8_t s = static_cast<uint8_t>(1 + (t * 73) % 255);
        if (t % 2 == 0) {
            assert(drive.request(s));
            assert(drive.tick() == gate(driveIndex(profile, s), t % 256));
        } else {
            const uint16_t q = 1 + t % 145;
            assert(drive.calibrationRequest(q));
            assert(drive.tick() == gate(q, t % 256));
        }
    }
    assert(drive.request(0));
    assert(drive.request(255)); // A pending stop still gets a physical OFF tick.
    assert(!drive.tick());
    frame(120, 1, drive);
    std::puts("all raw q/divisors, calibrated endpoints, mid-frame updates, ceiling and stop PASS");
}

void kickAndStop() {
    Profile profile = {{1, 24, 50, 90, 128}, 256, 1, 256, 9};
    Drive drive;
    assert(drive.configure(profile) && drive.request(1));
    for (unsigned i = 0; i < 9; ++i) {
        if (i == 4) assert(drive.request(65)); // Update destination during kick.
        assert(drive.tick());
    }
    frame(24, 1, drive, 24); // Begin with the falling edge after the ninth tick.
    assert(drive.request(128));   // Ordinary speed increase must not restart kick.
    frame(50, 1, drive, 24);
    assert(drive.request(1));
    frame(1, 1, drive, 24);
    assert(drive.request(0) && !drive.tick() && drive.request(1));
    assert(drive.tick() && drive.tick());
    assert(drive.request(0) && !drive.tick());
    for (unsigned i = 0; i < 512; ++i) assert(!drive.tick());

    // A lower qualified boost index still runs its own actual pulse train.
    profile.kickLevel = 64;
    profile.kickTicks = 201;
    assert(drive.configure(profile) && drive.request(1));
    for (unsigned i = 0; i < 201; ++i) {
        assert(drive.tick() == gate(64, i));
    }
    frame(1, 1, drive, 1);
    assert(drive.request(0) && !drive.tick());

    // An equal/higher target or a calibration request ends an active boost.
    assert(drive.request(1) && drive.tick());
    assert(drive.request(255));
    frame(128, 1, drive, 128);
    assert(drive.request(0) && !drive.tick() && drive.request(1) && drive.tick());
    assert(drive.calibrationRequest(2));
    frame(2, 1, drive, 2);
    assert(drive.request(1));
    frame(1, 1, drive, 2);
    assert(drive.request(0) && !drive.tick());

    // A sweep from rest must expose the true start threshold, without a kick.
    assert(drive.calibrationRequest(1));
    frame(1, 1, drive);
    assert(drive.request(0) && !drive.tick());
    for (unsigned i = 0; i < 300; ++i) assert(!drive.tick());
    assert(drive.request(1));
    for (unsigned i = 0; i < 201; ++i) {
        assert(drive.tick() == gate(64, i));
    }
    std::puts("bounded full/partial boost, phase handover, stop priority and raw sweep PASS");
}
void verifyKickEdge() {
    Profile profile = {{90, 110, 125, 155, 192}, 256, 5, 256, 391};
    Drive drive;
    assert(drive.configure(profile) && drive.request(1));
    for (unsigned i = 0; i < 391; ++i) assert(drive.tick());
    // 100.096 ms nominal kick from rest; no extra 115.2 ms HIGH for q=90.
    for (unsigned i = 0; i < (256u - 90) * 5; ++i) assert(!drive.tick());
    for (unsigned i = 0; i < 90u * 5; ++i) assert(drive.tick());
    assert(!drive.tick());
    assert(drive.request(0) && !drive.tick());
    assert(drive.request(1));
    for (unsigned i = 0; i < 391; ++i) assert(drive.tick());
    // Changing the run level after the last HIGH tick must still take the
    // falling edge using the latest duty, not extend the boost up to that edge.
    assert(drive.request(255));
    frame(192, 5, drive, 192);
    assert(drive.request(0) && !drive.tick());
    assert(drive.request(1));
    for (unsigned i = 0; i < 391; ++i) assert(drive.tick());
    assert(drive.calibrationRequest(256));
    frame(256, 5, drive);
    std::puts("full kick falling edge at exactly 391 serviced ticks, k=5/q=90, latest partial/full targets PASS");
}
} // namespace

int main() {
    pulseFamily();
    profileDomain();
    rawAndNormalRequests();
    kickAndStop();
    verifyKickEdge();
}
