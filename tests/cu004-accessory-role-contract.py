#!/usr/bin/env python3
"""CU-004: independent accessory role/command oracle, using actual source.

This is a foreground host replay, not an electrical/PWM/IRQ proof.
Lighting and CaseFan are recorded owner seams; their real implementations have
rgb-lighting.py, hotend-coolers.py, case-fan.py and x45-cooldown.py replays.
"""
import pathlib
import subprocess
import tempfile

SRC = pathlib.Path(__file__).resolve().parents[1] / "Repetier"

def span(name, start, end):
    source = (SRC / name).read_text()
    first = source.index(start)
    return source[first:source.index(end, first)]

owner = span("RF.cpp", "namespace AccessoryOutputs {", "} // namespace AccessoryOutputs") + "}\n"
light = span("GCodeThermal.cpp", "void setCaseLight(", "\n#if (MOTHERBOARD")
# Keep the actual enclosing family guard, including the matching #endif.
thermal = (SRC / "GCodeThermal.cpp").read_text()
start = thermal.rfind("\n#if ", 0, thermal.index("static void reportFet("))
assert start != -1
fet = thermal[start:thermal.index("} // namespace GCodeCommands", start)]

prefix = r"""
#include <cassert>
#include <cstdint>
#include <string>
#include <vector>
#include <utility>
#include "BoardConfiguration.h"
#ifdef TEST_X45_ACCESSORY
#undef X45_IS_CASE_FAN
#define X45_IS_CASE_FAN 0
#endif
#include "AccessoryOutputs.h"
#include "Lighting.h"
#include "CaseFan.h"

using Event = std::pair<int,int>;
std::vector<Event> gpio, stores;
int lightInit=0, lightCut=0, lightSet=0, caseOverrides=0, caseCuts=0, syntax=0;
bool lightOn=false;
std::string report, error;
#define LOW 0
#define HIGH 1
#define WRITE(pin,val) gpio.emplace_back(pin, !!(val))
#define SET_OUTPUT(pin) gpio.emplace_back(pin, 2)
namespace Gpio {
template<int P> struct Pin {
    static void write(bool v) { WRITE(P,v); }
    static void low() { WRITE(P,0); }
    static void high() { WRITE(P,1); }
    static void setOutput() { SET_OUTPUT(P); }
};
}
namespace Lighting {
bool available() { return EXPECT_WHITE || EXPECT_RGB; }
void initialize() { ++lightInit; }
void cutForReset() { ++lightCut; }
void set(Color c) { ++lightSet; lightOn=c.r||c.g||c.b; }
}
namespace CaseFan {
void overrideOutput(bool on) { ++caseOverrides; WRITE(X45_PIN,on); }
void cutForReset() { ++caseCuts; WRITE(X45_PIN,0); }
}
#define PSTR(x) x
struct GCode {
    long P,S,M;
    bool p,s;
    bool hasP() const { return p; }
    bool hasS() const { return s; }
};
void showInvalidSyntax(long) { ++syntax; }
namespace Com {
void printF(const char* x) { report+=x; }
void printFLN(const char* x) { report+=x; report+='\n'; }
void printFLN(const char* x,int n) { report+=x; report+=std::to_string(n); report+='\n'; }
void printErrorFLN(const char* x) { error+=x; error+='\n'; }
}
namespace EEPROM {
void storeFet(int channel,bool on) { stores.emplace_back(channel,on); }
}
static void clearObservations() {
    gpio.clear(); stores.clear(); report.clear(); error.clear();
    syntax=lightSet=caseOverrides=caseCuts=lightCut=lightInit=0;
}
static_assert(X19_PIN==25, "independent X19 map");
static_assert(OUTPUT_230V_PIN==(EXPECT_MAINS?3:-1), "independent mains map");
static_assert(X42_PIN==(EXPECT_MAINS?33:-1), "independent X42 map");
static_assert(X44_PIN==(EXPECT_MAINS?32:-1), "independent X44 map");
static_assert(X45_PIN==(EXPECT_MAINS?58:-1), "independent X45 map");
"""

