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
#ifdef TEST_X45_ACCESSORY
#undef CASE_FAN_PIN
#define CASE_FAN_PIN -1
#endif
using Event = std::pair<int,int>;
std::vector<Event> actual;
#define LOW 0
#define HIGH 1
#define WRITE(pin,val) actual.emplace_back(pin, !!(val))
#define SET_OUTPUT(pin) actual.emplace_back(pin, 2)
#include "Lighting.h"
// The physical light register implementation has a separate replay.
namespace Lighting {
void initialize() { 
#if !HOTEND_COOLER_USES_PIN(CASE_LIGHT_PIN)
    WRITE(CASE_LIGHT_PIN,0); SET_OUTPUT(CASE_LIGHT_PIN);
#endif
}
void cutForReset() {
#if !HOTEND_COOLER_USES_PIN(CASE_LIGHT_PIN)
    WRITE(CASE_LIGHT_PIN,0);
#endif
}
void set(Color c) {
#if !HOTEND_COOLER_USES_PIN(CASE_LIGHT_PIN)
    WRITE(CASE_LIGHT_PIN,c.r||c.g||c.b);
#else
    (void)c;
#endif
}
}
"""
fan = (SRC / "CaseFan.cpp").read_text()
fan = fan[fan.index("#if (MOTHERBOARD"):]

commands = (SRC / "GCodeThermal.cpp").read_text()
commands = commands[commands.index("static void reportFet("):commands.index("void setMainsOutput(")]
actuators = r"""
using millis_t = uint32_t;
namespace HAL { millis_t timeInMilliseconds() { return 0; } }
namespace ThermalEmergency {
struct FaultLedger { bool active() const { return false; } };
const FaultLedger& faultLedger() { static const FaultLedger ledger; return ledger; }
}
struct Controller { float targetTemperatureC; };
Controller* tempController[NUM_EXTRUDER] = {};
#include "CaseFan.h"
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
void storeFet(int, bool) { ++stores; }
}
"""

body = r"""
using namespace AccessoryOutputs;
int main() {
    std::vector<Event> expected;
    assert(state(Output::CaseLight) == CASE_LIGHTS_DEFAULT_ON);
    stage(Output::CaseLight, 1);
#if MOTHERBOARD != DEVICE_TYPE_RF1000
    stage(Output::Mains, 1);
    stage(Output::Fet1, 1);
    stage(Output::Fet2, 0);
#if FET3_IS_ACCESSORY
    stage(Output::Fet3, 1);
#endif
    expected.emplace_back(OUTPUT_230V_PIN,2);
    expected.emplace_back(OUTPUT_230V_PIN,0);
#if FET1 > -1 && !HOTEND_COOLER_USES_PIN(FET1)
    expected.emplace_back(FET1,2);
    expected.emplace_back(FET1,1);
#endif
#if FET2 > -1 && !HOTEND_COOLER_USES_PIN(FET2)
    expected.emplace_back(FET2,2);
    expected.emplace_back(FET2,0);
#endif
#if FET3 > -1 && CASE_FAN_PIN < 0
    expected.emplace_back(FET3,2);
    expected.emplace_back(FET3,1);
#endif
#endif
    assert(actual.empty());
    initializeBoardOutputs();
#if MOTHERBOARD != DEVICE_TYPE_RF1000
    assert(state(Output::Mains)==0);
#endif
    initializeCaseLight();
#if !HOTEND_COOLER_USES_PIN(CASE_LIGHT_PIN)
    expected.emplace_back(CASE_LIGHT_PIN,0);
    expected.emplace_back(CASE_LIGHT_PIN,2);
    expected.emplace_back(CASE_LIGHT_PIN,1);
#endif
    assert(actual==expected);
    actual.clear(); expected.clear();
    stage(Output::CaseLight, static_cast<char>(255));
    assert(static_cast<uint8_t>(state(Output::CaseLight))==255);
    assert(actual.empty());
    toggle(Output::CaseLight);
    assert(state(Output::CaseLight)==0);
#if !HOTEND_COOLER_USES_PIN(CASE_LIGHT_PIN)
    expected.emplace_back(CASE_LIGHT_PIN,0);
#endif
#if MOTHERBOARD != DEVICE_TYPE_RF1000
    set(Output::Mains,1);
    expected.emplace_back(OUTPUT_230V_PIN,1);
    set(Output::Fet1,0);
    set(Output::Fet2,1);
    GCode manualFet{3, 0, 3300};
    setAccessoryFet(&manualFet);
    assert(EEPROM::stores == (FET3_IS_ACCESSORY ? 1 : 0));
#if FET1 > -1 && !HOTEND_COOLER_USES_PIN(FET1)
    expected.emplace_back(FET1,0);
#endif
#if FET2 > -1 && !HOTEND_COOLER_USES_PIN(FET2)
    expected.emplace_back(FET2,1);
#endif
#if FET3 > -1
    expected.emplace_back(FET3,0);
#endif
#endif
    assert(actual==expected);
    actual.clear();expected.clear();
    AccessoryOutputs::cutForReset();
#if !HOTEND_COOLER_USES_PIN(CASE_LIGHT_PIN)
    expected.emplace_back(CASE_LIGHT_PIN,0);
#endif
#if MOTHERBOARD != DEVICE_TYPE_RF1000
    expected.emplace_back(OUTPUT_230V_PIN,0);
#if FET1 > -1 && !HOTEND_COOLER_USES_PIN(FET1)
    expected.emplace_back(FET1,0);
#endif
#if FET2 > -1 && !HOTEND_COOLER_USES_PIN(FET2)
    expected.emplace_back(FET2,0);
#endif
#if FET3 > -1
    expected.emplace_back(FET3,0);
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
        ("RF2000-X45-accessory", ["-DMOTHERBOARD=DEVICE_TYPE_RF2000", "-DTEST_X45_ACCESSORY"]),
        ("RF2000-X44", ["-DMOTHERBOARD=DEVICE_TYPE_RF2000", "-DNUM_EXTRUDER=1", "-DEXT0_EXTRUDER_COOLER_PIN=X44_PIN"]),
    ]:
        executable = pathlib.Path(tmp)/model
        subprocess.run(["g++","-std=c++11","-I",str(SRC),*flags,str(source),"-o",str(executable)],check=True)
        subprocess.run([str(executable)],check=True)
        print(model+": accessory GPIO replay passed")
