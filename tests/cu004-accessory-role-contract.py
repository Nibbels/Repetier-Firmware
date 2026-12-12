#!/usr/bin/env python3
"""CU-004: independent accessory role/command oracle, using actual source.

This is a foreground host replay, not an electrical/PWM/IRQ proof.
Lighting and CaseFan are recorded owner seams; their real implementations have
rgb-lighting.py, hotend-coolers.py, case-fan.py and x45-cooldown.py replays.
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
#include "EepromZoneHostAccess.h"
#include "EepromZoneValidation.h"

using Event = std::pair<int,int>;
std::vector<Event> gpio, stores;
int lightInit=0, lightCut=0, lightSet=0, caseOverrides=0, caseCuts=0, caseModeChanges=0, syntax=0;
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
bool automaticEnabled=true;
bool enabled() { return automaticEnabled; }
void restoreEnabled(bool on) { automaticEnabled=on; }
void setEnabled(bool on) { automaticEnabled=on; ++caseModeChanges; WRITE(X45_PIN,on); }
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
// Only the checked transport is modeled here. The actual field selection and
// admission in the actual accessory and case-fan setters are replayed below.
EepromZones::Field at(EepromZones::Field f,uint8_t delta) { return EepromZones::shifted(f,delta); }
bool persist(EepromZones::Patch p) {
    assert(p.width==1 && p.pos>=0x0A63 && p.pos<=0x0A66 && p.bits<=1);
    stores.emplace_back(p.pos-0x0A63,p.bits); return true;
}
static void clearObservations() {
    gpio.clear(); stores.clear(); report.clear(); error.clear();
    syntax=lightSet=caseOverrides=caseCuts=caseModeChanges=lightCut=lightInit=0;
}
static_assert(X19_PIN==25, "independent X19 map");
static_assert(OUTPUT_230V_PIN==(EXPECT_MAINS?3:-1), "independent mains map");
static_assert(X42_PIN==(EXPECT_MAINS?33:-1), "independent X42 map");
static_assert(X44_PIN==(EXPECT_MAINS?32:-1), "independent X44 map");
static_assert(X45_PIN==(EXPECT_MAINS?58:-1), "independent X45 map");
static_assert(bool(X19_IS_CASE_LIGHT)==bool(EXPECT_WHITE), "X19 role");
static_assert(bool(FET1_IS_ACCESSORY)==bool(EXPECT_FET1), "FET1 role");
static_assert(bool(FET2_IS_ACCESSORY)==bool(EXPECT_FET2), "FET2 role");
static_assert(bool(FET3_IS_ACCESSORY)==bool(EXPECT_FET3), "FET3 role");
static_assert(bool(X45_IS_CASE_FAN)==bool(EXPECT_CASEFAN), "CaseFan role");
// Nonzero fixture defaults expose erroneous encoding of cooler-owned fields.
#if EXPECT_MAINS
#undef FET1_DEFAULT_ON
#undef FET2_DEFAULT_ON
#undef FET3_DEFAULT_ON
#define FET1_DEFAULT_ON 1
#define FET2_DEFAULT_ON 1
#define FET3_DEFAULT_ON 1
#endif
"""