body = r"""
using namespace AccessoryOutputs;
#if EXPECT_MAINS
static void verifyFet(int channel,int pin,bool accessory,bool cooler,bool caseFan,
                      const char* label) {
    for(long s : {0L,1L,-1L,255L}) {
        clearObservations();
        GCode c{channel,s,3300,true,true};
        setAccessoryFet(&c);
        assert(!syntax);
        if(cooler) {
            assert(error=="M3300: output used by hotend cooler\n");
            assert(gpio.empty() && stores.empty() && report.empty() && !caseOverrides);
        } else if(accessory || caseFan) {
            assert(error.empty());
            assert((gpio==std::vector<Event>{{pin,s!=0}}));
            assert(report==std::string(label)+(s?" on\n":" off\n"));
            if(accessory) {
                assert((stores==std::vector<Event>{{channel,s!=0}}));
                assert(!caseOverrides);
            } else {
                assert(stores.empty() && caseOverrides==1);
            }
        } else {
            assert(gpio.empty() && stores.empty() && report.empty() && error.empty());
        }
    }
    clearObservations();
    GCode missingS{channel,1,3300,true,false};
    setAccessoryFet(&missingS);
    assert(gpio.empty() && stores.empty() && report.empty() && !syntax);
    assert(error==(cooler?"M3300: output used by hotend cooler\n":""));
}
#endif
int main() {
    std::vector<Event> expected;
    stage(Output::CaseLight,static_cast<char>(255));
    assert(static_cast<uint8_t>(state(Output::CaseLight))==255);
#if EXPECT_MAINS
    stage(Output::Mains,1);
    expected.emplace_back(3,2); expected.emplace_back(3,0);
#endif
#if EXPECT_FET1
    stage(Output::Fet1,1);
    expected.emplace_back(33,2); expected.emplace_back(33,1);
#endif
#if EXPECT_FET2
    stage(Output::Fet2,1);
    expected.emplace_back(32,2); expected.emplace_back(32,1);
#endif
#if EXPECT_FET3
    stage(Output::Fet3,1);
    expected.emplace_back(58,2); expected.emplace_back(58,1);
#endif
    assert(gpio.empty());
    initializeBoardOutputs();
    assert(gpio==expected && stores.empty());
#if EXPECT_MAINS
    assert(state(Output::Mains)==0);
#endif
    initializeCaseLight();
    assert(lightInit==1 && lightSet==1 && lightOn);
    clearObservations();
    GCode light{0,0,355,false,true};
    setCaseLight(&light);
    if(EXPECT_WHITE || EXPECT_RGB) {
        assert(report=="M355: light 0\n" && !lightOn && lightSet==1);
        clearObservations();
        light.s=false;
        setCaseLight(&light);
        assert(report=="M355: light 1\n" && lightOn && lightSet==1);
        clearObservations();
        light.s=true; light.S=2;
        setCaseLight(&light);
        assert(syntax==1 && !lightSet && report.empty());
    } else {
        assert(error=="M355: no light output\n" && !lightSet && !syntax);
    }
    assert(gpio.empty() && stores.empty());
#if EXPECT_MAINS
    verifyFet(1,33,EXPECT_FET1,!EXPECT_FET1,false,"24V X42 FET1");
    verifyFet(2,32,EXPECT_FET2,!EXPECT_FET2,false,"24V X44 FET2");
    verifyFet(3,58,EXPECT_FET3,false,EXPECT_CASEFAN,"24V X45/BoardFan FET3");
    clearObservations();
    GCode missingP{0,1,3300,false,true};
    setAccessoryFet(&missingP);
    assert(syntax==1 && gpio.empty() && stores.empty());
    clearObservations();
    GCode unknownP{4,1,3300,true,true};
    setAccessoryFet(&unknownP);
    assert(!syntax && report.empty() && error.empty() && gpio.empty() && stores.empty());
    clearObservations();
    GCode mains{0,1,3301,false,true};
    setMainsOutput(&mains);
    assert((gpio==std::vector<Event>{{3,1}}));
    assert(report=="230V output = on\n" && stores.empty());
    clearObservations();
    mains.s=false; setMainsOutput(&mains);
    assert(syntax==1 && gpio.empty() && stores.empty());
#endif
    clearObservations(); expected.clear();
#if EXPECT_MAINS
    expected.emplace_back(3,0);
#endif
#if EXPECT_FET1
    expected.emplace_back(33,0);
#endif
#if EXPECT_FET2
    expected.emplace_back(32,0);
#endif
#if EXPECT_FET3 || EXPECT_CASEFAN
    expected.emplace_back(58,0);
#endif
    cutForReset();
    assert(gpio==expected && stores.empty() && lightCut==1);
    assert(caseCuts==EXPECT_CASEFAN);
}
"""

def profiles():
    # Independent physical connector map, not the firmware's availability macros.
    for model in ("RF1000", "RF2000", "RF2000v2"):
        family = model != "RF1000"
        choices = (-1, 25, 33, 32) if family else (-1, 25)
        for t0 in choices:
            yield model, 1, t0, -1, False
            for t1 in choices:
                yield model, 2, t0, t1, False
        # A dormant T1 configuration must not reserve an active accessory.
        yield model, 1, -1, 33 if family else 25, False
    # Historical host-only X45 accessory branch; not a new supported physical board.
    yield "RF2000", 2, -1, -1, True

def run():
    count = 0
    with tempfile.TemporaryDirectory() as tmp:
        source = pathlib.Path(tmp) / "replay.cpp"
        binary = pathlib.Path(tmp) / "replay"
        source.write_text(prefix + owner + "\n" + light + "\n" + fet + "\n" + body)
        for model, tools, t0, t1, synthetic in profiles():
            family = model != "RF1000"
            active = {t0} if tools == 1 else {t0, t1}
            expected = dict(MAINS=family, WHITE=25 not in active, RGB=family,
                            FET1=family and 33 not in active,
                            FET2=family and 32 not in active,
                            FET3=family and synthetic,
                            CASEFAN=family and not synthetic)
            flags = [f"-DMOTHERBOARD=DEVICE_TYPE_{model}", f"-DNUM_EXTRUDER={tools}",
                     f"-DEXT0_EXTRUDER_COOLER_PIN={t0}", f"-DEXT1_EXTRUDER_COOLER_PIN={t1}",
                     "-D__AVR_ATmega2560__=1"]
            flags += [f"-DEXPECT_{key}={int(value)}" for key,value in expected.items()]
            if synthetic:
                flags.append("-DTEST_X45_ACCESSORY")
            subprocess.run(["g++", "-std=c++11", "-I", str(SRC), *flags,
                            str(source), "-o", str(binary)], check=True)
            subprocess.run([str(binary)], check=True)
            count += 1
    assert count == 50
    print(f"CU-004: {count} independent role/actual-source command profiles passed")

if __name__ == "__main__":
    run()
