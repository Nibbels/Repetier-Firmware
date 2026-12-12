#!/usr/bin/env python3
"""Replay production M104/M3121 and CaseFan on single- and dual-hotend RF2000 profiles.

Usage: python3 tests/x45-cooldown.py [firmware-checkout]
Returns nonzero if any case misses the requested deadline. Requires Python 3 and c++.
Proposed acceptance: with all targets cold, another M104 leaving them cold preserves an
existing cooldown deadline. A newly hot target cancels it. Reissuing M3121 is explicit.
The host fixture controls time and GPIO and assumes powered, healthy, idle firmware.
It does not run the wire parser, ADC, heater, AVR interrupt scheduler, or physical fan.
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
defs = [line for line in config.splitlines() if line.startswith(("#define CASE_FAN_ON_TEMPERATURE ", "#define CASE_FAN_OFF_DELAY "))]
assert len(defs) == 2

def section(source, first, after):
    return source[source.index(first):source.index(after, source.index(first))]

parts = [
    "#include <cassert>\n#include <cstdint>\n#include <cstdio>\n#include <cstring>\n#include \"HotendTemperatureLimit.h\"",
    "\n".join(defs),
    """
#define DEVICE_TYPE_RF2000 13
#define DEVICE_TYPE_RF2000v2 14
#define MOTHERBOARD DEVICE_TYPE_RF2000
#define X45_PIN 58
#define X45_IS_CASE_FAN 1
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
    float targetTemperatureC=0; int heaterCutoffC=260, sensorType=13;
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
TemperatureController tools[2];
TemperatureController* tempController[] = {tools,tools+1};
namespace Com {
    const char* tTargetExtr=""; const char* tColon="";
    template<class... T> void printF(T...){}
    template<class... T> void printFLN(T...){}
}
namespace Printer {
    struct Activity { void recordActivity(millis_t){} } inactivity;
    bool blockAll=false;
    struct { bool externalChangesBlocked() const {return false;} } printJob;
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
    section(fan, "namespace CaseFan {", "\n#endif"),
    section(extruder, "bool Extruder::setTemperatureForExtruder(", "void Extruder::setTemperatureForAllExtruders("),
    # M104 needs actual tool admission and activity publication, but does not
    # use the independent blocking-wait result adapter between these helpers.
    section(commands, "static bool hotendToolAvailable(", "static bool completeHeatWait("),
    section(commands, "static void noteHeatRequest(", "void reportTemperature("),
    section(commands, "void turnOnCaseFan()", "\n#endif"),
    """
void m104(uint32_t t, uint8_t nozzle, int target) {
    HAL::now=t;
    GCode g; g.M=104; g.T=nozzle; g.S=target; setHotendTemperature(&g);
    assert(nozzle<NUM_EXTRUDER && tools[nozzle].targetTemperatureC==target);
}
void m3121(uint32_t t, bool p1) {
    HAL::now=t; GCode g; g.M=3121; g.p=p1; scheduleCaseFanOff(&g);
}
bool check(uint32_t t, bool wanted, const char* scenario) {
    HAL::now=t; CaseFan::service();
    std::printf("tools=%d case=%s t=%lu expected=%d actual=%d %s\\n", NUM_EXTRUDER, scenario,
        static_cast<unsigned long>(t), int(wanted), int(pin), wanted==pin?"PASS":"FAIL");
    return wanted==pin;
}
int main(int argc, char** argv) {
    assert(argc==2 && CASE_FAN_OFF_DELAY==60000);
    const char* s=argv[1];
    CaseFan::initialize();
    m104(0,0,180); assert(pin);
    if (!std::strcmp(s,"manual-disabled")) {
        CaseFan::setEnabled(false);
        assert(!pin && !CaseFan::enabled());
        m104(1000,0,180);
        assert(!pin && !CaseFan::enabled());
        m104(2000,NUM_EXTRUDER-1,190);
        assert(!pin && !CaseFan::enabled());
        bool ok=check(120000,false,s);
        CaseFan::setEnabled(true);
        assert(pin && CaseFan::enabled());
        for(uint8_t nozzle=0;nozzle<NUM_EXTRUDER;++nozzle) m104(120000,nozzle,0);
        m104(179000,0,0);
        ok=check(180000,true,s) && ok;
        return !(check(180001,false,s) && ok && CaseFan::enabled());
    }
    if (!std::strcmp(s,"explicit-p1")) {
        m3121(0,true);
        m104(59000,0,180);
        return !check(60001,false,s);
    }
    if (!std::strcmp(s,"explicit-uninhibited")) {
        m104(0,0,0); turnOnCaseFan(); m3121(0,false);
        m104(59000,0,0);
        bool ok=check(60001,false,s);
        return !(check(119001,false,s) && ok);
    }
    m104(0,0,0);
    if (!std::strcmp(s,"reheat")) {
        m104(59000,NUM_EXTRUDER-1,190);
        bool ok=check(60001,true,s);
        m104(70000,NUM_EXTRUDER-1,0);
        return !(check(130001,false,s) && ok);
    }
    if (!std::strcmp(s,"same-tool")) m104(59000,0,0);
    else if (!std::strcmp(s,"other-tool")) {assert(NUM_EXTRUDER==2);m104(59000,1,0);}
    else assert(!std::strcmp(s,"single-off"));
    bool ok=check(60001,false,s);
    return !(check(119001,false,s) && ok);
}
""",
]
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    source = tmp / "probe.cpp"
    source.write_text("\n".join(parts))
    failed = []
    for count in (1, 2):
        exe = tmp / f"probe-{count}"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        f"-DNUM_EXTRUDER={count}", "-I", str(root), str(source), "-o", str(exe)], check=True)
        for scenario in ["single-off", "explicit-p1", "explicit-uninhibited", "reheat", "same-tool", "manual-disabled"] + (["other-tool"] if count == 2 else []):
            if subprocess.run([str(exe), scenario]).returncode != 0:
                failed.append((count,scenario))
    print("Missed deadlines:", failed, flush=True)
    sys.exit(bool(failed))
