// Actual CaseFan owner and M3121 handler, independent wide-time oracle.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <algorithm>
#include <initializer_list>
#include <vector>
#include "CaseFan.h"
#include "GCode.h"

using millis_t = uint32_t;
constexpr int X45_PIN = 58;
enum { LOW, HIGH };
static bool pinConfigured, fanOn, fault;
static unsigned invalid, checks, transitions;
namespace HAL {
static millis_t now;
millis_t timeInMilliseconds() { return now; }
}
void SET_OUTPUT(int pin) { assert(pin == X45_PIN); pinConfigured = true; }
void WRITE(int pin, bool on) { assert(pin == X45_PIN && pinConfigured); fanOn = on; }
// Also support the separately owned #160 GPIO migration, not an alternative
// timer implementation. Both adapters exercise the same output observation.
namespace Gpio {
template<int P> struct Pin {
    static void setOutput() { SET_OUTPUT(P); }
    static void high() { WRITE(P, true); }
    static void low() { WRITE(P, false); }
    static void write(bool on) { WRITE(P, on); }
};
}
namespace ThermalEmergency {
struct Ledger { bool active() const { return fault; } };
Ledger faultLedger() { return {}; }
}
struct TemperatureController { float targetTemperatureC; } tools[NUM_EXTRUDER]{};
TemperatureController* tempController[NUM_EXTRUDER];
class GCodeInput {
public:
    static void fields(GCode& c, bool s, bool p) {
        c.params = GCodeFields::MField | (s ? GCodeFields::SField : 0) |
            (p ? GCodeFields::PField : 0);
    }
};
void showInvalidSyntax(unsigned int m) { assert(m == 3121); ++invalid; }
#include "case-fan-domain.inc"

