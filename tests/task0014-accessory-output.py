#!/usr/bin/env python3
"""Exercise real accessory output ownership on each configured model."""
import pathlib
import subprocess
import tempfile

SRC = pathlib.Path(__file__).resolve().parents[1] / "Repetier"
def owner(path):
    s = path.read_text()
    end = "} // namespace AccessoryOutputs"
    return s[s.index("namespace AccessoryOutputs {"):s.index(end)+len(end)]

prefix = r"""
#include <cassert>
#include <cstdint>
#include <vector>
#include <utility>
#include "Constants.h"
#include "Configuration.h"
#if MOTHERBOARD == DEVICE_TYPE_RF1000
#include "RF1000.h"
#else
#include "RF2000.h"
#endif
#define EXT0_HOTEND_PROFILE DEFAULT_HOTEND_PROFILE
#define EXT1_HOTEND_PROFILE DEFAULT_HOTEND_PROFILE
#define EXT0_TEMPSENSOR_TYPE DEFAULT_HOTEND_SENSOR_TYPE
#define EXT1_TEMPSENSOR_TYPE DEFAULT_HOTEND_SENSOR_TYPE
#define __AVR_ATmega2560__ 1
#include "Pins.h"
using Event = std::pair<int,int>;
std::vector<Event> actual;
#define LOW 0
#define HIGH 1
namespace Gpio {
template<int Number> struct Pin {
    static void write(bool value) { actual.emplace_back(Number, value); }
    static void high() { write(true); }
    static void low() { write(false); }
    static void setOutput() { actual.emplace_back(Number, 2); }
};
}
#include "Lighting.h"
// The physical light register implementation has a separate replay.
namespace Lighting {
void initialize() {}
void cutForReset() {}
void set(Color) {}
}
"""
fan = (SRC / "CaseFan.cpp").read_text()
fan = fan[fan.index("namespace CaseFan {"):]

commands = (SRC / "GCodeThermal.cpp").read_text()
commands = commands[commands.index("static void reportFet("):commands.index("void setMainsOutput(")]
actuators = r"""
using millis_t = uint32_t;
namespace HAL { millis_t timeInMilliseconds() { return 0; } }
namespace ThermalEmergency {
bool fault=false;
struct FaultLedger { bool active() const { return fault; } };
const FaultLedger& faultLedger() { static const FaultLedger ledger; return ledger; }
}
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER+1)
struct Controller {
    uint8_t sensorType=13; float currentTemperatureC=20;
    bool fresh=true;
    bool displayReadingFresh(millis_t) const {return fresh;}
};
Controller heaters[NUM_TEMPERATURE_LOOPS];
Controller* tempController[NUM_TEMPERATURE_LOOPS] = {};
#include "CaseFan.h"
#include "MotorWake.h"
MotorWake motorWake;
namespace AccessoryOutputs { void applyAuto(bool); }
"""
command_stubs = r"""
#define PSTR(label) (label)
struct GCode {
    int P, S, M;
    bool hasP() const { return true; }
    bool hasS() const { return true; }
};
void showInvalidSyntax(int) { assert(false); }
namespace Com {
void printF(const char*) {}
void printFLN(const char*) {}
void printErrorFLN(const char*) { assert(false); }
}
namespace EEPROM {
int stores = 0;
void storePortMode(int, uint8_t) { ++stores; }
}
"""

