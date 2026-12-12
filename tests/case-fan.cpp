#include <cassert>
#include <cstdint>
#include <type_traits>
#include "CaseFan.h"

static_assert(std::is_same<decltype(CaseFan::requestOff(false)), void>::value,
              "requestOff is a command, not a query");

using millis_t = uint32_t;
enum { X45_PIN = 58, CASE_FAN_OFF_DELAY = 60000, CASE_FAN_ON_TEMPERATURE = 50 };
bool pinConfigured = false, fanOn = false;
unsigned gpioWrites = 0, pinConfigurations = 0;
namespace Gpio {
template<int Number> struct Pin {
    static void write(bool value) { assert(Number == X45_PIN && pinConfigured); fanOn = value; ++gpioWrites; }
    static void high() { write(true); }
    static void low() { write(false); }
    static void setOutput() { assert(Number == X45_PIN); pinConfigured = true; ++pinConfigurations; }
};
}
enum { HIGH = true, LOW = false };
#define PSTR(text) text

namespace HAL {
millis_t now = 0;
millis_t timeInMilliseconds() { return now; }
}
namespace Printer {
bool debugInfo() { return true; }
}
namespace Com {
uint32_t reportedSeconds = 0;
void printF(const char*, uint32_t seconds) { reportedSeconds = seconds; }
void printFLN(const char*) {}
}

struct TemperatureController { float targetTemperatureC; } tools[NUM_EXTRUDER]{};
TemperatureController* tempController[NUM_EXTRUDER];
struct GCode {
    int32_t S;
    bool hasSeconds;
    bool inhibit;
    int M = 3121;
    bool hasS() const { return hasSeconds; }
    bool hasP() const { return inhibit; }
    GCode(int32_t seconds, bool hasS, bool hasP = false) : S(seconds), hasSeconds(hasS), inhibit(hasP) {}
};
unsigned invalid = 0;
void showInvalidSyntax(int m) { assert(m == 3121); ++invalid; }

namespace ThermalEmergency {
static struct { bool fault=false; bool active()const{return fault;} } ledger;
const decltype(ledger)& faultLedger(){return ledger;}
}
#include "case-fan-firmware.inc"

static void manualModeLifecycle() {
    ThermalEmergency::ledger.fault=false;
    HAL::now=100;
    assert(CaseFan::setOffDelaySeconds(2));
    turnOnCaseFan();
    CaseFan::requestOff(false);
    tools[0].targetTemperatureC=180;
    CaseFan::setEnabled(false);
    assert(!CaseFan::enabled() && !fanOn);
    for (unsigned i=0;i<NUM_EXTRUDER;++i) {
        tools[i].targetTemperatureC=190;
        CaseFan::updateFromHotendTargets();
        assert(!fanOn && !CaseFan::enabled());
    }
    replayAutotuneFan(false);
    replayAutotuneFan(true);
    assert(!fanOn && !CaseFan::enabled());
    // Immediate Off cancels the old deadline without changing the delay.
    // A later raw override must not be cut by the discarded timer.
    CaseFan::overrideOutput(true);
    HAL::now+=2001;
    CaseFan::service();
    assert(fanOn && !CaseFan::enabled());
    CaseFan::overrideOutput(false);
    CaseFan::updateFromHotendTargets();
    assert(!fanOn);

    CaseFan::setEnabled(true);
    assert(fanOn && CaseFan::enabled());
    CaseFan::overrideOutput(false);
    replayAutotuneFan(true); // Bed tuning has no case-fan start request.
    assert(!fanOn && CaseFan::enabled());
    replayAutotuneFan(false);
    assert(fanOn && CaseFan::enabled());
    for (auto& tool:tools) tool.targetTemperatureC=0;
    CaseFan::updateFromHotendTargets();
    HAL::now+=2000;
    CaseFan::service();
    assert(fanOn); // The earlier two-second delay and strict boundary survive.
    ++HAL::now;
    CaseFan::service();
    assert(!fanOn && CaseFan::enabled());

    turnOnCaseFan();
    CaseFan::requestOff(false);
    const unsigned writes=gpioWrites, configurations=pinConfigurations;
    CaseFan::restoreEnabled(false);
    assert(!CaseFan::enabled() && fanOn);
    assert(gpioWrites==writes && pinConfigurations==configurations);
    CaseFan::initialize();
    assert(!fanOn && !CaseFan::enabled());
    CaseFan::overrideOutput(true);
    HAL::now+=2001;
    CaseFan::service();
    assert(fanOn && !CaseFan::enabled()); // Initialization discarded the old timer.
    CaseFan::overrideOutput(false);
    tools[0].targetTemperatureC=180;
    CaseFan::updateFromHotendTargets();
    assert(!fanOn);
    const unsigned beforeRestore=gpioWrites;
    CaseFan::restoreEnabled(true);
    assert(CaseFan::enabled() && !fanOn && gpioWrites==beforeRestore);
    CaseFan::initialize();
    assert(CaseFan::enabled() && !fanOn);
    CaseFan::updateFromHotendTargets();
    assert(fanOn);
    for (auto& tool:tools) tool.targetTemperatureC=0;
}

