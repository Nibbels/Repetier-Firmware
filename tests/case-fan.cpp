// Real X45 owner with modeled controller readings and GPIO. Independent
// literal temperature/freshness cases, not a copy of the owner's predicate.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <limits>
#include <initializer_list>
#include "CaseFan.h"
using millis_t = uint32_t;
constexpr int X45_PIN = 58;
constexpr int NUM_TEMPERATURE_LOOPS = NUM_EXTRUDER+1;
static bool pin=false, configured=false, fault=false;
static unsigned writes=0, configurations=0;
namespace HAL {
millis_t now=0;
millis_t timeInMilliseconds(){return now;}
}
namespace Gpio {
template<int P> struct Pin {
    static void setOutput(){assert(P==58);configured=true;++configurations;}
    static void write(bool value){assert(P==58&&configured);pin=value;++writes;}
    static void low(){write(false);}
};
}
namespace ThermalEmergency {
struct Ledger {bool active() const {return fault;}};
Ledger faultLedger(){return {};}
}
struct Heater {
    uint8_t sensorType=13;
    float currentTemperatureC=20, targetTemperatureC=0;
    bool fresh=true;
    bool displayReadingFresh(millis_t now) const {assert(now==HAL::now);return fresh;}
};
static Heater heaters[NUM_TEMPERATURE_LOOPS];
static Heater* tempController[NUM_TEMPERATURE_LOOPS];
#define X45_IS_CASE_FAN 1
#include "MotorWake.h"
MotorWake motorWake;
bool autoDemand=false;
namespace AccessoryOutputs { void applyAuto(bool on){autoDemand=on;} }
#include "case-fan-firmware.inc"

using CaseFan::Mode;
static void check(bool expected) {
    replayTemperatureTick();
    assert(pin==expected);
}
int main() {
    static_assert(uint8_t(Mode::Auto)==2&&uint8_t(Mode::Off)==0&&uint8_t(Mode::On)==1,"EEPROM encoding");
    for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i)tempController[i]=heaters+i;
    assert(CaseFan::mode()==Mode::Auto);
    CaseFan::restoreMode(Mode::On);
    assert(!configured&&!writes&&CaseFan::mode()==Mode::On);
    CaseFan::initialize();
    assert(configurations==1&&pin);
    CaseFan::setMode(Mode::Off);assert(!pin);
    CaseFan::setMode(Mode::Auto);assert(!pin);
    unsigned cases=0;
    struct Sample {float value; bool fresh; bool enabled; bool callsForCooling;};
    const Sample samples[]={
        {20,true,true,false},{49.999f,true,true,false},
        {50,true,true,false},{50.001f,true,true,true},{250,true,true,true},
        {20,false,true,true},{250,false,true,true},
        {std::numeric_limits<float>::quiet_NaN(),true,true,true},
        {250,false,false,false}
    };
    constexpr unsigned count=sizeof(samples)/sizeof(samples[0]);
    unsigned combinations=1;
    for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i)combinations*=count;
    for(unsigned m=0;m<(1u<<(NUM_EXTRUDER+3));++m) {
    motorWake.reset();
    motorWake.afterAsserted(m,123);
    assert(!motorWake.readyMask());
    for(unsigned code=0;code<combinations;++code) {
        unsigned n=code,cooling=0;
        for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i) {
            const Sample& s=samples[n%count];n/=count;
            heaters[i].currentTemperatureC=s.value;
            heaters[i].fresh=s.fresh;
            heaters[i].sensorType=s.enabled?13:0;
            heaters[i].targetTemperatureC=i&1?300:0; // unrelated setpoints
            cooling+=s.callsForCooling;
        }
        for(Mode mode : {Mode::Off,Mode::Auto,Mode::On}) {
            CaseFan::setMode(mode);
            const bool wanted=mode==Mode::On||(mode==Mode::Auto&&(cooling||m));
            assert(pin==wanted && autoDemand==bool(cooling||m));
            check(wanted);
            for(auto& h:heaters)h.targetTemperatureC=300-h.targetTemperatureC;
            check(wanted);
            fault=true;check(true);assert(CaseFan::mode()==mode);
            CaseFan::cutForReset();assert(!pin&&CaseFan::mode()==mode);
            fault=false;check(wanted);
            ++cases;
        }
    }
    }
    motorWake.reset();
    for(auto& h:heaters)h=Heater{};
    CaseFan::setMode(Mode::Auto);assert(!pin);
    for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i){
        heaters[i].currentTemperatureC=50;check(false);
        heaters[i].currentTemperatureC=50.001f;check(true);
        heaters[i].targetTemperatureC=0;check(true);
        heaters[i].currentTemperatureC=49.99f;check(false); // next tick, no delay
    }
    for(Mode mode:{Mode::Off,Mode::Auto,Mode::On}){
        const unsigned before=writes;
        CaseFan::restoreMode(mode);assert(writes==before);
        CaseFan::initialize();assert(pin==(mode==Mode::On));
    }
    for(auto& h:heaters)h.fresh=false;
    CaseFan::restoreMode(Mode::Auto);CaseFan::initialize();assert(pin);
    for(auto& h:heaters)h.fresh=true;
    check(false);
    motorWake.afterAsserted(0x0c,1);check(true);
    motorWake.service(28);check(true);
    motorWake.beforeDisable(8);check(true);
    motorWake.beforeDisable(4);check(false);
    motorWake.afterAsserted(1,50);check(true);
    heaters[0].currentTemperatureC=75;
    motorWake.beforeDisable(1);check(true);
    heaters[0].currentTemperatureC=50;check(false);
    std::printf("X45 %u heater loops: %u mode/measurement combinations, all threshold and fault/reset/startup transitions PASS\n",NUM_TEMPERATURE_LOOPS,cases);
}
