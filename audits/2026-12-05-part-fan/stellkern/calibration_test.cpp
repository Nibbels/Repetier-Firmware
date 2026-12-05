#include "Calibration.h"

#include <cassert>
#include <cstdio>

using partfan::CalibratedFan;
using partfan::Profile;
using Stage = CalibratedFan::Stage;

static Profile original() {
    Profile profile;
    assert(partfan::makeLinear(profile, 6, 79, 2, 100));
    profile.kickLevel = 42;
    profile.kickTicks = 60;
    return profile;
}

static bool equal(const Profile& a, const Profile& b) {
    for (unsigned i = 0; i < 5; ++i) if (a.level[i] != b.level[i]) return false;
    return a.divisor == b.divisor && a.ceiling == b.ceiling &&
           a.kickLevel == b.kickLevel && a.kickTicks == b.kickTicks;
}

static void checkRawFrame(CalibratedFan& fan, uint16_t level, uint8_t divisor) {
    unsigned high = 0;
    for (unsigned i = 0; i < 256u * divisor; ++i) high += fan.tick();
    assert(high == level * divisor);
}

static void sweep(CalibratedFan& fan) {
    assert(fan.begin());
    assert(fan.stage() == Stage::FindStart && fan.level() == 0);
    assert(!fan.rotorStarted());
    assert(!fan.dial(101) && fan.level() == 0);
    assert(!fan.request(255));
    assert(fan.dial(17));
    assert(!fan.rotorStarted());
    checkRawFrame(fan,17,2); // The old profile has a kick; raw sweep skips it.
    assert(!fan.dial(16));
    assert(fan.rotorStarted());
    assert(fan.dial(85));
    assert(fan.reachedUsefulMaximum());
    assert(!fan.holdsAtMinimum() && !fan.dial(86));
    assert(fan.dial(0)); // Descended past stall, then requested max before the next timer tick.
    assert(!fan.holdsAtMinimum() && fan.retryMinimum());
    assert(!fan.confirmRunningAgain());
    assert(!fan.tick()); // Previously requested OFF is still delivered.
    assert(!fan.confirmRunningAgain() && !fan.dial(9));
    checkRawFrame(fan,85,2);
    assert(!fan.holdsAtMinimum() && fan.confirmRunningAgain());
    assert(fan.dial(9));
    checkRawFrame(fan,9,2);
    assert(fan.holdsAtMinimum());
    assert(!fan.startTrialAfterStandstill());
    assert(!fan.tick());
}

static void checkCrossedStop() {
    CalibratedFan fan;
    assert(fan.install(original()));
    sweep(fan);
    assert(fan.startTrialAfterStandstill(80));
    assert(fan.request(0)); // Stop after candidate request, before its first tick.
    assert(!fan.request(255) && !fan.confirmTestStart());
    assert(!fan.repeatTrial() && !fan.begin());
    assert(!fan.tick());
    assert(fan.service() && equal(fan.active(),original()));
    for (unsigned i = 0; i < 512; ++i) assert(!fan.tick());
    assert(fan.request(255) && fan.tick());
    assert(fan.request(0) && fan.request(255));
    assert(!fan.tick() && fan.tick()); // Normal S0/Spositive still emits one real LOW.
}

static void firstSweep(CalibratedFan& fan) {
    assert(fan.beginUncalibrated(3, 70));
    assert(fan.dial(60) && fan.tick() && fan.rotorStarted());
    assert(!fan.dial(71) && !fan.dial(0));
    assert(fan.dial(45) && fan.reachedUsefulMaximum());
    assert(fan.dial(1) && fan.retryMinimum() && fan.level() == 60);
    checkRawFrame(fan, 60, 3);
    assert(fan.confirmRunningAgain() && fan.level() == 45);
    assert(fan.dial(12));
    checkRawFrame(fan, 12, 3);
    assert(fan.holdsAtMinimum() && !fan.tick());
    assert(fan.startTrialAfterStandstill(100));
}