static constexpr uint64_t period = uint64_t(1) << 32;
static constexpr uint64_t half = period / 2;
static constexpr int32_t maxSeconds = 4294967;
static constexpr uint64_t maxMs = uint64_t(maxSeconds) * 1000;
static void clock(uint64_t ms) { HAL::now = uint32_t(ms); }
static void command(int32_t seconds, bool hasS = true, bool hasP = false) {
    GCode c{}; c.M = 3121; c.S = seconds;
    GCodeInput::fields(c, hasS, hasP);
    scheduleCaseFanOff(&c);
}
static void begin(uint64_t start, int32_t seconds, bool inhibit = false) {
    fault = false;
    for (auto& t : tools) t.targetTemperatureC = 0;
    clock(start); turnOnCaseFan(); assert(fanOn);
    command(seconds, true, inhibit);
    assert(fanOn == (seconds != 0));
}
static void check(uint64_t start, uint64_t elapsed, uint64_t duration) {
    clock(start + elapsed); CaseFan::service();
    assert(fanOn == (duration != 0 && elapsed <= duration)); ++checks;
}
static void delayedFullWrap() {
    // Real old code misses the only 295-ms expiry window. A 500-ms
    // polling gap straddles the wrap of elapsed time (not only uptime).
    const uint64_t start = period - 77;
    begin(start, maxSeconds);
    check(start, half, maxMs);
    check(start, maxMs - 100, maxMs);
    check(start, maxMs + 400, maxMs); // old implementation fails here
    check(start, maxMs + 2000, maxMs);
}
static void sampled(uint64_t start, int32_t seconds, unsigned variant) {
    const uint64_t duration = uint64_t(seconds) * 1000;
    begin(start, seconds);
    // Include exact/adjacent deadlines and half-clock/rollover witnesses.
    std::vector<uint64_t> times = {0, 1, duration, duration + 1};
    if (duration) times.push_back(duration - 1);
    if (variant == 1) times = {0, duration ? duration - 1 : 0, duration + 501};
    if (variant == 2) times = {0, duration, duration + half};
    if (variant == 3) times = {0, duration / 2, duration + 4096};
    std::sort(times.begin(), times.end());
    uint64_t last = 0;
    for (auto t : times) {
        // Bounded polling assumption: no gap > half the clock domain.
        while (t - last > half) {
            last += half; check(start, last, duration);
        }
        check(start, t, duration); last = t;
    }
    check(start, last + 100, duration);
}
static void lifecycle() {
    // A previous second-half observation must not survive a fresh request.
    const uint64_t start = period - 23;
    begin(start, maxSeconds);
    check(start, half, maxMs);
    clock(start + half + 20); command(1);
    check(start + half + 20, 0, 1000);
    check(start + half + 20, 1000, 1000);
    check(start + half + 20, 1001, 1000); ++transitions;

    begin(start, maxSeconds);
    check(start, half, maxMs);
    clock(start + maxMs - 100);
    const unsigned before = invalid;
    for (auto bad : {INT32_MIN, int32_t(-1), int32_t(4294968), INT32_MAX})
        command(bad, true, true);
    assert(invalid == before + 4);
    // Invalid requests do not change the already armed deadline or inhibit.
    check(start, maxMs + 400, maxMs);
    tools[NUM_EXTRUDER - 1].targetTemperatureC = 70;
    CaseFan::updateFromHotendTargets(); assert(fanOn);
    tools[NUM_EXTRUDER - 1].targetTemperatureC = 0;
    const uint64_t next = start + maxMs + 400;
    CaseFan::updateFromHotendTargets();
    check(next, half, maxMs);
    check(next, maxMs + 400, maxMs); ++transitions;

    // Inhibited auto restart and the independent timer remain orthogonal.
    begin(start, maxSeconds, true);
    check(start, half, maxMs);
    tools[NUM_EXTRUDER - 1].targetTemperatureC = 70;
    CaseFan::updateFromHotendTargets(); assert(fanOn);
    check(start, maxMs + 400, maxMs);
    CaseFan::updateFromHotendTargets(); assert(!fanOn);
    turnOnCaseFan(); assert(fanOn); ++transitions;

    // Cold updates and raw override preserve the original deadline.
    begin(start, maxSeconds);
    check(start, half, maxMs);
    clock(start + maxMs - 100);
    CaseFan::updateFromHotendTargets();
    CaseFan::overrideOutput(false); assert(!fanOn);
    CaseFan::overrideOutput(true); assert(fanOn);
    check(start, maxMs + 400, maxMs); ++transitions;

    // A thermal fault still dominates the delayed or immediate off path.
    begin(start, maxSeconds);
    check(start, half, maxMs);
    fault = true;
    clock(start + maxMs + 400); CaseFan::service(); assert(fanOn);
    command(0, true, true); assert(fanOn);
    CaseFan::overrideOutput(false); assert(fanOn);
    CaseFan::updateFromHotendTargets(); assert(fanOn);
    CaseFan::cutForReset(); assert(!fanOn); fault = false; ++transitions;

    // Omitted S retains the selected delay and explicitly reschedules.
    begin(start, 1);
    clock(start + 900); command(0, false);
    check(start + 900, 1000, 1000);
    check(start + 900, 1001, 1000); ++transitions;
}
int main() {
    static_assert(sizeof(millis_t) == 4, "production clock width");
    for (unsigned i = 0; i < NUM_EXTRUDER; ++i) tempController[i] = &tools[i];
    CaseFan::initialize(); assert(!fanOn);
    turnOnCaseFan(); clock(0); command(0, false);
    check(0, 60000, 60000); check(0, 60001, 60000);
    delayedFullWrap();
    for (uint64_t start : {uint64_t(0), half - 1, period - 1, period + 12345})
        for (int32_t seconds : {0, 1, 60, 3600, 2147482, 2147483, 2147484,
                                4294965, 4294966, maxSeconds})
            for (unsigned variant = 0; variant < 4; ++variant)
                sampled(start, seconds, variant);
    // Dense coverage of the old narrow-window region: every last-window
    // millisecond, with the next service delayed beyond elapsed rollover.
    for (uint64_t before = 0; before < 296; ++before) {
        const uint64_t start = period - 99;
        begin(start, maxSeconds);
        check(start, half, maxMs);
        check(start, maxMs - before, maxMs);
        check(start, period + 1 + before, maxMs);
    }
    lifecycle();
    std::printf("CaseFan %d tool(s): %u wide-clock checks, %u lifecycle transitions PASS\n",
                NUM_EXTRUDER, checks, transitions);
}