int main() {
    for (unsigned i = 0; i < NUM_EXTRUDER; ++i)
        tempController[i] = &tools[i];
    CaseFan::restoreEnabled(false);
    assert(!CaseFan::enabled() && !pinConfigured && !gpioWrites && !pinConfigurations);
    CaseFan::initialize();
    assert(pinConfigured && !fanOn && !CaseFan::enabled());
    const unsigned startupWrites=gpioWrites;
    CaseFan::restoreEnabled(true);
    assert(CaseFan::enabled() && !fanOn && gpioWrites==startupWrites);

    // Check the factory delay through the output, including an omitted S.
    GCode useCurrentDelay(0, false);
    turnOnCaseFan();
    scheduleCaseFanOff(&useCurrentDelay);
    HAL::now = 60000;
    CaseFan::service();
    assert(fanOn);
    HAL::now = 60001;
    CaseFan::service();
    assert(!fanOn);
    HAL::now = 0;

    turnOnCaseFan();
    GCode timed(1, true);
    scheduleCaseFanOff(&timed);
    assert(fanOn);
    HAL::now = 1000;
    CaseFan::service();
    assert(fanOn);
    HAL::now = 1001;
    CaseFan::service();
    assert(!fanOn);

    tools[NUM_EXTRUDER - 1].targetTemperatureC = 70;
    CaseFan::updateFromHotendTargets();
    assert(fanOn);
    tools[NUM_EXTRUDER - 1].targetTemperatureC = 0;
    HAL::now = UINT32_MAX - 99;
    CaseFan::updateFromHotendTargets();
    HAL::now = 50;
    CaseFan::updateFromHotendTargets(); // Cold target: keep original deadline.
    CaseFan::service();
    assert(fanOn);
    HAL::now = 901;
    CaseFan::service();
    assert(!fanOn);

    turnOnCaseFan();
    GCode negative(-1, true, true), overflowing(INT32_MAX, true, true);
    GCode oneTooLarge(4294968, true, true);
    scheduleCaseFanOff(&negative);
    scheduleCaseFanOff(&overflowing);
    scheduleCaseFanOff(&oneTooLarge);
    assert(fanOn && invalid == 3);
    HAL::now += 1001;
    CaseFan::service(); // Invalid input did not arm a new timeout.
    assert(fanOn);
    scheduleCaseFanOff(&useCurrentDelay);
    HAL::now += 1000;
    CaseFan::service(); // Invalid input did not change the stored delay.
    assert(fanOn);
    HAL::now += 1;
    CaseFan::service();
    assert(!fanOn);
    tools[0].targetTemperatureC = 50;
    CaseFan::updateFromHotendTargets();
    assert(!fanOn); // At the exact threshold: cold.
    tools[0].targetTemperatureC = 51;
    CaseFan::updateFromHotendTargets();
    assert(fanOn); // Invalid P-bearing commands did not inhibit automatic restart.
    tools[0].targetTemperatureC = 0;

    // Largest valid S, strict elapsed comparison, including clock rollover.
    GCode longest(4294967, true);
    turnOnCaseFan();
    scheduleCaseFanOff(&longest);
    HAL::now += uint32_t(4294967000UL);
    CaseFan::service();
    assert(fanOn);
    ++HAL::now;
    CaseFan::service();
    assert(!fanOn);

    // Explicit M3121 remains a deliberate reschedule, unlike an
    // unchanged cold-target update during the pending cooldown.
    turnOnCaseFan();
    scheduleCaseFanOff(&timed);
    HAL::now += 900;
    scheduleCaseFanOff(&timed);
    HAL::now += 101;
    CaseFan::service();
    assert(fanOn);
    HAL::now += 900;
    CaseFan::service();
    assert(!fanOn);

    // P1 with a positive delay blocks thermal rearming while its own timer runs.
    turnOnCaseFan();
    GCode inhibitOff(1, true, true);
    scheduleCaseFanOff(&inhibitOff);
    tools[0].targetTemperatureC = 70;
    HAL::now += 500;
    CaseFan::updateFromHotendTargets();
    assert(fanOn);
    HAL::now += 501;
    CaseFan::service();
    assert(!fanOn);
    CaseFan::updateFromHotendTargets();
    assert(!fanOn);

    // In ordinary operation the raw output command changes neither the
    // pending deadline nor the automatic-on inhibition.
    turnOnCaseFan();
    scheduleCaseFanOff(&timed);
    CaseFan::overrideOutput(false);
    assert(!fanOn);
    CaseFan::overrideOutput(true);
    HAL::now += 1001;
    CaseFan::service();
    assert(!fanOn);
    CaseFan::updateFromHotendTargets();
    assert(fanOn);
    GCode manualOff(0, true, true);
    scheduleCaseFanOff(&manualOff);
    assert(!fanOn);
    tools[0].targetTemperatureC = 70;
    CaseFan::overrideOutput(true);
    assert(fanOn);
    CaseFan::overrideOutput(false);
    CaseFan::updateFromHotendTargets();
    assert(!fanOn); // Raw overrides do not clear manual inhibition.
    turnOnCaseFan();
    assert(fanOn);
    tools[0].targetTemperatureC = 0;
    CaseFan::updateFromHotendTargets();
    assert(!fanOn);
    manualModeLifecycle();
    // A delayed shutdown and inhibited automatic restart are independent.
    // The alarm must override both, even during an autotune's zero-target unwind.
    turnOnCaseFan();
    scheduleCaseFanOff(&timed);
    GCode inhibitCurrentDelay(0, false, true); // Omitted S retains the 1 s delay.
    scheduleCaseFanOff(&inhibitCurrentDelay);
    ThermalEmergency::ledger.fault=true;
    CaseFan::updateFromHotendTargets();
    assert(fanOn && !CaseFan::enabled());
    replayThermalFaultFan();
    assert(fanOn && !CaseFan::enabled());
    CaseFan::overrideOutput(false);
    assert(fanOn);
    HAL::now += 1001;
    CaseFan::service(); // Emergency cooling cancelled the old deadline.
    assert(fanOn);
    scheduleCaseFanOff(&timed); // Even a new positive delay cannot cut a latched fault.
    HAL::now += 1001;
    CaseFan::service();
    assert(fanOn);
    scheduleCaseFanOff(&manualOff);
    assert(fanOn);
    HAL::now+=100000;
    CaseFan::service();
    assert(fanOn);
    CaseFan::cutForReset();
    assert(!fanOn && !CaseFan::enabled());

    ThermalEmergency::ledger.fault=false;
    CaseFan::setEnabled(false);
    assert(!fanOn);
    ThermalEmergency::ledger.fault=true;
    replayThermalFaultFan();
    assert(fanOn && !CaseFan::enabled());
    CaseFan::setEnabled(false);
    CaseFan::updateFromHotendTargets();
    assert(fanOn && !CaseFan::enabled());
    CaseFan::cutForReset();
    assert(!fanOn && !CaseFan::enabled());
}