static void checkFirstSetup() {
    CalibratedFan fan;
    assert(!fan.hasProfile());
    assert(!fan.beginUncalibrated(8, 70) && !fan.beginUncalibrated(0, 70));
    assert(!fan.beginUncalibrated(3, 257) && !fan.beginUncalibrated(3, 1));
    assert(fan.request(0) && !fan.request(255));
    firstSweep(fan);
    assert(!fan.hasProfile() && !fan.request(45));
    assert(fan.tick() && fan.confirmTestStart());
    fan.cancel(); // Cancel an already-running temporary candidate.
    assert(!fan.beginUncalibrated(2, 20) && !fan.install(original()));
    assert(!fan.tick() && fan.service());
    assert(!fan.hasProfile() && !fan.begin() && !fan.request(1) && !fan.request(255));
    for (unsigned i = 0; i < 768; ++i) assert(!fan.tick());
    assert(fan.beginUncalibrated(2, 20)); // Retry can supply a different wiring window.
    assert(!fan.dial(21) && fan.dial(20));
    assert(fan.request(0) && !fan.request(1) && !fan.tick());
    firstSweep(fan);
    assert(fan.tick() && fan.confirmTestStart());
    for (unsigned i = 1; i < 100+768; ++i) fan.tick();
    assert(!fan.hasProfile() && fan.confirmStableRunning() && fan.hasProfile());
    assert(!fan.tick() && fan.service());
    assert(!fan.beginUncalibrated(1, 256));
    const Profile& result = fan.active();
    assert(result.level[0] == 12 && result.level[4] == 45 && result.kickLevel == 60);
    assert(result.divisor == 3 && result.ceiling == 70 && result.kickTicks == 100);
    assert(fan.request(255));
    for (unsigned i = 0; i < result.kickTicks; ++i) assert(fan.tick());
    assert(!fan.tick()); // No continued full pulse when kick hands off to normal max.
    checkRawFrame(fan, 45, 3);
}

int main() {
    checkFirstSetup();
    checkCrossedStop();
    CalibratedFan fan;
    assert(!fan.begin() && !fan.request(10));
    assert(fan.install(original()));
    assert(fan.request(30) && !fan.begin());
    fan.tick();
    assert(fan.request(0) && !fan.begin());
    assert(!fan.tick());
    sweep(fan);
    assert(!fan.startTrialAfterStandstill(partfan::maxKickTicks+1));
    assert(fan.startTrialAfterStandstill()); // Test without boost first.
    assert(!fan.confirmTestStart());
    fan.tick();
    assert(fan.repeatTrial()); // Operator saw no reliable start.
    assert(!fan.tick());
    assert(fan.startTrialAfterStandstill(80));
    assert(!fan.confirmTestStart());
    assert(fan.tick() && fan.confirmTestStart());
    for (unsigned i = 1; i < 80+512-1; ++i) fan.tick();
    assert(!fan.confirmStableRunning());
    fan.tick();
    assert(equal(fan.active(),original()));
    assert(fan.confirmStableRunning());
    assert(fan.stage() == Stage::Stopping && !fan.service());
    assert(!fan.tick() && fan.service());
    const Profile saved = fan.active();
    assert(saved.level[0] == 9 && saved.level[4] == 85);
    assert(saved.kickLevel == 17 && saved.kickTicks == 80);
    assert(saved.ceiling == 100 && saved.divisor == 2);
    assert(fan.request(255));
    checkRawFrame(fan,85,2); // The public max is now the calibrated max.
    assert(fan.request(0) && !fan.tick());

    sweep(fan);
    assert(fan.startTrialAfterStandstill(100));
    assert(fan.tick());
    assert(fan.request(0)); // Host stop cancels in-progress test and kick.
    assert(!fan.request(45));
    assert(!fan.tick() && fan.service());
    assert(equal(fan.active(),saved));

    sweep(fan);
    assert(fan.startTrialAfterStandstill());
    assert(fan.tick() && fan.confirmTestStart());
    for (unsigned i = 1; i < 512; ++i) fan.tick();
    assert(fan.confirmStableRunning()); // A successful no-kick trial removes boost.
    assert(!fan.active().kickTicks && !fan.active().kickLevel);
    assert(!fan.tick() && fan.service());
    std::puts("PASS: first setup, startup above useful max, exclusive raw sweep, ceiling and range, stop/standstill, test timing, manual start/hold, commit/cancel/retry and no-kick calibration");
}
