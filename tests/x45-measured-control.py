#!/usr/bin/env python3
"""Actual M104 and hotend setter must not switch X45 from a target alone.
The foreground measured-temperature tick owns the automatic output.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root = (Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]) / "Repetier"
fan = (root / "CaseFan.cpp").read_text()
commands = (root / "GCodeThermal.cpp").read_text()
extruder = (root / "Extruder.cpp").read_text()
header = (root / "Extruder.h").read_text()
config = (root / "Configuration.h").read_text()
defs = [line for line in config.splitlines() if line.startswith("#define CASE_FAN_ON_TEMPERATURE ")]
assert len(defs) == 1

def section(source, first, after):
    return source[source.index(first):source.index(after, source.index(first))]

parts = [
    "#include <cassert>\n#include <cstdint>\n#include <cstdio>\n#include \"HotendTemperatureLimit.h\"\n#include \"CaseFan.h\"",
    "\n".join(defs),
    """
#define DEVICE_TYPE_RF2000 13
#define DEVICE_TYPE_RF2000v2 14
#define MOTHERBOARD DEVICE_TYPE_RF2000
#define X45_IS_CASE_FAN 1
#include "MotorWake.h"
MotorWake motorWake;
namespace AccessoryOutputs {void applyAuto(bool){}}
#define X45_PIN 58
#define X45_IS_CASE_FAN 1
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER+1)
#define PSTR(x) x
using millis_t = uint32_t;
enum { LOW, HIGH };
bool pin = false;
namespace Gpio {
template<int Number> struct Pin {
    static void write(bool value) { assert(Number == X45_PIN); pin = value; }
    static void high() { write(true); }
    static void low() { write(false); }
    static void setOutput() { assert(Number == X45_PIN); }
};
}
namespace HAL { millis_t now=0; millis_t timeInMilliseconds(){ return now; } }
namespace ThermalEmergency {
    struct Fault { bool active() const { return false; } };
    Fault faultLedger(){ return {}; }
}
struct TemperatureController {
    float targetTemperatureC=0, currentTemperatureC=20; int heaterCutoffC=260, sensorType=13;
    bool displayReadingFresh(millis_t) const { return true; }
    uint16_t maximumTargetC() const { return HotendTemperatureLimit::maximumTargetC(heaterCutoffC); }
    bool isSensorDefect() const { return false; }
    bool isSensorDecoupled() const { return false; }
    static bool isHeatingTarget(float t){ return t >= 33.0f; }
    bool heatingRequested() const { return isHeatingTarget(targetTemperatureC); }
""" + section(header, "    enum class TargetRequest", "    bool setTargetTemperature(") + """
    // Healthy-fixture setter boundary; actual admission is tested separately.
    bool setTargetTemperature(float t, TargetRequest request = TargetRequest::Ordinary){
        targetTemperatureC = request == TargetRequest::ForcedOff ? 0.0f : t;
        return request == TargetRequest::Ordinary || request == TargetRequest::Pause;
    }
    void updateTempControlVars(){}
};
TemperatureController tools[3];
TemperatureController* tempController[] = {tools,tools+1,tools+2};
namespace Com {
    const char* tTargetExtr=""; const char* tColon="";
    template<class... T> void printF(T...){}
    template<class... T> void printFLN(T...){}
}
namespace Printer {
    struct Activity { void recordActivity(millis_t){} } inactivity;
    bool injectedFault=false;
    struct { bool machineFaulted() const { return injectedFault; } bool externalChangesBlocked() const {return false;} } printJob;
    bool isAnyTempsensorDefect(){return false;}
    bool heatingInhibited(){return false;}
}
namespace Commands {
    enum class MotionWait {QueueAndZ}; enum class PauseWait {Resume};
    bool waitForMotion(MotionWait,PauseWait){return true;}
}
struct Extruder {
    uint8_t id;
    TemperatureController& tempControl;
    static Extruder* current;
    static bool setTemperatureForExtruder(float,uint8_t,
        TemperatureController::TargetRequest = TemperatureController::TargetRequest::Ordinary);
};
// The activity observer and the wrapper observe the same modeled heaters.
Extruder extruder[]={{0,tools[0]},{1,tools[1]}};
Extruder* Extruder::current=&extruder[0];
struct GCode {
    int M=0, T=0, S=0; bool p=false;
    bool hasS() const { return M==104; } bool hasT() const { return M==104; } bool hasP() const { return p; }
};
void reportTempsensorAndHeaterErrors(){ assert(false); }
void showInvalidSyntax(int){ assert(false); }
""",
    fan[fan.index("namespace CaseFan {"):],
    section(extruder, "bool Extruder::setTemperatureForExtruder(", "void Extruder::setTemperatureForAllExtruders("),
    # M104 needs actual tool admission and activity publication, but does not
    # use the independent blocking-wait result adapter between these helpers.
    section(commands, "static bool hotendToolAvailable(", "static bool completeHeatWait("),
    section(commands, "static void noteHeatRequest(", "void reportTemperature("),
    """
void m104(uint32_t t, uint8_t nozzle, int target) {
    HAL::now=t;
    GCode g; g.M=104; g.T=nozzle; g.S=target; setHotendTemperature(&g);
    assert(nozzle<NUM_EXTRUDER && tools[nozzle].targetTemperatureC==target);
}
int main() {
    CaseFan::initialize();assert(!pin);
    for(uint8_t nozzle=0;nozzle<NUM_EXTRUDER;++nozzle) {
        m104(0,nozzle,180);assert(!pin);
        CaseFan::service();assert(!pin); // cold actual temperature
        tools[nozzle].currentTemperatureC=50;CaseFan::service();assert(!pin);
        tools[nozzle].currentTemperatureC=51;CaseFan::service();assert(pin);
        m104(100,nozzle,0);assert(pin); // target off, still physically hot
        CaseFan::service();assert(pin);
        tools[nozzle].currentTemperatureC=49.9f;CaseFan::service();assert(!pin);
    }
    tools[NUM_EXTRUDER].currentTemperatureC=60;CaseFan::service();assert(pin);
    CaseFan::setMode(CaseFan::Mode::Off);assert(!pin);
    m104(200,0,180);CaseFan::service();assert(!pin);
    CaseFan::setMode(CaseFan::Mode::On);assert(pin);
    m104(300,0,0);tools[NUM_EXTRUDER].currentTemperatureC=20;
    CaseFan::service();assert(pin);
    CaseFan::setMode(CaseFan::Mode::Auto);assert(!pin);
    std::printf("X45 actual M104 target independence and measured transition (%d tools) PASS\\n",NUM_EXTRUDER);
}
""",
]
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    source = tmp / "probe.cpp"
    source.write_text("\n".join(parts))
    for count in (1, 2):
        exe = tmp / f"probe-{count}"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        f"-DNUM_EXTRUDER={count}", "-I", str(root), str(source), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=15)