# The lighting block has only individual production writers. Use the same
# host-only projection as the storage replay to observe restored owner state.
# The decoder, factory provider and individual store methods are production.
encode = span(SRC.parent / "tests" / "eeprom-storage.cpp", "    case Lighting: {", "    case PartFan:")
decode = span("EepromZoneLive.cpp", "    case Lighting:\n", "    case PartFan:")
factory = span("EepromZoneDefaults.h", "        case Lighting: {", "#define EEPROM_FACTORY_PartFan")
store = span("EepromZoneRuntime.cpp", "void EEPROM::storeCaseLight(", "void EEPROM::storeDigitCompensation(")
case_fan_action = span("Ui.h", "constexpr int UI_ACTION_CASE_FAN =", "\n") + "\n"
fet3_label = span("Communication.cpp", "#if X45_IS_CASE_FAN\nFSTRINGVALUE(Com::tEPRFET3Mode", "\n#endif") + "\n#endif\n"
# CU-068: keep the actual accessory records and compile the actual Ports list.
# Restart is a separate action page, not a member of this submenu.
menu = span("UiMenu.h", "#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2\nUI_MENU_ACTIONCOMMAND(ui_menu_toggle_230V_output", "UI_MENU_ACTION4(ui_menu_restart_ack")
menu_end = "UI_MENU(ui_menu_ports,UI_MENU_PORTS)"
menu += span("UiMenu.h", "#define UI_MENU_PORTS ", menu_end) + menu_end + "\n"
actions = span("UiActions.cpp", "    case UI_ACTION_LIGHTS_ONOFF: {", "#endif // MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2") + "#endif\n"
extra = r"""
using EepromZones::Field;
using EepromZones::Patch;
""" + store + r"""
static bool encodeLighting(uint8_t* data) {
    using namespace EepromZones;
    BlockEncoder w(EepromZones::Lighting,data,4);
    switch (EepromZones::Lighting) {
""" + encode + r"""
    default: return false;
    }
    return w.complete();
}
static bool applyLighting(const uint8_t* data) {
    using namespace EepromZones;
    BlockDecoder d(EepromZones::Lighting,data,4);
    switch (EepromZones::Lighting) {
""" + decode + r"""
    default: return false;
    }
    return d.good();
}
static bool factoryLighting(uint8_t* data) {
    using namespace EepromZones;
    BlockEncoder w(EepromZones::Lighting,data,4);
    switch (EepromZones::Lighting) {
""" + factory + r"""
    default: return false;
    }
    return w.complete();
}
enum { UI_ACTION_LIGHTS_ONOFF=1, UI_ACTION_230V_OUTPUT, UI_ACTION_FET1_OUTPUT, UI_ACTION_FET2_OUTPUT };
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
# Qualify the actual source with the Lighting block ID unambiguously scoped
# (the production live functions are in namespace EepromZones).
extra = extra.replace("case Lighting:", "case EepromZones::Lighting:")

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
static void verifyPersistenceAndPanel() {
    using EepromZones::HostAccess;
    using EepromZones::hostAccess;
    static_assert(EepromZones::address(Field::F_RF_CASE_LIGHT_MODE)==0x0A63, "case light address");
    static_assert(EepromZones::address(Field::F_RF_FET1_MODE)==0x0A64, "FET1 address");
    static_assert(EepromZones::address(Field::F_RF_FET2_MODE)==0x0A65, "FET2 address");
    static_assert(EepromZones::address(Field::F_RF_FET3_MODE)==0x0A66, "FET3 address");
    assert(EepromZones::length(EepromZones::Lighting)==4);
    const bool roles[]={true,EXPECT_FET1,EXPECT_FET2,EXPECT_FET3};
    uint8_t bytes[4]={};
    // Check actual semantic validation across every possible single-field byte.
    for(int channel=0;channel<=3;++channel) {
        uint8_t candidate[4]={};
        for(int value=0;value<=255;++value) {
            candidate[channel]=value;
            assert(EepromZones::validBlock(EepromZones::Lighting,candidate,4)==
                   (value<=((roles[channel] || (channel==3 && EXPECT_CASEFAN))?1:0)));
        }
    }
    assert(factoryLighting(bytes));
    assert(bytes[0]==CASE_LIGHTS_DEFAULT_ON);
    for(int channel=1;channel<=3;++channel)assert(bytes[channel]==roles[channel]);
    assert(std::string(Com::tEPRFET3Mode)==(EXPECT_CASEFAN
        ?"X45 case fan default [0=auto 1=off]":"24V X45 default [0=off 1=on]"));
    for(int channel=0;channel<=3;++channel) {
        const auto expectedAccess=roles[channel]?HostAccess::Writable:
            (EXPECT_MAINS?HostAccess::ReadOnly:HostAccess::Unknown);
        assert(hostAccess(0x0A63+channel,0)==expectedAccess);
        assert(hostAccess(0x0A63+channel,1)==HostAccess::Unknown);
    }
    clearObservations();
    for(int channel=0;channel<=4;++channel) {
        EEPROM::storeFet(channel,true);
        if(channel>=1 && channel<=3 && roles[channel]) {
            assert((stores==std::vector<Event>{{channel,1}}));
            stores.clear();
        }else assert(stores.empty());
    }
    for(bool on : {false,true}) {
        EEPROM::storeCaseFanEnabled(on);
        if(EXPECT_CASEFAN)assert((stores==std::vector<Event>{{3,!on}}));
        else assert(stores.empty());
        assert(gpio.empty() && !caseModeChanges);
        stores.clear();
    }
    // The existing zero byte means Auto, while 1 is the new saved Off mode.
    // Exercise the real record providers independently of the panel action.
#if EXPECT_CASEFAN
    for(uint8_t raw : {uint8_t(0),uint8_t(1)}) {
        assert(factoryLighting(bytes));
        bytes[3]=raw;
        CaseFan::restoreEnabled(raw!=0); // contrary to the stored preference
        assert(applyLighting(bytes));
        assert(CaseFan::enabled()==(raw==0));
        assert(encodeLighting(bytes) && bytes[3]==raw);
        assert(gpio.empty() && stores.empty() && !caseModeChanges);
    }
    assert(factoryLighting(bytes) && bytes[3]==0);
    assert(applyLighting(bytes) && CaseFan::enabled());
#endif
    stage(Output::CaseLight,7);
#if EXPECT_MAINS
    stage(Output::Fet1,9); stage(Output::Fet2,9);
#endif
#if EXPECT_FET3
    stage(Output::Fet3,9);
#endif
    assert(encodeLighting(bytes));
    assert(bytes[0]==7);
    for(int channel=1;channel<=3;++channel)assert(bytes[channel]==(roles[channel]?9:0));
    const uint8_t input[]={11,12,13,14};
    assert(applyLighting(input));
    assert(static_cast<uint8_t>(state(Output::CaseLight))==11);
#if EXPECT_MAINS
    assert(state(Output::Fet1)==(EXPECT_FET1?12:9));
    assert(state(Output::Fet2)==(EXPECT_FET2?13:9));
#endif
#if EXPECT_FET3
    assert(state(Output::Fet3)==14);
#endif
    assert(gpio.empty() && stores.empty() && !lightSet);
    assert(formatAccessory('l','o')=="on");
#if EXPECT_MAINS
    stage(Output::Mains,1);
    assert(formatAccessory('o','u')=="on");
    assert(formatAccessory('o','l')=="on");
    assert(formatAccessory('o','n')=="on");
    stage(Output::Mains,0); stage(Output::Fet1,0); stage(Output::Fet2,0);
    assert(formatAccessory('o','u')=="off");
    assert(formatAccessory('o','l')=="off");
    assert(formatAccessory('o','n')=="off");
#else
    assert(formatAccessory('o','u').empty());
    assert(formatAccessory('o','l').empty());
    assert(formatAccessory('o','n').empty());
#endif
    stage(Output::CaseLight,0);
    assert(formatAccessory('l','o')=="off");
    std::vector<int> menu, expected;
    if(EXPECT_MAINS)expected.push_back(UI_ACTION_230V_OUTPUT);
    expected.push_back(UI_ACTION_LIGHTS_ONOFF);
    if(EXPECT_FET1)expected.push_back(UI_ACTION_FET1_OUTPUT);
    if(EXPECT_FET2)expected.push_back(UI_ACTION_FET2_OUTPUT);
    if(EXPECT_CASEFAN)expected.push_back(UI_ACTION_CASE_FAN);
    for(auto entry:ui_menu_ports_entries){assert(entry);menu.push_back(*entry);}
    assert(menu==expected);
    stage(Output::CaseLight,0);
    assert(panelAction(UI_ACTION_LIGHTS_ONOFF)); // intentionally visible even with no light
    if(EXPECT_WHITE || EXPECT_RGB) {
        assert(state(Output::CaseLight)==1 && lightSet==1 && lightOn);
        assert((stores==std::vector<Event>{{0,1}}));
    }else assert(state(Output::CaseLight)==0 && !lightSet && stores.empty());
    clearObservations();
#if EXPECT_MAINS
    stage(Output::Mains,0);
#endif
    assert(panelAction(UI_ACTION_230V_OUTPUT)==bool(EXPECT_MAINS));
    if(EXPECT_MAINS)assert((gpio==std::vector<Event>{{3,1}}));
    else assert(gpio.empty());
    assert(stores.empty());
    clearObservations();
#if EXPECT_MAINS
    stage(Output::Fet1,0); stage(Output::Fet2,0);
#endif
    for(int channel=1;channel<=2;++channel) {
        assert(panelAction(channel==1?UI_ACTION_FET1_OUTPUT:UI_ACTION_FET2_OUTPUT)==roles[channel]);
        if(roles[channel]) {
            assert((stores==std::vector<Event>{{channel,1}}));
            assert((gpio==std::vector<Event>{{channel==1?33:32,1}}));
        }else assert(gpio.empty() && stores.empty());
        clearObservations();
    }
    // Actual panel dispatch toggles the permission and saves its inverse;
    // the CaseFan seam records GPIO requests (owner timing is tested separately).
    CaseFan::restoreEnabled(true);
    for(bool expectedEnabled : {false,true}) {
        assert(panelAction(UI_ACTION_CASE_FAN)==bool(EXPECT_CASEFAN));
        if(EXPECT_CASEFAN) {
            assert(CaseFan::enabled()==expectedEnabled && caseModeChanges==1);
            assert((gpio==std::vector<Event>{{58,expectedEnabled}}));
            assert((stores==std::vector<Event>{{3,!expectedEnabled}}));
            assert(formatAccessory('o','c')==(expectedEnabled?"Auto":"off"));
        }else {
            assert(gpio.empty() && stores.empty() && !caseModeChanges);
            assert(formatAccessory('o','c').empty());
        }
        clearObservations();
    }
}
int main() {
    verifyPersistenceAndPanel();
    clearObservations();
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

def inventory():
    # Report the full maintained production tree, including distinct physical
    # cooler-conflict, reset and GPIO writers. Only a duplicated *accessory*
    # admission expression is forbidden; positive cooler checks have their
    # separate host-error and profile-identity meanings.
    role = re.compile(r"\b(?:X(?:19|42|44|45)_PIN|OUTPUT_230V_PIN|X45_IS_CASE_FAN|X19_IS_CASE_LIGHT|FET[123]_IS_ACCESSORY)\b|AccessoryOutputs::|Lighting::available")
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
    print(f"CU-004: {count} independent role/actual-source command, panel, display and EEPROM profiles passed")

if __name__ == "__main__":
    run()
