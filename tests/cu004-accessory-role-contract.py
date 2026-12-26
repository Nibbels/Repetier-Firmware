#!/usr/bin/env python3
"""CU-004: independent accessory role/command oracle, using actual source.

This is a foreground host replay, not an electrical/PWM/IRQ proof.
Ports and CaseFan are recorded owner seams; their real implementations have
rgb-lighting.py, hotend-coolers.py, case-fan.py and x45-measured-control.py replays.
"""
import pathlib
import re
import subprocess
import tempfile

SRC = pathlib.Path(__file__).resolve().parents[1] / "Repetier"

def span(name, start, end):
    source = (SRC / name).read_text()
    first = source.index(start)
    return source[first:source.index(end, first)]

owner = span("RF.cpp", "namespace AccessoryOutputs {", "} // namespace AccessoryOutputs") + "}\n"
light = span("GCodeThermal.cpp", "void setCaseLight(", "\n#if MOTHERBOARD == DEVICE_TYPE_RF2000")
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
#include "AccessoryOutputs.h"
#include "Lighting.h"
#include "CaseFan.h"
#include "EepromZoneHostAccess.h"
#include "EepromZoneValidation.h"
#include "EepromZoneDefaults.h"

using Event = std::pair<int,int>;
std::vector<Event> gpio, stores;
int lightInit=0, lightCut=0, lightSet=0, caseCuts=0, caseModeChanges=0, syntax=0;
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
bool available() { return EXPECT_RGB; }
void initialize() { ++lightInit; }
void cutForReset() { ++lightCut; }
void set(Color c) { ++lightSet; lightOn=c.r||c.g||c.b; }
}
namespace CaseFan {
bool demand=false;
bool coolingRequested(){return demand;}
Mode selected=Mode::Auto;
Mode mode() { return selected; }
void restoreMode(Mode mode) { selected=mode; }
void setMode(Mode mode) { selected=mode; ++caseModeChanges; WRITE(X45_PIN,mode==Mode::On); }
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
// Only the checked transport is modeled here. The actual field selection and
// admission in the actual accessory and case-fan setters are replayed below.
EepromZones::Field at(EepromZones::Field f,uint8_t delta) { return EepromZones::shifted(f,delta); }
bool persist(EepromZones::Patch p) {
    assert(p.width==1 && p.pos>=0x0AE3 && p.pos<=0x0AE7 && p.bits<=(p.pos==0x0AE7?1U:2U));
    stores.emplace_back(p.pos-0x0AE3,p.bits); return true;
}
static void clearObservations() {
    gpio.clear(); stores.clear(); report.clear(); error.clear();
    syntax=lightSet=caseCuts=caseModeChanges=lightCut=lightInit=0;
}
static_assert(X19_PIN==25, "independent X19 map");
static_assert(OUTPUT_230V_PIN==(EXPECT_MAINS?3:-1), "independent mains map");
static_assert(X42_PIN==(EXPECT_MAINS?33:-1), "independent X42 map");
static_assert(X44_PIN==(EXPECT_MAINS?32:-1), "independent X44 map");
static_assert(X45_PIN==(EXPECT_MAINS?58:-1), "independent X45 map");
static_assert(bool(X19_IS_ACCESSORY)==bool(EXPECT_X19), "X19 role");
static_assert(bool(FET1_IS_ACCESSORY)==bool(EXPECT_FET1), "FET1 role");
static_assert(bool(FET2_IS_ACCESSORY)==bool(EXPECT_FET2), "FET2 role");
static_assert(bool(X45_IS_CASE_FAN)==bool(EXPECT_CASEFAN), "CaseFan role");

"""

# The lighting block has only individual production writers. Use the same
# host-only projection as the storage replay to observe restored owner state.
# The decoder, factory provider and individual store methods are production.
encode = span(SRC.parent / "tests" / "eeprom-storage.cpp", "    case Ports: {", "    case PartFan:")
decode = span("EepromZoneLive.cpp", "    case Ports:\n", "    case PartFan:")
store = span("EepromZoneRuntime.cpp", "void EEPROM::storeCaseLight(", "void EEPROM::storeScanPoint(")
case_fan_action = span("Ui.h", "constexpr int UI_ACTION_CASE_FAN =", "\n") + "\n"
fet3_label = span("Communication.cpp", "FSTRINGVALUE(Com::tEPRFET3Mode", "\n") + "\n"
# CU-068: keep the actual accessory records and compile the actual Ports list.
# Restart is a separate action page, not a member of this submenu.
menu = span("UiMenu.h", "#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2\nUI_MENU_ACTIONCOMMAND(ui_menu_toggle_230V_output", "UI_MENU_ACTION4(ui_menu_restart_ack")
menu += span("UiMenu.h", "#if X19_IS_ACCESSORY || X45_IS_CASE_FAN", "/** \\brief Fan menu */")
actions = span("UiActions.cpp", "    case UI_ACTION_LIGHTS_ONOFF: {", "    case UI_ACTION_PREHEAT_A:")
extra = r"""
using EepromZones::Field;
using EepromZones::Patch;
""" + store + r"""
static bool encodeLighting(uint8_t* data) {
    using namespace EepromZones;
    BlockEncoder w(EepromZones::Ports,data,5);
    switch (EepromZones::Ports) {
""" + encode + r"""
    default: return false;
    }
    return w.complete();
}
static bool applyLighting(const uint8_t* data) {
    using namespace EepromZones;
    BlockDecoder d(EepromZones::Ports,data,5);
    switch (EepromZones::Ports) {
""" + decode + r"""
    default: return false;
    }
    return d.good();
}
static bool factoryLighting(uint8_t* data) {
    return EepromZones::FactoryDefaults(1.0f,5)(EepromZones::Ports,data,5);
}
enum { UI_ACTION_LIGHTS_ONOFF=1, UI_ACTION_230V_OUTPUT, UI_ACTION_X19_OUTPUT=2000,
       UI_ACTION_FET1_OUTPUT, UI_ACTION_FET2_OUTPUT };
""" + case_fan_action + r"""
namespace Com { extern const char* tEPRFET3Mode; }
#define FSTRINGVALUE(name,text) const char* name=text;
""" + fet3_label + r"""
#undef FSTRINGVALUE
#define UI_MENU_ACTIONCOMMAND(name,text,action) static const int name=action;
#define UI_MENU(name,items) static const int* const name##_entries[]=items;
""" + menu + r"""
#undef UI_MENU
#undef UI_MENU_ACTIONCOMMAND
static bool panelAction(int action) {
    switch(action) {
""" + actions + r"""
    default: return false;
    }
    return true;
}
"""
# Qualify the actual source with the Ports block ID unambiguously scoped
# (the production live functions are in namespace EepromZones).
extra = extra.replace("case Ports:", "case EepromZones::Ports:")

# Preserve the legacy placeholder contract even for a hidden family FET menu.
# These snippets intentionally test the existing display semantics, not a new
# availability rule. The full formatter remains covered by ui-formatter-fields.
format_light = span("UiFormatting.cpp", "        case 'l': {", "        case 'm': {")
format_family = span("UiFormatting.cpp", "#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2\n            if (c2 == 'u')", "            // Only configured hotends and the bed are heater fields.")
extra += r"""
static std::string formatAccessory(char c1,char c2) {
    std::string value;
    const char* ui_text_on="on";
    const char* ui_text_off="off";
    auto addStringP=[&](const char* text){value+=text;};
    switch(c1) {
""" + format_light + r"""
    case 'o': {
""" + format_family + r"""
        break;
    }
    default: break;
    }
    return value;
}
"""

body = r"""
using namespace AccessoryOutputs;
#if EXPECT_MAINS
static void verifyFet(int channel,int pin,bool accessory,bool cooler,
                      const char* label) {
    for(long s : {0L,1L,-1L,255L}) {
        clearObservations();
        GCode c{channel,s,3300,true,true};
        setAccessoryFet(&c);
        assert(!syntax);
        if(cooler) {
            assert(error=="M3300: output used by hotend cooler\n");
            assert(gpio.empty() && stores.empty() && report.empty());
        } else if(accessory) {
            assert(error.empty());
            assert((gpio==std::vector<Event>{{pin,s!=0}}));
            assert(report==std::string(label)+(s?" on\n":" off\n"));
            assert((stores==std::vector<Event>{{channel,s!=0}}));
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
static void verifyPersistenceAndPanel() {
    using EepromZones::HostAccess;
    using EepromZones::hostAccess;
    static_assert(EepromZones::address(Field::F_RF_X19_MODE)==0x0AE3, "X19");
    static_assert(EepromZones::address(Field::F_RF_FET1_MODE)==0x0AE4, "X42");
    static_assert(EepromZones::address(Field::F_RF_FET2_MODE)==0x0AE5, "X44");
    static_assert(EepromZones::address(Field::F_RF_FET3_MODE)==0x0AE6, "X45");
    static_assert(EepromZones::address(Field::F_RF_CASE_LIGHT_MODE)==0x0AE7, "light");
    assert(EepromZones::length(EepromZones::Ports)==5);
    const bool roles[]={EXPECT_X19,EXPECT_FET1,EXPECT_FET2,EXPECT_CASEFAN};
    const int pins[]={25,33,32,58};
    const char fields[]={'9','l','n','c'};
    uint8_t bytes[5]={};
    assert(factoryLighting(bytes));
    assert(!bytes[0] && !bytes[1] && !bytes[2] && bytes[3]==(EXPECT_CASEFAN?2:0) && !bytes[4]);
    assert(std::string(Com::tEPRFET3Mode)=="X45 0=off 1=on 2=auto");
    for(int pos=0x0A60;pos<=0x0A7F;++pos) {
        assert(!EepromZones::fieldWidth(pos));
        assert(hostAccess(pos,0)==HostAccess::Unknown);
    }
    std::vector<int> expected,menuItems;
    if(EXPECT_MAINS)expected.push_back(UI_ACTION_230V_OUTPUT);
    if(EXPECT_RGB)expected.push_back(UI_ACTION_LIGHTS_ONOFF);
    for(int channel=0;channel<4;++channel) {
        if(roles[channel])expected.push_back(UI_ACTION_X19_OUTPUT+channel);
        const auto expectedAccess=(!EXPECT_MAINS && channel)?HostAccess::Unknown:
            roles[channel] && channel!=3?HostAccess::Writable:HostAccess::ReadOnly;
        assert(hostAccess(0x0AE3+channel,0)==expectedAccess);
        assert(hostAccess(0x0AE3+channel,1)==HostAccess::Unknown);
        for(unsigned v=0;v<=255;++v) {
            uint8_t candidate[5]={};candidate[channel]=v;
            bool valid=(v==0 || (roles[channel] && v<=2));
            assert(EepromZones::validBlock(EepromZones::Ports,candidate,5)==valid);
            clearObservations();
            EEPROM::storePortMode(channel,v);
            if(valid && roles[channel])assert((stores==std::vector<Event>{{channel,int(v)}}));
            else assert(stores.empty());
            if(valid) {
                uint8_t out[5]={};
                assert(applyLighting(candidate) && encodeLighting(out));
                assert(!memcmp(out,candidate,5) && gpio.empty());
            }
        }
        uint8_t zero[5]={}; assert(applyLighting(zero));
        for(unsigned value:{2u,1u,0u}) {
            clearObservations();
            assert(panelAction(UI_ACTION_X19_OUTPUT+channel)==roles[channel]);
            if(roles[channel]) {
                assert((stores==std::vector<Event>{{channel,int(value)}}));
                assert((gpio==std::vector<Event>{{pins[channel],value==1}}));
                assert(formatAccessory(channel?'o':'l',fields[channel])==
                       (value==2?"Auto":value==1?"on":"off"));
                if(channel<3) {
                    gpio.clear();applyAuto(true);
                    if(value==2)assert((gpio==std::vector<Event>{{pins[channel],1}}));
                    else assert(gpio.empty());
                }else assert(caseModeChanges==1);
            } else assert(stores.empty() && gpio.empty());
        }
    }
#if EXPECT_MAINS || EXPECT_X19
    for(auto entry:ui_menu_ports_entries){assert(entry);menuItems.push_back(*entry);}
#endif
    assert(menuItems==expected);
    clearObservations();
    EEPROM::storePortMode(4,1);assert(stores.empty());
    stage(Output::CaseLight,0);
    assert(panelAction(UI_ACTION_LIGHTS_ONOFF));
    if(EXPECT_RGB) {
        assert(state(Output::CaseLight)==1 && lightSet==1 && lightOn);
        assert((stores==std::vector<Event>{{4,1}}));
        assert(formatAccessory('l','o')=="on");
    }else assert(state(Output::CaseLight)==0 && !lightSet && stores.empty());
    assert(gpio.empty());
    clearObservations();
    assert(panelAction(UI_ACTION_230V_OUTPUT)==bool(EXPECT_MAINS));
    if(EXPECT_MAINS) {
        assert((gpio==std::vector<Event>{{3,1}}));
        assert(formatAccessory('o','u')=="on");
    }else assert(gpio.empty());
    assert(stores.empty());
    clearObservations();
}
int main() {
    verifyPersistenceAndPanel();
    clearObservations();
    std::vector<Event> expected;
#if EXPECT_X19
    stage(Output::X19,1);
    expected.emplace_back(25,2);expected.emplace_back(25,1);
#endif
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
    if(EXPECT_RGB) {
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
    verifyFet(1,33,EXPECT_FET1,!EXPECT_FET1,"24V X42 FET1");
    verifyFet(2,32,EXPECT_FET2,!EXPECT_FET2,"24V X44 FET2");
    verifyFet(3,58,false,false,"retired X45 command");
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
#if EXPECT_X19
    expected.emplace_back(25,0);
#endif
#if EXPECT_MAINS
    expected.emplace_back(3,0);
#endif
#if EXPECT_FET1
    expected.emplace_back(33,0);
#endif
#if EXPECT_FET2
    expected.emplace_back(32,0);
#endif
#if EXPECT_CASEFAN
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
            yield model, 1, t0, -1
            for t1 in choices:
                yield model, 2, t0, t1
        # A dormant T1 configuration must not reserve an active accessory.
        yield model, 1, -1, 33 if family else 25

def inventory():
    # Report the full maintained production tree, including distinct physical
    # cooler-conflict, reset and GPIO writers. Only a duplicated *accessory*
    # admission expression is forbidden; positive cooler checks have their
    # separate host-error and profile-identity meanings.
    role = re.compile(r"\b(?:X(?:19|42|44|45)_PIN|OUTPUT_230V_PIN|X45_IS_CASE_FAN|X19_IS_ACCESSORY|FET[12]_IS_ACCESSORY)\b|AccessoryOutputs::|Lighting::available")
    duplicate = re.compile(r"!\s*HOTEND_COOLER_USES_PIN\s*\(\s*X(?:19|42|44|45)_PIN\s*\)")
    count = 0
    for path in sorted(SRC.rglob("*")):
        if path.suffix not in (".h", ".cpp", ".ino") or not path.is_file():
            continue
        count += 1
        source = path.read_text()
        hits = [str(n) for n, line in enumerate(source.splitlines(), 1) if role.search(line)]
        if hits:
            print(f"CU-004 inventory {path.relative_to(SRC)}: {','.join(hits)}")
        if path.name != "Pins.h":
            assert not duplicate.search(source), f"non-catalogue accessory guard: {path}"
    print(f"CU-004 inventory: {count} maintained production sources inspected")

def run():
    inventory()
    count = 0
    with tempfile.TemporaryDirectory() as tmp:
        source = pathlib.Path(tmp) / "replay.cpp"
        binary = pathlib.Path(tmp) / "replay"
        source.write_text(prefix + owner + "\n" + light + "\n" + fet + "\n" + extra + "\n" + body)
        for model, tools, t0, t1 in profiles():
            family = model != "RF1000"
            active = {t0} if tools == 1 else {t0, t1}
            expected = dict(MAINS=family, X19=25 not in active, RGB=family,
                            FET1=family and 33 not in active,
                            FET2=family and 32 not in active,
                            CASEFAN=family)
            flags = [f"-DMOTHERBOARD=DEVICE_TYPE_{model}", f"-DNUM_EXTRUDER={tools}",
                     f"-DEXT0_EXTRUDER_COOLER_PIN={t0}", f"-DEXT1_EXTRUDER_COOLER_PIN={t1}",
                     "-D__AVR_ATmega2560__=1"]
            flags += [f"-DEXPECT_{key}={int(value)}" for key,value in expected.items()]
            subprocess.run(["g++", "-std=c++11", "-I", str(SRC), *flags,
                            str(source), "-o", str(binary)], check=True)
            subprocess.run([str(binary)], check=True)
            count += 1
    assert count == 49
    print(f"CU-004: {count} independent role/actual-source command, panel, display and EEPROM profiles passed")

if __name__ == "__main__":
    run()