body = r"""
using namespace AccessoryOutputs;
int main() {
    std::vector<Event> expected;
    assert(state(Output::CaseLight) == CASE_LIGHTS_DEFAULT_ON);
    stage(Output::CaseLight, 1);
    stage(Output::X19, 1);
    expected.emplace_back(X19_PIN,2);
    expected.emplace_back(X19_PIN,1);
#if MOTHERBOARD != DEVICE_TYPE_RF1000
    stage(Output::Mains, 1);
    stage(Output::Fet1, 1);
    stage(Output::Fet2, 0);
    expected.emplace_back(OUTPUT_230V_PIN,2);
    expected.emplace_back(OUTPUT_230V_PIN,0);
#if X42_PIN > -1 && !HOTEND_COOLER_USES_PIN(X42_PIN)
    expected.emplace_back(X42_PIN,2);
    expected.emplace_back(X42_PIN,1);
#endif
#if X44_PIN > -1 && !HOTEND_COOLER_USES_PIN(X44_PIN)
    expected.emplace_back(X44_PIN,2);
    expected.emplace_back(X44_PIN,0);
#endif
#endif
    assert(actual.empty());
    initializeBoardOutputs();
#if MOTHERBOARD != DEVICE_TYPE_RF1000
    assert(state(Output::Mains)==0);
#endif
    for(unsigned i=0;i<NUM_TEMPERATURE_LOOPS;++i)tempController[i]=heaters+i;
#if X45_IS_CASE_FAN
    CaseFan::restoreMode(CaseFan::Mode::On);
    CaseFan::initialize();
    expected.emplace_back(X45_PIN,2);expected.emplace_back(X45_PIN,1);
#endif
    initializeCaseLight();
    assert(actual==expected);
    actual.clear(); expected.clear();
    stage(Output::CaseLight, static_cast<char>(255));
    assert(static_cast<uint8_t>(state(Output::CaseLight))==255);
    assert(actual.empty());
    toggle(Output::CaseLight);
    assert(state(Output::CaseLight)==0);
#if MOTHERBOARD != DEVICE_TYPE_RF1000
    set(Output::Mains,1);
    expected.emplace_back(OUTPUT_230V_PIN,1);
    set(Output::Fet1,0);
    set(Output::Fet2,1);
    GCode manualFet{3, 0, 3300};
    setAccessoryFet(&manualFet);
    assert(EEPROM::stores == 0);
    manualFet.S=1;setAccessoryFet(&manualFet);
    assert(EEPROM::stores == 0 && CaseFan::mode()==CaseFan::Mode::On);
#if X42_PIN > -1 && !HOTEND_COOLER_USES_PIN(X42_PIN)
    expected.emplace_back(X42_PIN,0);
#endif
#if X44_PIN > -1 && !HOTEND_COOLER_USES_PIN(X44_PIN)
    expected.emplace_back(X44_PIN,1);
#endif
#endif
    assert(actual==expected);
    // Every combination of installed modes. Only Auto channels may be
    // touched by the shared tick, except for X45's own safety override.
    const Output outputs[]={Output::X19,Output::Fet1,Output::Fet2};
    const int pins[]={X19_PIN,X42_PIN,X44_PIN};
    const unsigned ports=1+FET1_IS_ACCESSORY+FET2_IS_ACCESSORY;
    unsigned combinations=1;
    for(unsigned i=0;i<ports+X45_IS_CASE_FAN;++i)combinations*=3;
    for(unsigned code=0;code<combinations;++code) {
        unsigned modes=code;
        for(unsigned i=0;i<ports;++i) {
            set(outputs[i],modes%3);
            modes/=3;
        }
#if X45_IS_CASE_FAN
        CaseFan::restoreMode(static_cast<CaseFan::Mode>(modes));
#endif
        auto tick=[&](bool demand) {
            actual.clear();expected.clear();
            CaseFan::service();
            for(unsigned i=0;i<ports;++i) {
                if(state(outputs[i])==2)expected.emplace_back(pins[i],demand);
            }
#if X45_IS_CASE_FAN
            expected.emplace_back(X45_PIN,ThermalEmergency::fault || modes==1 || (modes==2 && demand));
#endif
            assert(actual==expected);
        };
        heaters[0].currentTemperatureC=50;tick(false);
        motorWake.afterAsserted(3,10);tick(true);
        motorWake.service(40);motorWake.beforeDisable(1);tick(true);
        motorWake.beforeDisable(2);tick(false);
        heaters[NUM_EXTRUDER].currentTemperatureC=51;tick(true);
        heaters[NUM_EXTRUDER].currentTemperatureC=20;
        heaters[0].fresh=false;tick(true);
        heaters[0].fresh=true;ThermalEmergency::fault=true;tick(false);
        ThermalEmergency::fault=false;tick(false);
    }
    actual.clear();expected.clear();
    AccessoryOutputs::cutForReset();
#if !HOTEND_COOLER_USES_PIN(X19_PIN)
    expected.emplace_back(X19_PIN,0);
#endif
#if MOTHERBOARD != DEVICE_TYPE_RF1000
    expected.emplace_back(OUTPUT_230V_PIN,0);
#if X42_PIN > -1 && !HOTEND_COOLER_USES_PIN(X42_PIN)
    expected.emplace_back(X42_PIN,0);
#endif
#if X44_PIN > -1 && !HOTEND_COOLER_USES_PIN(X44_PIN)
    expected.emplace_back(X44_PIN,0);
#endif
#if X45_PIN > -1
    expected.emplace_back(X45_PIN,0);
#endif
#endif
    assert(actual==expected);
}
"""
with tempfile.TemporaryDirectory() as tmp:
    source = pathlib.Path(tmp)/"replay.cpp"
    source.write_text(prefix + actuators + fan + owner(SRC/"AccessoryOutputs.h") + "\n" + owner(SRC/"RF.cpp")
                      + command_stubs + "\n#if MOTHERBOARD != DEVICE_TYPE_RF1000\n" + commands
                      + "\n#endif\n" + body)
    for model, flags in [
        ("RF1000", ["-DMOTHERBOARD=DEVICE_TYPE_RF1000"]),
        ("RF2000", ["-DMOTHERBOARD=DEVICE_TYPE_RF2000"]),
        ("RF2000v2", ["-DMOTHERBOARD=DEVICE_TYPE_RF2000v2"]),
        ("RF2000-Single", ["-DMOTHERBOARD=DEVICE_TYPE_RF2000", "-DNUM_EXTRUDER=1"]),
        ("RF2000-X44", ["-DMOTHERBOARD=DEVICE_TYPE_RF2000", "-DNUM_EXTRUDER=1", "-DEXT0_EXTRUDER_COOLER_PIN=X44_PIN"]),
    ]:
        executable = pathlib.Path(tmp)/model
        subprocess.run(["g++","-std=c++11","-I",str(SRC),*flags,str(source),"-o",str(executable)],check=True)
        subprocess.run([str(executable)],check=True)
        print(model+": accessory GPIO replay passed")
