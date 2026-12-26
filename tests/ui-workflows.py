#!/usr/bin/env python3
"""Task0009: actual panel preheat rendering, dispatch and offset persistence.

Extract focused production functions/branches, not a second implementation.
Native flash pointers and an in-memory EEPROM/LCD replace physical AVR devices.
The menu tree, filters and geometry come from the firmware. Preheat fields
are rendered exactly; unrelated dynamic fields are stubbed only in the
visibility replay. Actions are recorded at the navigation boundary.
"""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import sys
sys.dont_write_bytecode = True  # Preserve the exact CI checkout.
from fixtures.pid_menu_context import resolver_source, menu_records


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start + len(first))]


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    def read(name):
        return (fw / name).read_text(encoding="utf-8")
    header, menu, ui = read("Ui.h"), read("UiMenu.h"), read("Ui.cpp")
    fmt, act, settings, epr = (read(n) for n in
        ("UiFormatting.cpp", "UiActions.cpp", "UiSettings.cpp", "EepromZoneRuntime.cpp"))
    defs = "\n".join(read(n) for n in
        ("Configuration.h", "HAL.h", "Ui.h", "UiLang.h"))
    macros = "\n".join(re.findall(
        r"^#define (?:PREHEAT_\w+|EEPROM_OFFSET|Z_OFFSET_(?:BUTTON|MENU)_STEPS|UI_ACTION_PREHEAT_\w+|UI_ACTION_RF_HEAT_BED_(?:UP|DOWN)|UI_SET_(?:MIN|MAX)_\w+_TEMP|MAX_ROOM_TEMPERATURE|UI_ACTION_ZOFFSET|UI_ACTION_(?:RF_RESET_ACK|STOP_ACK|RESTORE_DEFAULTS|CHOOSE_PID_ROBUST|CHOOSE_PID_DYNAMIC))\s+[^\n]+",
        defs, re.M))
    # The full menu table needs all action IDs (the original focused replay
    # extracted only the IDs it invoked). Preserve the actual masks and labels.
    macros += "\n" + "\n".join(re.findall(r"^constexpr int (?:UI_ACTION_\w+|UI_FLAG_SLOW_ACTION_RUNNING|UI_FLAG_HOMING) = \d+;", header, re.M))
    # Match the compiled edit IDs against the actual confirmation switch.
    finish = section(settings, "void UIDisplay::finishAction(", "} // finishAction")
    cases = re.findall(r"^\s*case (UI_ACTION_\w+):", finish, re.M)
    assert len(cases) == 6 and len(re.findall(r"^\s*case\s+", finish, re.M)) == len(cases)
    assert "default:" not in finish
    macros += "\nconst std::set<int> finishIds={" + ",".join(cases) + "};\n"
    macros += "\n#include \"UiInfoPages.h\"\n#include \"DisplayModes.h\"\n#include \"PartFanControl.h\"\n#include \"UiLang.h\"\n#define MAX_MENU_LEVELS 6\n#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER + 1)\n"
    macros += "\n" + section(read("Extruder.h"), "class ToolOffsets {", "class Extruder;")
    geometry = section(header, "#define UI_ROWS 4", "// Menu record kinds")
    # Both character ROMs (only the cursor glyphs are relevant).
    rom = re.search(r"#if MOTHERBOARD == DEVICE_TYPE_RF1000[^\n]*\n((?:#define CHAR_\w+[^\n]*\n)+)", read("UiLang.h"))[1] + "#else\n" + re.search(r"#else // RF2000 family LCD character ROM\n((?:#define CHAR_\w+[^\n]*\n)+)", read("UiLang.h"))[1]
    # Keep the actual source condition rather than assigning UI_COLS directly.
    macros += "\n" + geometry + "\n#if MOTHERBOARD == DEVICE_TYPE_RF1000\n" + rom + "#endif\n"
    macros += "\n" + section(header, "#if UI_COLS == 16", "\n#define UI_STATUS(status)") + "\n"
    # Exactly two tune actions, shared menu mapped to the selected heater in settings.
    pid_menu = next(line for line in menu.splitlines() if line.startswith("#define UI_MENU_PID_CHOOSE_ENTRIES "))
    assert pid_menu.count('ui_menu_pid_choose_robust') == 1
    assert pid_menu.count('ui_menu_pid_choose_dynamic') == 1
    for obsolete in ('lesserintegral', 'classicpid', 'tyreus_lyben', 'someovershoot'):
        assert obsolete not in pid_menu.lower()
    # The independent cu022-autotune-contract.py replay tests the actual menu
    # confirmation-to-controller request, including all J mappings and action IDs.
    # Check the real parent menu links and Mod Menu page/key mapping (not a key electrical test).
    for name, entries in (
        ("UI_MENU_PREHEAT", ("&ui_menu_preheat_a_bed", "&ui_menu_preheat_a_hotend",
                            "&ui_menu_preheat_b_bed", "&ui_menu_preheat_b_hotend")),
        ("UI_MENU_PID_COND", ("&ui_menu_conf_preheat",)),
        ("UI_MENU_MAIN", ("&ui_menu_quick_preheat_a", "&ui_menu_quick_preheat_b")),
        ("UI_MENU_MAIN", ("UI_MENU_EXTRUDER_ENTRY", "UI_MENU_CONFIGURATION_ENTRY"))):
        match = re.search(r"^#define " + name + r" \{(?:\\\n|[^\n])+", menu, re.M)[0]
        for entry in entries:
            assert entry in match.replace("\\\n", ""), (name, entry)
    assert re.search(r"UI_MENU_LINK_FILTER\(ui_menu_conf_preheat,\s*UI_TEXT_PREHEAT_PROFILES,\s*ui_menu_preheat,\s*0,\s*MENU_MODE_BUSY\)", menu)
    assert re.search(r"UI_MENU_LINK\(ui_menu_main3,\s*UI_TEXT_EXTRUDER,\s*ui_menu_extruder\)", menu)
    assert re.search(r"UI_MENU_LINK\(ui_menu_main5,\s*UI_TEXT_CONFIGURATION,\s*ui_menu_configuration\)", menu)
    # SenseOffset retains only its force threshold and transient-offset limit.
    # The retired switch has no panel command or formatter left behind.
    assert "UI_ACTION_SENSEOFFSET_AUTOSTART" not in header + menu + act
    assert "UI_TEXT_SENSEOFFSET_AUTOSTART" not in defs + menu
    assert "%sa" not in defs + menu + fmt
    for key, action in (("E1", "UP"), ("E2", "DOWN")):
        assert f"if (!Gpio::Pin<ENABLE_KEY_{key}>::read()) {{ ++pressed; action = UI_ACTION_RF_HEAT_BED_{action}; }}" in ui
    assert "case ZOffset:break; // the selected external profile owns the live value" in read("EepromZoneLive.cpp")
    assert "BedMesh::adjustManualOffset(" in act
    assert "BedMesh::setManualOffset(" in settings

    parser = (section(fmt, "void UIDisplay::parse(", "// Format a complete placeholder")
              + section(fmt, "void UIDisplay::renderField(", "        case 'a':")
              + section(fmt, "        case 'H':", "        case 'e':")
              + section(fmt, "        case 'l':", "        case 'm':")
              + section(fmt, "        case 'm':", "        case 'M':")
              + "        case 'o': {\n#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2\n"
              + section(fmt, "            if (c2 == 'u') {", "            // Only configured hotends")
              + "            assert(visibilityRendering); if(col<UI_COLS)printCols[col++]='?'; break; }\n"
              + section(fmt, "        case 'i': {", "        case 'O':"))
    parser = parser.replace("    switch (c1) {", "    (void)allowMessageExpansion;\n    switch (c1) {")
    # AVR stores menu pointers in an unsigned int. The non-PIE host executable
    # has static menu addresses below INT_MAX; adapt only the pointer casts.
    ok = section(ui, "void UIDisplay::pushMenu(", "} // okAction") + "}\n"
    ok = ok.replace("menu[menuLevel] = men;", "menu[menuLevel] = static_cast<UIMenu*>(men);")
    generated = (
        section(fmt, "void UIDisplay::addInt(", "void UIDisplay::addStringP(")
        + section(fmt, "void UIDisplay::addStringP(", "FSTRINGVALUE(ui_text_on")
        + parser + "\n        default: assert(visibilityRendering); if (col < UI_COLS) printCols[col++]=\'?\'; break;\n    }\n}\n"
        + section(ui, "void UIDisplay::printRow(", "} // printRow") + "}\n"
        + section(ui, "bool UIMenuEntry::showEntry()", "} // showEntry") + "}\n"
        + resolver_source(fw)
        + ok
        + section(ui, "void UIDisplay::showMessage(", "void UIDisplay::scheduleMessageReturn(")
        + section(ui, "void UIDisplay::exitmenu()", "} // unlock") + "}\n"
        + section(ui, "void UIDisplay::adjustMenuPos()", "} // adjustMenuPos") + "}\n"
        + section(ui, "void UIDisplay::navigateMenuItems(", "} // nextPreviousAction") + "}\n"
        + section(ui, "void UIDisplay::refreshPage()", "} // renderNormalRow") + "}\n"
        + section(act, "void UIDisplay::zOffsetPlusAction()", "void UIDisplay::pressPlay()")
        + "void UIDisplay::mainSwitchCase(int action) { switch (action) {\n"
        + section(act, "    case UI_ACTION_OK: {", "    case UI_ACTION_BACK: {")
        + section(act, "    case UI_ACTION_NEXT:", "    case UI_ACTION_RIGHT:")
        + section(act, "    case UI_ACTION_PREVIOUS:", "    default:")
        + section(act, "    case UI_ACTION_RF_HEAT_BED_UP:", "    case UI_ACTION_RF_EXTRUDER_OUTPUT:")
        + section(act, "    case UI_ACTION_DISABLE_STEPPER:", "    case UI_ACTION_ACTIVE_EXTRUDER:")
        + section(act, "    case UI_ACTION_PREHEAT_A:\n", "    case UI_ACTION_DISABLE_STEPPER:")
        + section(act, "    case UI_ACTION_RF_SCAN_HEAT_BED:", "    case UI_ACTION_RF_OUTPUT_OBJECT:")
        + section(act, "#if X19_IS_ACCESSORY || FET1_IS_ACCESSORY || FET2_IS_ACCESSORY", "    case UI_ACTION_PREHEAT_A:")
        + "default: assert(false); } }\n"
        + "\n" + section(settings, "void UIDisplay::changeSwitchCase(", "// Actual setting changes")
        + "void UIDisplay::changeSetting(int action, int8_t increment) { switch(action) {\n"
        + section(settings, "    case UI_ACTION_RF_SET_Z_MESH_HEAT_BED:", "    case UI_ACTION_EMERGENCY_PAUSE_MIN:")
        + "#if NUM_EXTRUDER>1\n"
        + section(settings, "    case UI_ACTION_EXTRUDER_OFFSET_X:", "\n#endif")
        + "\n#endif\n"
        + section(settings, "    case UI_ACTION_ZOFFSET:", "    case UI_ACTION_HEATED_BED_TEMP:")
        + section(settings, "    case UI_ACTION_HEATED_BED_TEMP:", "#if NUM_EXTRUDER > 1\n    case UI_ACTION_EXTRUDER_OFFSET_X:")
        + section(settings, "    case UI_ACTION_PREHEAT_A_BED:", "    case UI_ACTION_ZOFFSET:")
        + section(settings, "    case UI_ACTION_MOTOR_IDLE:", "    case UI_ACTION_PRINT_ACCEL_X:")
        + "default: assert(false); } }\n"
        + "#if NUM_EXTRUDER > 1\nnamespace Printer {\n"
        + section(read("Printer.h"), "    static INLINE float getMaxExtruderOffsetMM(", "\n#endif")
        + "\n}\n#endif\n"
        + section(read("Printer.cpp"), "void Printer::updateXYTravelLimits()", "void Printer::updateDerivedParameter()")
        + "#if NUM_EXTRUDER > 1\n"
        + section(read("Extruder.cpp"), "__attribute__((noinline)) int32_t ToolOffsets::steps(", "\n#endif")
        + "\n" + section(epr, "void EEPROM::storeSecondaryToolOffset(", "\n#endif")
        + "\n#endif\n"
        + section(epr, "void EEPROM::storeFanDivisor(", "#if NUM_EXTRUDER > 1\nvoid EEPROM::storeSecondaryToolOffset(")
        + section(epr, "void EEPROM::storePreheatProfiles()", "void EEPROM::meshTransferFault(")
        + read("PreheatProfiles.cpp")[read("PreheatProfiles.cpp").index("bool PreheatProfiles::readStored("):]
    )
    # Compile the complete real tree, not synthetic copies of the filtered lists.
    menu_defs = menu.replace("(unsigned int)&entries", "(uintptr_t)&entries")
    menu_defs += "\n#define QUICK_WINDOW {&ui_menu_quick_preheat_a, &ui_menu_quick_preheat_b}\nUI_MENU(quick_window, QUICK_WINDOW)\n"
    # Compile the actual count helper at the inclusive limit and reject 256.
    count_helper = section(menu, "template<typename Entry, size_t Count>", "#define UI_TEXT4(")
    count_source = "#include <stdint.h>\n#include <stddef.h>\n" + count_helper
    count_cmd = [os.environ.get("CXX", "c++"), "-std=c++11", "-x", "c++", "-fsyntax-only", "-"]
    subprocess.run(count_cmd, input=count_source +
                   "\nconstexpr uint8_t entries[255] = {};\n"
                   "static_assert(uiMenuEntryCount(entries) == 255, \"inclusive limit\");\n",
                   text=True, check=True)
    oversized = subprocess.run(count_cmd, input=count_source +
                               "\nconstexpr uint8_t entries[256] = {};\n"
                               "constexpr auto count = uiMenuEntryCount(entries);\n",
                               text=True, capture_output=True)
    assert oversized.returncode != 0 and "Menu entry count must be 1..255" in oversized.stderr
    # Use the actual production record layout, not a duplicate host count field.
    menu_data = menu_records(fw)
    with TemporaryDirectory(prefix="rfx-ui-workflows-") as d:
        build = Path(d)
        guard = (section(header, "    bool menuHomingActive() const", "    bool maintenanceHoldCurrentLocked()")
                 + section(header, "    class ScopedActionExclusion {", "    void slowAction();"))
        delay = section(header, "    static constexpr millis_t menuAutoReturnDelayMs", "    millis_t autoReturnTime_")
        for name, text in (("panel-guard.inc", guard), ("menu-delay.inc", delay),
                           ("defs.inc", macros), ("firmware.inc", generated), ("menus.inc", menu_defs),
                           ("menu-data.inc", menu_data),
                           ("info-pages.inc", section(ui, "#define UI_INFO_PAGE_POINTER(", "// A request invalidates all rows."))):
            (build / name).write_text(text, encoding="utf-8")
        (build / "test.cpp").write_text(HARNESS, encoding="utf-8")
        # Test both single-tool printer settings in one build. Keep the dedicated cooler as a role guard.
        for board, columns, extruders, x44 in (("RF1000", 16, 1, False), ("RF2000", 20, 2, False),
                                              ("RF2000v2", 20, 2, False), ("RF2000", 20, 1, False),
                                              ("RF2000", 20, 1, True)):
            # BoardConfiguration resolves actual fitted profiles and pin-role
            # expressions. Only the supported cooler retrofit is overridden.
            features = ["-DEXT0_EXTRUDER_COOLER_PIN=" + ("32" if x44 else "-1"),
                        "-DEXT1_EXTRUDER_COOLER_PIN=-1"]
            exe = build / "test"
            subprocess.run([
                os.environ.get("CXX", "c++"), "-std=c++11", "-O1", "-Wall", "-Wextra", "-Werror",
                "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-pie", "-no-pie",
                "-I", str(build), "-I", str(fw), f"-DMOTHERBOARD=DEVICE_TYPE_{board}", f"-DEXPECTED_COLS={columns}",
                f"-DNUM_EXTRUDER={extruders}", *features,
                str(build / "test.cpp"), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=10, env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"})
            print(f"UI workflow replay: model {board}, {columns} columns, tools={extruders}, fixed X44={x44} PASS", flush=True)


HARNESS = r'''
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <type_traits>
#include <cmath>
#include "DirectPosition.h"
#define INLINE inline
using std::fabs;
#include <cstring>
#include <string>
#include <vector>
#include <set>
#include <limits>
#include "Constants.h"
#define __AVR_ATmega2560__ 1
#include "BoardConfiguration.h"
#include "CaseFan.h"
#include "AccessoryOutputs.h"
#include "DecimalDigits.h"
using millis_t = uint32_t;
#include "defs.inc"
#include "BedMesh.h"
#include "PreheatProfiles.h"
#include "MachineInactivity.h"
#include "ZOffset.h"
#include "BedTemperatureLimit.h"
#include "ThermalEmergencyPanel.h"
struct TemperatureController {
    static uint8_t commissionedBedCutoff(){return 0;}
    int ceiling, targetTemperatureC;
    float currentTemperatureC;
    int maximumTargetC() const { return ceiling; }
    // Fixture models setter publication; actual controller admission is
    // covered separately by the thermal, target-domain and fault replays.
    static constexpr bool isHeatingTarget(float target){return target>=MAX_ROOM_TEMPERATURE;}
    bool heatingRequested() const{return isHeatingTarget(targetTemperatureC);}
};
#define PROGMEM
#define PSTR(x) x
constexpr float scale = 80.0f * fixedZMicrosteps;
static_assert(UI_COLS == EXPECTED_COLS && UI_ROWS == 4, "panel geometry");
static_assert(Z_OFFSET_BUTTON_STEPS == 5, "transfer increment");
#include "EepromZonePatch.h"
constexpr unsigned offsetPos=EepromZones::address(EepromZones::Field::F_RF_Z_OFFSET);
constexpr unsigned sensePos=EepromZones::address(EepromZones::Field::F_RF_MOD_SENSEOFFSET_DIGITS);
constexpr unsigned preheatPos=EepromZones::address(EepromZones::Field::F_RF_PREHEAT_A_BED);
constexpr int bedMax=140;
TemperatureController heatedBedController{bedMax,0,0}, hotends[2]={{260,0,0},{245,0,0}};
TemperatureController* tempController[] = {&hotends[0],
#if NUM_EXTRUDER > 1
    &hotends[1],
#endif
    &heatedBedController};
namespace ThermalEmergency {
Ledger<NUM_EXTRUDER+1> faults;
const Ledger<NUM_EXTRUDER+1>& faultLedger() { return faults; }
bool liveTemperatureValid(uint8_t) { return false; }
}
float pgm_read_float(const float* p) { return *p; }
template<class T> T pgm_read_word(const T* p) { return *p; }
template<class T> uint8_t pgm_read_byte(const T* p) { return uint8_t(*p); }
namespace RMath { using std::max; template<class A, class B> int min(A a, B b) { return std::min(int(a), int(b)); } }
static bool scanActive;
bool isAnyScanRunning(){return scanActive;}
namespace GCodeInput {
bool failed;
bool transportFailed(){return failed;}
}
namespace HAL {
uint8_t fanDivisor=1, fanMinDuty=1, fanMaxDuty=254, fanSpeed=0;
uint8_t partFanSpeed(){return fanSpeed;}
uint8_t partFanDivisor(){return fanDivisor;}
uint8_t partFanMinDuty(){return fanMinDuty;}
uint8_t partFanMaxDuty(){return fanMaxDuty;}
void setPartFanDivisor(uint8_t v){fanDivisor=v;}
void setPartFanDutyRange(uint8_t m,uint8_t M){fanMinDuty=m;fanMaxDuty=M;}
bool temperatureDue;
bool takeTemperatureTick(){
    const bool due = temperatureDue;
    temperatureDue = false;
    return due;
}
std::array<uint8_t,4096> eeprom;
std::vector<unsigned> writes;
uint8_t readFlashByte(const char* p) { return uint8_t(*p); }
millis_t timeInMilliseconds() { return 5; }
void delayMilliseconds(unsigned ms) { assert(ms==2 && "only glyph-bank clear delay is modeled here"); }
uint8_t eprGetByte(unsigned p) { return eeprom.at(p); }
void eprSetByte(unsigned p, uint8_t v) { writes.push_back(p); eeprom.at(p) = v; }
}
// Logical field access for the UI's fake transaction boundary. The write
// ledger records one field commit, not individual physical byte programs.
namespace FixtureEeprom {
int16_t readWord(unsigned p) {
    return int16_t(uint16_t(HAL::eeprom.at(p)) | uint16_t(HAL::eeprom.at(p+1))<<8);
}
int32_t readDword(unsigned p) {
    uint32_t v=0; for(unsigned i=0;i<4;i++) v |= uint32_t(HAL::eeprom.at(p+i))<<(8*i); return int32_t(v);
}
void storeWord(unsigned p, int16_t v) {
    HAL::writes.push_back(p); for(unsigned i=0;i<2;i++) HAL::eeprom.at(p+i)=uint16_t(v)>>(8*i);
}
void storeDword(unsigned p, int32_t v) {
    HAL::writes.push_back(p); for(unsigned i=0;i<4;i++) HAL::eeprom.at(p+i)=uint32_t(v)>>(8*i);
}
}
enum { Processing };
namespace Commands { void checkForPeriodicalActions(int) {} void printCurrentPosition() {} void setFanSpeed(uint8_t v){HAL::fanSpeed=v;} }
#include "RMathBounds.h"
#include "UiSettingIncrement.h"
bool panelExcluded();
namespace PrintLine {
bool queued=false, direct=false;
bool hasLines(){return queued;}
bool directMoveActive(){return direct;}
}
namespace Printer {

bool injectedFault=false;bool locked=false;
bool toolHomingRequired(){return locked;}
unsigned disables=0;
void disableAllSteppersNow(){ ++disables; }
PreheatProfiles preheatProfiles;
struct {
    bool idle=true, blocked=false, terminal=false, completion=false;
    bool isIdle()const{return idle && !blocked && !completion && !terminal;}
    bool externalChangesBlocked()const{return blocked || terminal || completion;}
    bool machineFaulted() const { return injectedFault || emergencyLocked(); } bool emergencyLocked()const{return terminal;}
    bool nonThermalEmergency()const{return false;}
    bool transportEmergency()const{return false;}
    // This renderer fixture models thermal terminal state only; the actual
    // non-thermal reason/label contract is covered by CU062 output-terminal.
    bool diagnosticStorageEmergency()const{return false;}
    bool heatWaitEmergency()const{return false;}
    bool commandsBlocked()const{return blocked;}
} printJob;
struct {bool blocked=false, settled=false; bool blocksCalibration()const{return blocked;} bool isSettled()const{return settled;}} pause;
bool canStartPanelJog(){return !locked;}
ZOffset zOffset;

unsigned offsetMoves=0;
bool homed[2] = {true, true};
int32_t lastX=0, lastY=0, position[2]={}, maxSoftEndstopSteps_[2]={};
float axisStepsPerMM_[2]={83,79}, axisLengthMM_[2]={150,140};
void updateXYTravelLimits();
int32_t directSteps(int axis){return position[axis];}
void requireToolHoming(uint8_t axes) {
    if(axes&1) homed[X_AXIS]=false;
    if(axes&2) homed[Y_AXIS]=false;
    locked=true;
}
enum class Correction { Full, Refused, Clipped, StopBefore, StopAfter };
Correction correction=Correction::Full;
bool isAxisHomed(int axis){return homed[axis];}
void offsetRelativeStepsCoordinates(int32_t x,int32_t y,int32_t z,int32_t e){
    assert(!z && !e && (x!=0 || y!=0) && panelExcluded());
    ++offsetMoves; lastX=x; lastY=y;
    const auto axis=y?Y_AXIS:X_AXIS;
    auto& actual=position[axis];
    int32_t shift=y?y:x;
    if(correction==Correction::StopBefore || correction==Correction::StopAfter) printJob.blocked=true;
    if(correction==Correction::Refused || correction==Correction::StopBefore ||
       !DirectPosition::requestFits(actual,shift)) return;
    if(correction==Correction::Clipped)shift/=2;
    actual+=shift;
}
float stepsPerMm(int axis) { return axis==Z_AXIS ? scale : axisStepsPerMM_[axis]; }
uint8_t activeModes=0;
uint8_t activeMenuModes() { return activeModes; }
bool uiError=false;
bool isUIErrorMessage() { return uiError; }
void setUIErrorMessage(bool v) { uiError=v; }
MachineInactivity inactivity;
bool fixtureHeatInhibited=false;
bool heatingInhibited(){return fixtureHeatInhibited || printJob.terminal;}
struct { void schedule(millis_t t) { assert(t==10005); } } idleStatus;
}
struct TestTool {unsigned id; ToolOffsets offsetMM;};
static TestTool extruder[]={{0,{0,0}},{1,{34,0}}};
namespace Extruder {
TestTool* current=extruder+1;
int bed=-1, hotend=-1;
unsigned thermalPasses;
bool latchThermalFault;
void manageTemperatures(){
    ++thermalPasses;
    if(latchThermalFault) Printer::printJob.terminal=true;
}
// Modeled actuator boundary: either publish the target or report a refused
// target as zero. A terminal transition can occur during the setter.
bool rejectFixtureTarget=false, terminalOnTarget=false;
int fixtureTarget(int v){
    const int accepted = rejectFixtureTarget || Printer::heatingInhibited() ||
        Printer::printJob.externalChangesBlocked() ? 0 : v;
    if(terminalOnTarget) Printer::printJob.terminal=true;
    return accepted;
}
void setTemperatureForAllExtruders(int v) {
    hotend=v;
    for(int h=0;h<NUM_EXTRUDER;++h) hotends[h].targetTemperatureC=fixtureTarget(v);
}
void setHeatedBedTemperature(int v) { heatedBedController.targetTemperatureC=bed=fixtureTarget(v); }
void setTemperatureForExtruder(int v, int channel) {
    assert(channel>=0 && channel<NUM_EXTRUDER); hotends[channel].targetTemperatureC=fixtureTarget(v);
}
}
static float scanLift=1.0f;
float scanStartLiftMm(){return scanLift;}
void setScanStartLiftMm(float v){scanLift=v;}
namespace EEPROM {
void storeFanDivisor(uint8_t); void storeFanDuty(bool,uint8_t);
unsigned portStores[4]={};
uint8_t storedModes[4]={0,0,0,2};
void storePortMode(uint8_t index,uint8_t mode){
    assert(index<4 && mode<=2);
    ++portStores[index];
    storedModes[index]=mode;
}
unsigned liftStores=0;
void storeScanLift(float value){assert(value==scanLift);++liftStores;}
void storePreheatProfiles();
bool ready=true, failNext=false;
bool settingsReady(){return ready;}
// Modeled persistence edge, with the actual MachineInactivity publication.
// Real Session/CRC/byte tears and storage-failure effects have separate tests.
unsigned idleStores=0;
bool idleStoreOK=true;
bool storeInactivity(bool motor,uint8_t q){
    ++idleStores;
    if(!idleStoreOK)return false;
    return motor?Printer::inactivity.setMotorPreference(q):Printer::inactivity.setHeatPreference(q);
}
unsigned toolStores=0;
void storeSecondaryToolOffset(bool, float);
const char* recoveryDialogTag(){return "EEPROM recovery";}
bool pending=false, ackOK=false;
unsigned ackCalls=0;
bool recoveryPending(){return pending;}
bool acknowledgeRecovery(){assert(pending);++ackCalls;return ackOK;}
}
// Profile transport boundary: only a changed persistent offset programs
// a header; internal settings bytes and dynamic SenseOffset are not written.
namespace BedMesh {
BedMeshProfile::Offset durableOffset{0,0};
unsigned headerWrites=0;
bool commitOffset(const BedMeshProfile::Offset& next,int16_t sense){
    auto& z=Printer::zOffset;
    if(scanActive || !z.canSetPersistentOffset(next,sense,scale))return false;
    if(next.referenceFine!=durableOffset.referenceFine || next.manualMicrometers!=durableOffset.manualMicrometers){
        durableOffset=next;++headerWrites;
    }
    return z.setPersistentOffset(next,sense,scale);
}
bool setManualOffset(int32_t manual){
    auto next=Printer::zOffset.persistentOffset();next.manualMicrometers=manual;
    return commitOffset(next,Printer::zOffset.senseMicrometers());
}
bool adjustManualOffset(int16_t delta){
    BedMeshProfile::Offset next;int16_t sense;
    Printer::zOffset.prepareBedButton(delta,ZOffset::maxManualMicrometers,next,sense);
    return commitOffset(next,sense);
}
}
using EepromZones::Patch;
using EepromZones::Field;
using EepromZones::Preheat;
using EepromZones::blockBit;
// Stub only the durable transport; actual UI/runtime owners are extracted.
// Checked storage, metadata and power cuts are separately exercised.
static bool persist(Patch p) {
    assert(EepromZones::patchMask(&p,1));
    if(p.pos==EepromZones::address(Field::F_E1_X_OFFSET) || p.pos==EepromZones::address(Field::F_E1_Y_OFFSET)) {
        assert(panelExcluded());
        ++EEPROM::toolStores;
        if(EEPROM::failNext){EEPROM::failNext=false; EEPROM::ready=false; return false;}
    }
    if(p.width==1) {
        if(HAL::eprGetByte(p.pos)!=uint8_t(p.bits))HAL::eprSetByte(p.pos,uint8_t(p.bits));
    } else if(p.width==2) {
        if(FixtureEeprom::readWord(p.pos)!=int16_t(p.bits))FixtureEeprom::storeWord(p.pos,int16_t(p.bits));
    } else {
        assert(p.width==4);
        if(FixtureEeprom::readDword(p.pos)!=int32_t(p.bits))FixtureEeprom::storeDword(p.pos,int32_t(p.bits));
    }
    return true;
}
static bool saveLive(uint32_t mask) {
    assert(mask==EepromZones::blockBit(EepromZones::Preheat));
    const auto a=Printer::preheatProfiles.get(PreheatProfiles::Profile::A);
    const auto b=Printer::preheatProfiles.get(PreheatProfiles::Profile::B);
    return persist(Patch::word(Field::F_RF_PREHEAT_A_BED,a.bed))
        && persist(Patch::word(Field::F_RF_PREHEAT_A_HOTEND,a.hotend))
        && persist(Patch::word(Field::F_RF_PREHEAT_B_BED,b.bed))
        && persist(Patch::word(Field::F_RF_PREHEAT_B_HOTEND,b.hotend));
}
static bool reloadProfiles() {
    const bool a=Printer::preheatProfiles.readStored(PreheatProfiles::Profile::A,{FixtureEeprom::readWord(preheatPos),FixtureEeprom::readWord(preheatPos+2)});
    const bool b=Printer::preheatProfiles.readStored(PreheatProfiles::Profile::B,{FixtureEeprom::readWord(preheatPos+4),FixtureEeprom::readWord(preheatPos+6)});
    return a||b;
}
std::string status;
#define UI_STATUS_UPD(x) status=x
#include "menu-data.inc"
static_assert(sizeof(((UIMenu*)nullptr)->numEntries) == 1, "one-byte menu count");
// Frozen independent wire/Flash tags: the two domains overlap numerically,
// but cannot be assigned to each other or implicitly converted to integers.
static_assert(sizeof(MenuPageKind)==1 && sizeof(MenuEntryKind)==1, "one-byte kinds");
static_assert(static_cast<uint8_t>(MenuPageKind::Information)==0 &&
              static_cast<uint8_t>(MenuPageKind::Submenu)==2 &&
              static_cast<uint8_t>(MenuPageKind::Modification)==3, "page tags");
static_assert(static_cast<uint8_t>(MenuEntryKind::Link)==2 &&
              static_cast<uint8_t>(MenuEntryKind::DirectAction)==3 &&
              static_cast<uint8_t>(MenuEntryKind::EditAction)==4, "entry tags");
static_assert(!std::is_convertible<MenuPageKind,MenuEntryKind>::value &&
              !std::is_convertible<MenuEntryKind,MenuPageKind>::value &&
              !std::is_convertible<MenuPageKind,uint8_t>::value &&
              !std::is_convertible<MenuEntryKind,uint8_t>::value, "distinct scoped tags");
#include "menus.inc"
const UIMenuEntry* menuEntry(UIMenu* menu, unsigned index) {
    assert(menu->pageKind==MenuPageKind::Submenu && index<unsigned(menu->numEntries));
    return static_cast<const UIMenuEntry* const*>(menu->entries)[index];
}
UI_PAGE4(compact_info_fixture,"Alpha","Beta","Gamma","Delta")
UI_MENU_ACTION2(compact_edit_fixture,UI_ACTION_DUMMY,"First","Second")
static_assert(sizeof(compact_info_fixture_entries)==4*sizeof(const char*),"direct info row pointers");
static_assert(sizeof(compact_edit_fixture_entries)==2*sizeof(const char*),"direct action row pointers");
#include "info-pages.inc"
static_assert(panelPageCount==6, "six shipped status pages");
static void checkInfoPageBinding() {
    const UIMenu* const expected[] = {&ui_page1,&ui_page_mod,&ui_page2,&ui_page3,&ui_page_mod2,&ui_page_mod_wobble};
    for (unsigned i=0; i<6; ++i) assert(ui_pages[i]==expected[i]);
}
bool visibilityRendering=false;
const uint8_t LCDLineOffsets[] = UI_LINE_OFFSETS;
#include "PanelJogKeys.h"
struct InterruptProtectedBlock { InterruptProtectedBlock(){} ~InterruptProtectedBlock(){} };
struct UIDisplay {
    PanelJogKeys jogKeys_;
    int lastButtonAction=0; bool maintenanceFromPause_=false;
    bool maintenanceOpen()const{return jogKeys_.active();}
    void captureJogOrigin(){}
    float maintenanceMM(uint8_t)const{return 0;}
    void addFloat(float,char,uint8_t);
    void addMovePosition(uint8_t);
    void closeMaintenance(){jogKeys_.leave(lastButtonAction);}
    void leaveMaintenanceForHost(){if(maintenanceOpen())exitmenu();}
    uint8_t flags=0;
#include "panel-guard.inc"
    uint8_t col=0,menuLevel=0,menuPos[6]={},menuTop[6]={};
    int activeAction=0;
private:
#include "menu-delay.inc"
    static_assert(menuAutoReturnDelayMs == 120000u, "unchanged menu return delay");
public:
    bool autoReturnMessage_=false;
    millis_t lastSwitch=0,autoReturnTime_=0;
    char confirmation_=0;
    uint8_t bedCutoffCandidate_=0;
    const char* messageLine1=nullptr; const char* messageLine2=nullptr;
    const char* messageLine3=nullptr; const char* messageLine4=nullptr;
    const UIMenu* menu[6]={};
    char printCols[UI_COLS+1]={};
    uint8_t rowGuard=0xa5;
    std::string lcd[UI_ROWS];
    int row=-1;
    // Each simulated visit is eligible. The GPIO replay covers early
    // returns at every clock phase and the rollover between two bytes.
    uint32_t lcdLastWrite=0;
    uint32_t micros() const { return lcdLastWrite+324; }
    void lcdWriteByte(int v,int mode) {
        lcdLastWrite=micros();
        if (mode==1) return lcdPutChar(char(v));
        ++bytes; assert(mode==0); row=-1;
        for(int i=0;i<UI_ROWS;i++) if(v==128+LCDLineOffsets[i]) row=i;
        assert(row>=0); visited.push_back(row); lcd[row].clear();
    }
    unsigned bytes=0;
    int postTemperatureAfterRow=-1;
    void lcdPutChar(char c) {
        ++bytes; assert(row>=0 && lcd[row].size()<UI_COLS);
        lcd[row]+=c;
        if (row==postTemperatureAfterRow && lcd[row].size()==UI_COLS) {
            HAL::temperatureDue=true;
            postTemperatureAfterRow=-1;
        }
    }
    void parse(const char*,bool allowMessageExpansion=true);
    void renderField(char,char,bool);
    void navigateMenuItems(UIMenuEntry**,uint8_t,int8_t);
    void nextPreviousAction(int8_t);
    void changeSetting(int,int8_t);
    void addInt(int16_t,uint8_t,char=' ');
    void addLong(int32_t,char,char=' ');
    void addStringP(const char*);
    void printRow(uint8_t,const char*);
    void adjustMenuPos();
    int executed=0, finished=0;
    void executeAction(int action) { assert(false && "direct menu must not enter key dispatch"); (void)action; }
    void executeMenuCommand(int action) {
        executed=action;
        if(action==UI_ACTION_RF_SCAN_HEAT_BED)mainSwitchCase(action);
        if(action>=UI_ACTION_X19_OUTPUT && action<=UI_ACTION_CASE_FAN)mainSwitchCase(action);
    }
    void finishAction(int action) { finished=action; }
    uint8_t pidMenuHeater() const;
    void pushMenu(void*);
    void menuEsc(); void okAction(); void acknowledgeRecoveryDialog(); void exitmenu();
    bool normalCharacters_=true,moveCharacters_=false,bootEyeActive_=false;
    void serviceBootEye() { assert(false && "unexpected boot animation during normal UI replay"); }
    void loadNormalCharacters() { normalCharacters_=true; }
    static constexpr int LCD_CLEAR = 1;
    void lcdCommand(int command) {
        if (command>=128) return lcdWriteByte(command,0);
        assert(command==LCD_CLEAR);
        ++bytes; row=-1;
        for(auto& line:lcd) line.clear();
    }
    void refreshPage();
    uint8_t rowsRemaining_=0, nextRow_=0, resetPhase_=0, transmitColumn_=0, confirmationRows_=0;
    bool emergencyPage_=false;
    std::vector<uint8_t> visited;
    void showConfirmation();
    void invalidatePage();
    bool rowNeedsFormatting_=false;
    void showMessage(const char*,const char*,const char*,const char*);
    // The full reset/GPIO replay proves actual glyph bytes and timing. This
    // renderer fixture models one glyph per foreground visit, preserving the
    // production serviceDisplay bank-change and DDRAM sequencing around it.
    void serviceLcdReset(){
        assert(resetPhase_>=3 && resetPhase_<=10);
        if(++resetPhase_==11) {
            normalCharacters_=true; resetPhase_=0;
            nextRow_=transmitColumn_=0; refreshPage();
        }
    }
    void serviceDisplay();
    void renderNormalRow(uint8_t);
    void redraw(){
        refreshPage();
        for(unsigned visits=0;rowsRemaining_ || resetPhase_ || transmitColumn_;++visits) {
            assert(visits<UI_ROWS*(UI_COLS+1)+10);
            serviceDisplay();
        }
        assert(rowsRemaining_==0);
    }
    void renderEmergencyRow(uint8_t);
    void refreshEmergencyPage();
    void zOffsetPlusAction(); void zOffsetMinusAction();
    void mainSwitchCase(int); void changeSwitchCase(int,int8_t);
} uid;
unsigned bedScanRequests=0;
bool denyBedScan=false;
void startHeatBedScan() {
    ++bedScanRequests;
    if(denyBedScan)uid.pushMenu((void*)&ui_menu_message);
}
#define FSTRINGPARAM(name) const char* name
const char ui_text_on[]=UI_TEXT_ON, ui_text_off[]=UI_TEXT_OFF, ui_text_z_compensation[]="Z", ui_text_operation_denied[]="Denied";
namespace AccessoryOutputs {
    char values[5]={};
    char state(Output output){return values[unsigned(output)];}
    void set(Output output,char value){values[unsigned(output)]=value;}
    void resetFixture(bool enabled){for(auto& value:values)value=enabled;}
}
#if X45_IS_CASE_FAN
namespace CaseFan {
    Mode selected=Mode::Auto;
    unsigned setCalls=0;
    Mode mode(){return selected;}
    void setMode(Mode value){selected=value;++setCalls;}
}
#endif
uint8_t selectedSlot=1;
unsigned slotAttempts=0, deniedEdits=0;
bool slotBusy=false;
uint8_t activeBedMeshSlot(){return selectedSlot;}
bool switchActiveHeatBed(uint8_t slot){
    ++slotAttempts;
    if(slotBusy)return false;
    selectedSlot=slot;
    return true;
}
const char ui_text_set_origin[]="Origin", ui_text_home_unknown[]="Home unknown";
namespace Com { const char* tZOffsetRejected="Z-offset edit rejected"; void printErrorFLN(const char* message){assert(message==ui_text_home_unknown);} }
void showError(const char*,const char*){++deniedEdits;}
bool panelExcluded(){return (uid.flags & UI_FLAG_SLOW_ACTION_RUNNING)!=0;}
#include "firmware.inc"
void meshSelection(){
    auto turn=[](int direction){uid.changeSetting(UI_ACTION_RF_SET_Z_MESH_HEAT_BED,direction);};
    auto shown=[](){uid.col=0;uid.parse("%HB");return std::string(uid.printCols);};
    turn(-1);
    assert(selectedSlot==0 && shown()=="Off");
    turn(-1);
    assert(slotAttempts==1);
    for(int i=1;i<=BedMesh::maxSlots;++i){
        turn(1);
        assert(selectedSlot==i && shown()==std::to_string(i));
    }
    turn(1);
    assert(slotAttempts==1+BedMesh::maxSlots);
    slotBusy=true;
    turn(-1);
    assert(selectedSlot==9 && deniedEdits==1);
    slotBusy=false;
}
void unchangedExcept(const std::array<uint8_t,4096>& before,unsigned start,unsigned end) {
    for(unsigned i=0;i<before.size();i++)
        if(i<start || i>=end) assert(before[i]==HAL::eeprom[i]);
}
void rowIs(unsigned r, char marker, std::string text) {
    std::string expected=marker+text;
    for(auto& c:expected) if(c==8)c=0; // logical alias to actual CGRAM slot0
    assert(expected.size()<=UI_COLS);
    expected.resize(UI_COLS,' ');
    assert(uid.lcd[r]==expected);
}
void show(UIMenu* menu, int selected, int editing=0) {
    uid.menuLevel=1; uid.menu[1]=menu; uid.menuPos[1]=selected;
    uid.menuTop[1]=0; uid.activeAction=editing; uid.redraw();
}
// Select the delivered menu entries, enter edit mode and send NEXT/PREVIOUS.
void temperatureKeys() {
    uid.menuLevel=1;
    for (unsigned index=0; index<=NUM_EXTRUDER; ++index) {
        const bool bed=index==0;
        // Bed moved into its own page; the first Extruder item is Flow.
        UIMenu* parent=bed ? &ui_menu_bed : &ui_menu_extruder;
        uid.menu[1]=parent;
        auto& control=bed ? heatedBedController : hotends[index-1];
        const int minimum=bed ? UI_SET_MIN_HEATED_BED_TEMP : UI_SET_MIN_EXTRUDER_TEMP;
        control.targetTemperatureC=0;
        uid.menuTop[1]=0; uid.menuPos[1]=index; uid.activeAction=0;
        uid.okAction();
        assert(uid.activeAction==int(menuEntry(parent,index)->action));
        auto up=[] { uid.mainSwitchCase(UI_ACTION_PREVIOUS); };
        auto down=[] { uid.mainSwitchCase(UI_ACTION_NEXT); };
        up(); assert(control.targetTemperatureC==minimum);
        up(); assert(control.targetTemperatureC==minimum+1);
        down(); down(); assert(control.targetTemperatureC==0);
        control.targetTemperatureC=control.ceiling-1;
        up(); up(); assert(control.targetTemperatureC==control.ceiling);
        down(); assert(control.targetTemperatureC==control.ceiling-1);
        if (bed) {
            const int ceiling=control.ceiling;
            control.ceiling=0; up(); assert(control.targetTemperatureC==0);
            control.ceiling=ceiling;
        } else {
            // Direct edits follow this tool's published capability. The
            // higher synthetic maximum detects a lingering fixed 270 C cap;
            // the lower maximum must not inherit another fitted tool's limit.
            const int ceiling=control.ceiling;
            for (const int maximum : {240,270,285}) {
                control.ceiling=maximum;
                control.targetTemperatureC=maximum-1;
                up(); assert(control.targetTemperatureC==maximum);
                up(); assert(control.targetTemperatureC==maximum);
                down(); assert(control.targetTemperatureC==maximum-1);
            }
            control.ceiling=ceiling;
            control.targetTemperatureC=ceiling-1;
        }
    }
}
// Actual renderer and setting/action fragments, independent literal UI and
// elapsed-time oracles. Only storage and heater publication are modeled.
void idlePanelContract(){
    auto& owner=Printer::inactivity;
    const auto savedOwner=owner;
    const auto savedA=Printer::preheatProfiles.get(PreheatProfiles::Profile::A);
    const int savedBed=Extruder::bed, savedHotend=Extruder::hotend;
    const std::string savedStatus=status;
    const int savedTargets[]={hotends[0].targetTemperatureC,hotends[1].targetTemperatureC,heatedBedController.targetTemperatureC};
    const auto savedEeprom=HAL::eeprom;
    const auto savedWrites=HAL::writes;
    auto field=[](const char* format){uid.col=0;uid.parse(format);return std::string(uid.printCols);};
    for(unsigned q=0;q<=72;++q){
        assert(owner.restorePreferences(q,72-q));
        const auto text=[](unsigned n){return n?std::to_string(n*5)+" min":std::string("Off");};
        assert(field("%is")==text(q) && field("%ih")==text(72-q) && field("%il").empty());
    }
    assert(owner.restorePreferences(6,0) && owner.setStepperTimeoutSeconds(17));
    assert(field("%is")=="30 min" && field("%ih")=="Off" && field("%il")=="M84: 17 s");
    // Literal row oracle: only the removed explanatory lines are empty.
    show(&ui_menu_stepper2,0);
    rowIs(0,' ',"Motor idle off"); rowIs(1,' ',"After: 30 min");
    rowIs(2,' ',""); rowIs(3,' ',"M84: 17 s");
    show(&ui_menu_maxinactive2,0);
    rowIs(0,' ',"Heat idle off"); rowIs(1,' ',"After: Off");
    rowIs(2,' ',""); rowIs(3,' ',"");
    assert(owner.setStepperTimeoutSeconds(0) && field("%il")=="M84: Off");
    assert(owner.setStepperTimeoutSeconds(21600) && field("%il")=="M84: 21600 s");
    assert(owner.setStepperTimeoutSeconds(17));
    unsigned writes=EEPROM::idleStores;
    uid.changeSwitchCase(UI_ACTION_HEAT_IDLE,1);
    assert(++writes==EEPROM::idleStores && field("%ih")=="5 min" && field("%il")=="M84: 17 s");
    uid.changeSwitchCase(UI_ACTION_MOTOR_IDLE,0);
    assert(writes==EEPROM::idleStores && owner.effectiveMotorSeconds()==17);
    EEPROM::idleStoreOK=false;
    uid.changeSwitchCase(UI_ACTION_MOTOR_IDLE,1);
    assert(++writes==EEPROM::idleStores && field("%is")=="30 min" && field("%il")=="M84: 17 s");
    EEPROM::idleStoreOK=true;
    uid.changeSwitchCase(UI_ACTION_MOTOR_IDLE,1);
    assert(++writes==EEPROM::idleStores && field("%is")=="35 min" && field("%il").empty());
    // HAL's fixture clock is exactly 5 ms, including wrapped old timestamps.
    auto seed=[&]{assert(owner.restorePreferences(6,1) && owner.setStepperTimeoutSeconds(1));owner.recordActivity(5u-300001u);};
    auto expired=[&]{return owner.stepperTimeoutExpired(5) && owner.heatTimeoutExpired(5);};
    auto refreshed=[&]{assert(!owner.stepperTimeoutExpired(1005) && owner.stepperTimeoutExpired(1006));
                        assert(!owner.heatTimeoutExpired(300005) && owner.heatTimeoutExpired(300006));};
    using P=PreheatProfiles::Profile;
    assert(!Printer::preheatProfiles.readStored(P::A,{65,195}));
    seed(); assert(expired()); uid.mainSwitchCase(UI_ACTION_PREHEAT_A); refreshed();
    assert(!Printer::preheatProfiles.readStored(P::A,{0,0}));
    seed(); uid.mainSwitchCase(UI_ACTION_PREHEAT_A); assert(expired());
    assert(!Printer::preheatProfiles.readStored(P::A,{65,195}));
    Extruder::rejectFixtureTarget=true;
    seed(); uid.mainSwitchCase(UI_ACTION_PREHEAT_A); assert(expired());
    Extruder::rejectFixtureTarget=false;
    Extruder::terminalOnTarget=true;
    seed(); uid.mainSwitchCase(UI_ACTION_PREHEAT_A); assert(Printer::printJob.terminal && expired());
    Extruder::terminalOnTarget=false; Printer::printJob.terminal=false;
    // A changed active single-heater target starts a fresh interval; an
    // unchanged or passive target, and a refused publication, do not.
    heatedBedController.targetTemperatureC=0;
    seed();uid.changeSwitchCase(UI_ACTION_HEATED_BED_TEMP,1);refreshed();
    assert(heatedBedController.targetTemperatureC>=33);
    seed();uid.changeSwitchCase(UI_ACTION_HEATED_BED_TEMP,0);assert(expired());
    seed();uid.changeSwitchCase(UI_ACTION_HEATED_BED_TEMP,-127);assert(expired() && heatedBedController.targetTemperatureC==0);
    Extruder::rejectFixtureTarget=true;
    seed();uid.changeSwitchCase(UI_ACTION_HEATED_BED_TEMP,1);assert(expired() && heatedBedController.targetTemperatureC==0);
    Extruder::rejectFixtureTarget=false;
    assert(HAL::eeprom==savedEeprom && HAL::writes==savedWrites);
    assert(!Printer::preheatProfiles.readStored(P::A,savedA));
    hotends[0].targetTemperatureC=savedTargets[0];hotends[1].targetTemperatureC=savedTargets[1];heatedBedController.targetTemperatureC=savedTargets[2];
    Extruder::bed=savedBed;Extruder::hotend=savedHotend;status=savedStatus;owner=savedOwner;
}
void preheat() {
    using P=PreheatProfiles::Profile;
    HAL::eeprom.fill(0xff);
    FixtureEeprom::storeWord(sensePos,700); FixtureEeprom::storeDword(offsetPos,0);
    const auto before=HAL::eeprom;
    Printer::preheatProfiles.restoreDefaults();
    EEPROM::storePreheatProfiles();
    unchangedExcept(before,preheatPos,preheatPos+8);
    assert(FixtureEeprom::readWord(preheatPos)==60 && FixtureEeprom::readWord(preheatPos+2)==180);
    assert(FixtureEeprom::readWord(preheatPos+4)==100 && FixtureEeprom::readWord(preheatPos+6)==210);
    const unsigned addresses[]={preheatPos,preheatPos+2,preheatPos+4,preheatPos+6};
    const int changed[]={65,195,115,230};
    const int increments[]={5,15,15,20};
    for(int i=0;i<4;i++) {
        auto old=HAL::eeprom;
        auto entry=menuEntry(&ui_menu_preheat,i);
        assert(static_cast<uint8_t>(entry->entryKind)==4 && entry->showEntry());
        HAL::writes.clear();
        uid.changeSwitchCase(entry->action,increments[i]);
        assert(FixtureEeprom::readWord(addresses[i])==changed[i]);
        unchangedExcept(old,addresses[i],addresses[i]+2);
        assert(HAL::writes.size()==1 && HAL::writes.back()==addresses[i]);
    }
    Printer::preheatProfiles.restoreDefaults();
    HAL::writes.clear(); assert(!reloadProfiles() && HAL::writes.empty());
    show(&ui_menu_preheat,0);
    rowIs(0,char(CHAR_SELECTOR),"A Bed 65 C");
    rowIs(1,' ',"A Ext 195 C"); rowIs(2,' ',"B Bed 115 C"); rowIs(3,' ',"B Ext 230 C");
    show(&ui_menu_preheat,3,ui_menu_preheat_b_hotend.action);
    rowIs(0,' ',"A Bed 65 C"); rowIs(3,CHAR_SELECTED,"B Ext 230 C");
    show(&quick_window,0);
    rowIs(0,char(CHAR_SELECTOR),UI_COLS==16?"Bed  65 Ext 195":"Bed  65\002C Ext 195\002C");
    rowIs(1,' ',UI_COLS==16?"Bed 115 Ext 230":"Bed 115\002C Ext 230\002C");
    rowIs(2,' ',""); rowIs(3,' ',"");
    HAL::writes.clear();
    uid.mainSwitchCase(ui_menu_quick_preheat_a.action);
    assert(Extruder::bed==65 && Extruder::hotend==195 && status=="Preheat A");
    uid.mainSwitchCase(ui_menu_quick_preheat_b.action);
    assert(Extruder::bed==115 && Extruder::hotend==230 && status=="Preheat B" && HAL::writes.empty());
    for(int h=0;h<NUM_EXTRUDER;++h) assert(hotends[h].targetTemperatureC==230);
    // Cooldown retains its established all-heater scope. It must not act as
    // a motor/fan shutdown merely because it now appears in Main.
    const auto disables=Printer::disables;
    HAL::fanSpeed=173;
    uid.mainSwitchCase(UI_ACTION_COOLDOWN);
    assert(!heatedBedController.targetTemperatureC && !Extruder::bed);
    for(int h=0;h<NUM_EXTRUDER;++h) assert(!hotends[h].targetTemperatureC);
    assert(HAL::fanSpeed==173 && Printer::disables==disables && HAL::writes.empty());
    const auto savedA=Printer::preheatProfiles.get(P::A);
    assert(!Printer::preheatProfiles.readStored(P::A,{0,0}));
    show(&quick_window,0);
    rowIs(0,char(CHAR_SELECTOR),UI_COLS==16?"Bed   0 Ext   0":"Bed   0\002C Ext   0\002C");
    assert(!Printer::preheatProfiles.readStored(P::A,{60,200}));
    show(&quick_window,0);
    rowIs(0,char(CHAR_SELECTOR),UI_COLS==16?"Bed  60 Ext 200":"Bed  60\002C Ext 200\002C");
    assert(!Printer::preheatProfiles.readStored(P::A,savedA));
    // Upper bound and zero transitions for each actual edit entry.
    for(int i=0;i<4;i++) {
        int action=menuEntry(&ui_menu_preheat,i)->action;
        bool bed=i%2==0;
        int max=bed?bedMax:HotendProfiles::commonMaximumTargetC;
        int min=bed?UI_SET_MIN_HEATED_BED_TEMP:UI_SET_MIN_EXTRUDER_TEMP;
        uid.changeSwitchCase(action,127); assert(FixtureEeprom::readWord(addresses[i])==max);
        HAL::writes.clear(); uid.changeSwitchCase(action,1); uid.changeSwitchCase(action,0); assert(HAL::writes.empty());
        uid.changeSwitchCase(action,-127); uid.changeSwitchCase(action,-127);
        assert(FixtureEeprom::readWord(addresses[i])==0);
        HAL::writes.clear(); uid.changeSwitchCase(action,-1); assert(HAL::writes.empty());
        uid.changeSwitchCase(action,1); assert(FixtureEeprom::readWord(addresses[i])==min);
        uid.changeSwitchCase(action,127);
        assert(FixtureEeprom::readWord(addresses[i])==std::min(max,min+127));
        uid.changeSwitchCase(action,127); assert(FixtureEeprom::readWord(addresses[i])==max);
    }
    show(&ui_menu_preheat,2); rowIs(0,' ',"A Bed 140 C"); rowIs(1,' ',"A Ext 270 C");
    rowIs(2,char(CHAR_SELECTOR),"B Bed 140 C"); rowIs(3,' ',"B Ext 270 C");
    show(&quick_window,1); rowIs(0,' ',UI_COLS==16?"Bed 140 Ext 270":"Bed 140\002C Ext 270\002C");
    rowIs(1,char(CHAR_SELECTOR),UI_COLS==16?"Bed 140 Ext 270":"Bed 140\002C Ext 270\002C");
    // All four values survived the panel changes independently, including boundaries.
    assert(Printer::preheatProfiles.get(P::A).hotend==270 && Printer::preheatProfiles.get(P::B).bed==140);
    idlePanelContract();
}
void offset() {
    auto& z=Printer::zOffset;
    auto set=[&](int32_t manual,uint8_t sense) {
        z.setManualMicrometers(manual,scale); z.clearSenseOffset(scale);
        z.applySenseIncrement(z.prepareSenseIncrement(sense,1000,scale));
        assert(BedMesh::setManualOffset(manual)); HAL::writes.clear(); BedMesh::headerWrites=0;
    };
    auto press=[&](int action) { uid.mainSwitchCase(action); };
    uid.menuLevel=0; uid.menuPos[0]=1;
    set(0,200);
    auto before=HAL::eeprom; const auto total=z.effectiveSteps();
    scanActive=true;
    press(UI_ACTION_RF_HEAT_BED_DOWN); press(UI_ACTION_RF_HEAT_BED_UP);
    uid.changeSwitchCase(UI_ACTION_ZOFFSET,1);
    press(UI_ACTION_DISABLE_STEPPER);
    assert(!Printer::disables);
    uid.changeSwitchCase(UI_ACTION_RF_SCAN_START_HEIGHT,1);
    assert(scanLift==1.0f && !EEPROM::liftStores);
#if NUM_EXTRUDER>1
    uid.changeSwitchCase(UI_ACTION_EXTRUDER_OFFSET_X,1);
    uid.changeSwitchCase(UI_ACTION_EXTRUDER_OFFSET_Y,1);
    assert(!Printer::offsetMoves && !EEPROM::toolStores && extruder[1].offsetMM[0]==34 && extruder[1].offsetMM[1]==0);
#endif
    assert(z.manualMicrometers()==0 && z.senseMicrometers()==200 && z.effectiveSteps()==total);
    assert(HAL::writes.empty() && HAL::eeprom==before && !BedMesh::headerWrites);
    scanActive=false;
    press(UI_ACTION_DISABLE_STEPPER);
    assert(Printer::disables==1);
    uid.changeSwitchCase(UI_ACTION_RF_SCAN_START_HEIGHT,1);
    assert(scanLift>1.09f && scanLift<1.11f && EEPROM::liftStores==1);
#if NUM_EXTRUDER>1
    constexpr auto xField=Field::F_E1_X_OFFSET, yField=Field::F_E1_Y_OFFSET;
    const auto toolStart=HAL::eeprom;
    auto turn=[](bool y,int8_t by) {
        uid.changeSwitchCase(y?UI_ACTION_EXTRUDER_OFFSET_Y:UI_ACTION_EXTRUDER_OFFSET_X,by);
    };
    auto edit=[&](bool y,int8_t by,float expected) {
        const auto axis=y?Y_AXIS:X_AXIS;
        const auto field=y?yField:xField;
        const auto pos=EepromZones::address(field);
        const auto saved=HAL::eeprom;
        const auto calls=EEPROM::toolStores;
        const bool changed=extruder[1].offsetMM[axis]!=expected;
        turn(y,by);
        assert(extruder[1].offsetMM[axis]==expected && EEPROM::toolStores==calls+changed);
        assert(uint32_t(FixtureEeprom::readDword(pos))==Patch::real(field,expected).bits);
        const auto travel=Printer::axisLengthMM_[axis]+std::fabs(expected);
        assert(Printer::maxSoftEndstopSteps_[axis]==int32_t(travel*Printer::stepsPerMm(axis)));
        unchangedExcept(saved,pos,pos+4);
    };
    uid.flags=UI_FLAG_SLOW_ACTION_RUNNING;
    edit(false,1,34.25f); assert(Printer::lastX==-20 && Printer::lastY==0 && panelExcluded());
    uid.flags=0;
    edit(true,-1,-0.25f); assert(Printer::lastX==0 && Printer::lastY==19 && !panelExcluded());
    assert(Printer::offsetMoves==2);
    Extruder::current=extruder;
    edit(false,127,36); edit(true,-127,-2);
    assert(Printer::offsetMoves==2);
    Extruder::current=extruder+1;
    Printer::homed[Y_AXIS]=false;
    edit(true,127,2); assert(Printer::offsetMoves==2);
    edit(false,-127,32); assert(Printer::offsetMoves==3 && Printer::lastX==332 && Printer::lastY==0);
    Printer::homed[Y_AXIS]=true;
    edit(false,-1,32); edit(true,1,2);
    assert(Printer::offsetMoves==3 && EEPROM::toolStores==6);
    unchangedExcept(toolStart,EepromZones::address(xField),EepromZones::address(yField)+4);

    // Prior work is refused immediately, even if the foreground panel owner is free.
    const auto toolSaved=HAL::eeprom;
    for (auto* busy : {&PrintLine::direct, &PrintLine::queued, &Printer::pause.blocked,
                       &Printer::printJob.completion, &Printer::printJob.blocked, &scanActive}) {
        *busy=true; turn(false,1); *busy=false;
    }
    Printer::printJob.idle=false; turn(false,1); Printer::printJob.idle=true;
    EEPROM::ready=false; turn(false,1); EEPROM::ready=true;
    assert(Printer::offsetMoves==3 && EEPROM::toolStores==6 && HAL::eeprom==toolSaved);

    using Printer::Correction;
    Printer::correction=Correction::Refused; turn(false,1);
    Printer::correction=Correction::StopBefore; turn(false,1);
    assert(Printer::printJob.blocked); Printer::printJob.blocked=false;
    Printer::correction=Correction::Full;
    Printer::position[X_AXIS]=INT32_MIN; turn(false,1);
    assert(extruder[1].offsetMM[X_AXIS]==32 && Printer::homed[X_AXIS] &&
           EEPROM::toolStores==6 && HAL::eeprom==toolSaved);
    Printer::position[X_AXIS]=0;
    auto notices=deniedEdits;
    Printer::correction=Correction::Clipped; turn(false,1);
    assert(deniedEdits==notices+1);
    assert(Printer::position[X_AXIS]==-10 && Printer::locked && !Printer::homed[X_AXIS] && Printer::homed[Y_AXIS] &&
           extruder[1].offsetMM[X_AXIS]==32 && EEPROM::toolStores==6 && HAL::eeprom==toolSaved);

    const auto movesAfterClip=Printer::offsetMoves;
    turn(false,1); // A later edit cannot silently update or persist the lost X reference.
    assert(Printer::offsetMoves==movesAfterClip && extruder[1].offsetMM[X_AXIS]==32 &&
           EEPROM::toolStores==6 && HAL::eeprom==toolSaved);
    Printer::locked=false; Printer::homed[X_AXIS]=true; Printer::position[X_AXIS]=0;
    Printer::correction=Correction::StopAfter; turn(false,1);
    assert(Printer::position[X_AXIS]==-20 && extruder[1].offsetMM[X_AXIS]==32.25f &&
           Printer::printJob.blocked && EEPROM::toolStores==6 && HAL::eeprom==toolSaved);
    Printer::printJob.blocked=false;
    Printer::correction=Correction::Full; EEPROM::failNext=true; turn(false,1);
    // The second quarter millimetre crosses 21 step boundaries at 83 steps/mm.
    assert(Printer::position[X_AXIS]==-41 && extruder[1].offsetMM[X_AXIS]==32.5f &&
           !EEPROM::ready && EEPROM::toolStores==7 && HAL::eeprom==toolSaved);
    const auto moves=Printer::offsetMoves;
    turn(false,1); assert(Printer::offsetMoves==moves && EEPROM::toolStores==7);

    EEPROM::ready=true;
    extruder[1].offsetMM.restoreAxis(X_AXIS,34);
    extruder[1].offsetMM.restoreAxis(Y_AXIS,0);
    assert(Printer::offsetMoves==moves && EEPROM::toolStores==7);
    // Even a small edit can cross an integer step boundary (157 -> 158).
    extruder[1].offsetMM.restoreAxis(Y_AXIS,1.999f); edit(true,1,2);
    assert(Printer::lastY==-1 && Printer::offsetMoves==moves+1 && EEPROM::toolStores==8);
    // With both origins in step 158 the same edit updates geometry alone.
    Printer::axisStepsPerMM_[Y_AXIS]=79.25f;
    extruder[1].offsetMM.restoreAxis(Y_AXIS,1.999f); edit(true,1,2);
    assert(Printer::offsetMoves==moves+1 && EEPROM::toolStores==9);
    Printer::axisStepsPerMM_[Y_AXIS]=79;
    before=HAL::eeprom;
#endif
    for(int i=1;i<=40;i++) {
        HAL::writes.clear(); BedMesh::headerWrites=0; press(UI_ACTION_RF_HEAT_BED_DOWN);
        assert(z.manualMicrometers()==5*i && z.senseMicrometers()==205-5*i);
        assert(z.effectiveSteps()==int32_t(std::round(205*scale/1000.0f)));
        assert(BedMesh::durableOffset.manualMicrometers==5*i && BedMesh::headerWrites==1);
        assert(HAL::writes.empty() && HAL::eeprom==before);
        press(UI_ACTION_RF_HEAT_BED_UP);
        assert(z.manualMicrometers()==5*i && z.senseMicrometers()==200-5*i);
        assert(z.effectiveSteps()==total && HAL::writes.empty() && BedMesh::headerWrites==1);
    }
    // Simulated reboot/reload: only the manual part is durable.
    set(25,100); press(UI_ACTION_RF_HEAT_BED_DOWN); press(UI_ACTION_RF_HEAT_BED_UP);
    assert(z.manualMicrometers()==30 && z.senseMicrometers()==95);
    assert(z.setPersistentOffset(BedMesh::durableOffset,0,scale));
    assert(z.manualMicrometers()==30 && z.senseMicrometers()==0);
    // Insufficient dynamic offset: the remaining portion of UP reduces manual.
    set(20,2); auto initial=z.effectiveSteps();
    press(UI_ACTION_RF_HEAT_BED_DOWN); HAL::writes.clear(); BedMesh::headerWrites=0; press(UI_ACTION_RF_HEAT_BED_UP);
    assert(z.manualMicrometers()==22 && z.senseMicrometers()==0 && z.effectiveSteps()==initial);
    assert(BedMesh::durableOffset.manualMicrometers==22 && BedMesh::headerWrites==1 && HAL::writes.empty());
    // Zero snapping and upper clamp are intentionally not an exact transfer.
    set(-2,20); press(UI_ACTION_RF_HEAT_BED_DOWN); assert(z.manualMicrometers()==0);
    press(UI_ACTION_RF_HEAT_BED_UP); assert(z.manualMicrometers()==0 && z.senseMicrometers()==15);
    set(ZOffset::maxManualMicrometers,20); press(UI_ACTION_RF_HEAT_BED_DOWN);
    assert(HAL::writes.empty() && !BedMesh::headerWrites); press(UI_ACTION_RF_HEAT_BED_UP);
    assert(z.manualMicrometers()==ZOffset::maxManualMicrometers && z.senseMicrometers()==15);
    // Outside the Mod and maintenance pages the bed keys do not alter offsets.
    set(50,25); const auto saved=HAL::eeprom;
    for(int page : {0,2}) {
        uid.menuLevel=0; uid.menuPos[0]=page;
        press(UI_ACTION_RF_HEAT_BED_DOWN);
        press(UI_ACTION_RF_HEAT_BED_UP);
    }
    uid.menuLevel=1; uid.menuPos[0]=1;
    press(UI_ACTION_RF_HEAT_BED_DOWN);
    press(UI_ACTION_RF_HEAT_BED_UP);
    assert(HAL::writes.empty() && HAL::eeprom==saved && !BedMesh::headerWrites);
    assert(z.manualMicrometers()==50 && z.senseMicrometers()==25);
    assert(FixtureEeprom::readWord(sensePos)==700);
}
void navigation() {
    // Real navigation path: wrap, hidden-entry skip, edit routing, page wrap.
    const UIMenuEntry a={"A",MenuEntryKind::EditAction,UI_ACTION_PREHEAT_A_BED,0,0};
    const UIMenuEntry hidden={"hidden",MenuEntryKind::EditAction,UI_ACTION_PREHEAT_B_BED,1,0};
    const UIMenuEntry c={"C",MenuEntryKind::EditAction,UI_ACTION_PREHEAT_A_HOTEND,0,0};
    const UIMenuEntry* const entries[]={&a,&hidden,&c};
    const UIMenu browse={MenuPageKind::Submenu,0,3,entries};
    uid.menuLevel=1; uid.menu[1]=&browse; uid.menuPos[1]=0; uid.menuTop[1]=0; uid.activeAction=0;
    uid.nextPreviousAction(1); assert(uid.menuPos[1]==2);
    uid.nextPreviousAction(1); assert(uid.menuPos[1]==0);
    uid.nextPreviousAction(-1); assert(uid.menuPos[1]==2);
    uid.nextPreviousAction(-1); assert(uid.menuPos[1]==0);
    Printer::activeModes=1; uid.nextPreviousAction(1); assert(uid.menuPos[1]==1);
    Printer::activeModes=0; uid.menuPos[1]=0;
    uid.finished=0;
    uid.okAction(); assert(uid.activeAction==UI_ACTION_PREHEAT_A_BED && !uid.finished);
    const int old=FixtureEeprom::readWord(preheatPos);
    uid.nextPreviousAction(1); assert(uid.menuPos[1]==0 && FixtureEeprom::readWord(preheatPos)==old-1);
    assert(uid.autoReturnTime_==5+120000u);
    Printer::uiError=true; uid.nextPreviousAction(1);
    assert(!Printer::uiError && FixtureEeprom::readWord(preheatPos)==old-1);
    uid.okAction(); assert(!uid.activeAction && !uid.finished && uid.menuLevel==1);
    uid.menuLevel=0; uid.menuPos[0]=0;
    uid.nextPreviousAction(-1); assert(uid.menuPos[0]==panelPageCount-1);
    uid.nextPreviousAction(1); assert(uid.menuPos[0]==0);
    HAL::writes.clear(); uid.changeSwitchCase(UI_ACTION_STOP_ACK,1); assert(uid.confirmation_==1);
    uid.changeSwitchCase(UI_ACTION_STOP_ACK,-1); assert(uid.confirmation_==0);
    assert(HAL::writes.empty());
}
// Print lifecycle and foreground homing remain separate real inputs. Exercise
// every overlap, including pause still set while a homing scope is active.
const uint8_t menuStates[]={0,MENU_MODE_PAUSED,MENU_MODE_PRINTING,MENU_MODE_PRINTING|MENU_MODE_PAUSED,
    MENU_MODE_HOMING,MENU_MODE_HOMING|MENU_MODE_PAUSED,MENU_MODE_HOMING|MENU_MODE_PRINTING,MENU_MODE_BUSY};
void setMenuState(uint8_t state) {
    Printer::activeModes=state & (MENU_MODE_PRINTING|MENU_MODE_PAUSED);
    uid.flags=(uid.flags & ~UI_FLAG_HOMING)|(state & MENU_MODE_HOMING?UI_FLAG_HOMING:0);
    Printer::pause.settled=(state & MENU_MODE_PAUSED) && !(state & MENU_MODE_PAUSE_TRANSITION);
}
uint8_t menuState() {
    return Printer::activeModes|(uid.menuHomingActive()?MENU_MODE_HOMING:0)|
        ((Printer::activeModes & MENU_MODE_PAUSED) && !Printer::pause.isSettled()?MENU_MODE_PAUSE_TRANSITION:0);
}
// Enumerate the structural tree. An ancestor's current filter is not a
// lifetime guarantee for a child page that is already open.
void auditMenus(UIMenu* menu, std::set<UIMenu*>& seen) {
    if (!seen.insert(menu).second) return;
    const auto pageTag = static_cast<uint8_t>(menu->pageKind);
    assert(pageTag==0 || pageTag==2 || pageTag==3);
    if (pageTag != 2) return;
    assert(menu->numEntries>0); // Upper bound is enforced by uiMenuEntryCount.
    bool unconditional=false;
    for(int i=0;i<menu->numEntries;++i) {
        auto e=menuEntry(menu,i);
        const auto entryTag = static_cast<uint8_t>(e->entryKind);
        assert(entryTag==2 || entryTag==3 || entryTag==4);
        if (e->entryKind==MenuEntryKind::EditAction) assert(!finishIds.count(e->action));
        unconditional |= !e->filter && !e->nofilter;
        if(static_cast<uint8_t>(e->entryKind)==2) {
            assert(e->action <= uintptr_t(std::numeric_limits<int>::max()));
            auditMenus(reinterpret_cast<UIMenu*>(e->action),seen);
        }
    }
    assert(unconditional || menu==&ui_menu_maintenance_settings || menu==&ui_menu_pid);
    const auto savedState=menuState();
    for(uint8_t state:menuStates) {
        setMenuState(state);
        unsigned visible=0;
        for(int i=0;i<menu->numEntries;++i) visible+=menuEntry(menu,i)->showEntry();
        assert(visible>0 || ((menu==&ui_menu_maintenance_settings || menu==&ui_menu_pid) && state));
    }
    setMenuState(savedState);
}
void cursorAt(unsigned row) {
    assert(row<UI_ROWS);
    for(unsigned i=0;i<UI_ROWS;++i) {
        assert(uid.lcd[i].size()==UI_COLS);
        assert((uid.lcd[i][0]==char(0))==(i==row));
    }
}
// CU-068: independent ordered record lists, tested with the actual
// compiled menus and UIMenuEntry::showEntry() on each board profile.
template<size_t N>
void orderedEntries(UIMenu* menu, const UIMenuEntry* const (&expected)[N], bool visibleOnly=false) {
    size_t n=0;
    for (unsigned i=0;i<menu->numEntries;++i) {
        const auto* entry=menuEntry(menu,i);
        if (visibleOnly && !entry->showEntry()) continue;
        assert(n<N && entry==expected[n]);
        ++n;
    }
    assert(n==N);
}
void reorganizedMenus() {
    const auto savedState=menuState();
    const UIMenuEntry* const idle[]={&ui_menu_speedmultiply,&ui_menu_fan_fanspeed,&ui_menu_main2,
        &ui_menu_quick_preheat_a,&ui_menu_quick_preheat_b,&ui_menu_quick_cooldown,
        &ui_menu_main3,&ui_menu_main_bed,&ui_menu_main5,&ui_menu_restart};
    const UIMenuEntry* const printing[]={&ui_menu_stop_print,&ui_menu_speedmultiply,&ui_menu_fan_fanspeed,
        &ui_menu_main3,&ui_menu_main_bed,&ui_menu_main5,&ui_menu_restart};
    const UIMenuEntry* const homing[]={&ui_menu_speedmultiply,&ui_menu_fan_fanspeed,
        &ui_menu_main3,&ui_menu_main_bed,&ui_menu_main5,&ui_menu_restart};
    const UIMenuEntry* const paused[]={&ui_menu_stop_print,&ui_menu_speedmultiply,&ui_menu_fan_fanspeed,
        &ui_menu_pause_maintenance,
        &ui_menu_main3,&ui_menu_main_bed,&ui_menu_main5,&ui_menu_restart};
    const UIMenuEntry* const pauseOnly[]={&ui_menu_speedmultiply,&ui_menu_fan_fanspeed,&ui_menu_pause_maintenance,
        &ui_menu_main3,&ui_menu_main_bed,&ui_menu_main5,&ui_menu_restart};
    const UIMenuEntry* const positions[]={&ui_menu_home_all,&ui_menu_go_maintenance,
        &ui_menu_home_x,&ui_menu_home_y,&ui_menu_home_z,&ui_menu_disable_stepper,&ui_menu_output_object};
    const UIMenuEntry* const extruderEntries[]={&ui_menu_quick_flowmultiply,&ui_menu_ext_temp0,
#if NUM_EXTRUDER > 1
        &ui_menu_ext_temp1,
#endif
        &ui_menu_ext_off0,
#if NUM_EXTRUDER > 1
        &ui_menu_ext_off1,&ui_menu_active_extruder,
#endif
    };
    const UIMenuEntry* const bed[]={&ui_menu_bed_temp,&ui_menu_bed_off};
    const UIMenuEntry* const senseOffset[]={&ui_menu_senseoffset_digits,&ui_menu_senseoffset_max};
    const UIMenuEntry* const idleSettings[]={&ui_menu_idle_motor,&ui_menu_idle_heat};
    const UIMenuEntry* const calibration[]={&ui_menu_heat_bed_scan,&ui_menu_mhier_z_scan,&ui_menu_zoffset_z,
        &ui_menu_set_z_mesh_heat_bed,&ui_menu_set_z_scan_start_lift,
#if NUM_EXTRUDER > 1
        &ui_menu_extruder_offset_x,&ui_menu_extruder_offset_y,
#endif
        &ui_menu_conf_wobble};
    const UIMenuEntry* const ports[]={
#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2
        &ui_menu_toggle_230V_output,&ui_menu_light_mode,
#endif
        &ui_menu_x19
#if FET1_IS_ACCESSORY
        ,&ui_menu_toggle_FET1_output
#endif
#if FET2_IS_ACCESSORY
        ,&ui_menu_toggle_FET2_output
#endif
#if X45_IS_CASE_FAN
        ,&ui_menu_case_fan
#endif
    };
    const UIMenuEntry* const configuration[]={&ui_menu_conf_calibration,&ui_menu_conf_dms,&ui_menu_conf_pid,
        &ui_menu_conf_motor,&ui_menu_conf_accel,&ui_menu_conf_feed,&ui_menu_conf_fan,&ui_menu_main_ports,
        &ui_menu_conf_idle,&ui_menu_conf_maintenance};
    const UIMenuEntry* const busyConfiguration[]={&ui_menu_conf_calibration,&ui_menu_conf_dms,
        &ui_menu_conf_motor,&ui_menu_conf_fan,&ui_menu_main_ports,&ui_menu_conf_idle};
    const UIMenuEntry* const idleMotor[]={&ui_menu_motor_x,&ui_menu_motor_y,&ui_menu_motor_z,
        &ui_menu_motor_e0,&ui_menu_motorsteps_e0,
#if NUM_EXTRUDER > 1
        &ui_menu_motor_e1,&ui_menu_motorsteps_e1,
#endif
        &ui_menu_microsteps_xy,&ui_menu_microsteps_e};
    const UIMenuEntry* const busyMotor[]={&ui_menu_motor_x,&ui_menu_motor_y,&ui_menu_motor_z,&ui_menu_motor_e0,
#if NUM_EXTRUDER > 1
        &ui_menu_motor_e1,
#endif
    };
    const UIMenuEntry* const temperatures[]={&ui_menu_pid_ext0_cond,
#if NUM_EXTRUDER > 1
        &ui_menu_pid_ext1_cond,
#endif
        &ui_menu_pid_bed_cond,&ui_menu_conf_preheat};
    const UIMenuEntry* const maintenance[]={&ui_menu_restore_defaults,&ui_menu_eeprom_recovery};
    const UIMenuEntry* const bedPid[]={&ui_menu_pid_choose_robust,&ui_menu_pid_choose_dynamic,
        &ui_menu_pid_choose_drivemin,&ui_menu_pid_choose_drivemax,&ui_menu_pid_choose_PIDmax,
        &ui_menu_pid_choose_sensor,&ui_menu_bed_cutoff};
    orderedEntries(&ui_menu_positions,positions);
    orderedEntries(&ui_menu_extruder,extruderEntries);
    orderedEntries(&ui_menu_bed,bed);
    orderedEntries(&ui_submenu_settings_sense_offset,senseOffset);
    orderedEntries(&ui_menu_idle,idleSettings);
    orderedEntries(&ui_menu_calibration,calibration);
    orderedEntries(&ui_menu_ports,ports);
    orderedEntries(&ui_menu_configuration,configuration);
    orderedEntries(&ui_menu_pid,temperatures);
    orderedEntries(&ui_menu_pid_bed,bedPid);
    orderedEntries(&ui_menu_maintenance_settings,maintenance);
    assert(ui_menu_conf_idle.action==uintptr_t(&ui_menu_idle));
    assert(ui_menu_conf_calibration.action==uintptr_t(&ui_menu_calibration));
    assert(ui_menu_main_ports.action==uintptr_t(&ui_menu_ports));
    assert(ui_menu_main_bed.action==uintptr_t(&ui_menu_bed));
    assert(ui_menu_conf_pid.action==uintptr_t(&ui_menu_pid));
    assert(ui_menu_conf_preheat.action==uintptr_t(&ui_menu_preheat));
    assert(ui_menu_conf_maintenance.action==uintptr_t(&ui_menu_maintenance_settings));
    assert(ui_menu_stop_print.action==uintptr_t(&ui_menu_stop_print_ack));
    assert(ui_menu_restart.action==uintptr_t(&ui_menu_restart_ack));
    assert(ui_menu_stop_print_ack.id==UI_ACTION_STOP_ACK && ui_menu_restart_ack.id==UI_ACTION_RF_RESET_ACK);
    assert(std::string(ui_menu_conf_idle.text)=="Standby" && std::string(ui_menu_conf_calibration.text)=="Calibration");
    assert(std::string(ui_menu_main2.text)=="Position" && std::string(ui_menu_pause_maintenance.text)=="Position");
    assert(std::string(ui_menu_go_maintenance.text)=="Move");
    assert(std::string(ui_menu_conf_preheat.text)==(UI_COLS==16?"Preheat Prof.":"Preheat Profiles"));
    assert(std::string(ui_menu_conf_dms.text)==(UI_COLS==16?"DMS Sensor":"DMS Force Sensor"));
    assert(std::string(ui_menu_main_bed.text)=="Bed" && std::string(ui_menu_bed_off.text)=="Bed Off");
    assert(std::string(ui_menu_pid_bed_cond.text)=="Bed");
    assert(std::string(ui_menu_bed_cutoff.text)=="Bed max. Temp.");
    // The existing Z-offset scan still publishes its own status text.
    assert(std::string(UI_TEXT_ZCALIB)=="Z Calibration");
    assert(std::string(ui_menu_main_ports.text)=="Ports");
    assert(ui_menu_disable_stepper.action==UI_ACTION_DISABLE_STEPPER);
    assert(ui_menu_output_object.action==UI_ACTION_RF_OUTPUT_OBJECT);
    assert(ui_menu_speedmultiply.action==UI_ACTION_FEEDRATE_MULTIPLY);
    assert(ui_menu_quick_flowmultiply.action==UI_ACTION_FLOWRATE_MULTIPLY);
    assert(ui_menu_senseoffset_digits.entryKind==MenuEntryKind::EditAction &&
           ui_menu_senseoffset_digits.action==UI_ACTION_SENSEOFFSET_DIGITS);
    assert(ui_menu_senseoffset_max.entryKind==MenuEntryKind::EditAction &&
           ui_menu_senseoffset_max.action==UI_ACTION_SENSEOFFSET_MAX);
    assert(ui_menu_quick_preheat_a.entryKind==MenuEntryKind::DirectAction &&
           ui_menu_quick_preheat_b.entryKind==MenuEntryKind::DirectAction);
    assert(ui_menu_main2.action==uintptr_t(&ui_menu_positions));
    assert(ui_menu_pause_maintenance.action==uintptr_t(&ui_menu_maintenance));
    for (uint8_t state:menuStates) {
        setMenuState(state);
        const bool printingNow=state & MENU_MODE_PRINTING;
        const bool pausedNow=state & MENU_MODE_PAUSED;
        const bool homingNow=state & MENU_MODE_HOMING;
        const bool idleNow=state==0;
        const bool runningNow=homingNow || (printingNow && !pausedNow);
        if(homingNow) {
            if(printingNow) orderedEntries(&ui_menu_main,printing,true);
            else orderedEntries(&ui_menu_main,homing,true);
        } else if(idleNow) orderedEntries(&ui_menu_main,idle,true);
        else if(!pausedNow) orderedEntries(&ui_menu_main,printing,true);
        else if(!printingNow) orderedEntries(&ui_menu_main,pauseOnly,true);
        else orderedEntries(&ui_menu_main,paused,true);
        if(idleNow) {
            orderedEntries(&ui_menu_configuration,configuration,true);
            orderedEntries(&ui_menu_motor,idleMotor,true);
            orderedEntries(&ui_menu_pid,temperatures,true);
        } else {
            orderedEntries(&ui_menu_configuration,busyConfiguration,true);
            orderedEntries(&ui_menu_motor,busyMotor,true);
            for(unsigned i=0;i<ui_menu_pid.numEntries;++i) assert(!menuEntry(&ui_menu_pid,i)->showEntry());
        }
        unsigned flow=0;
        for(unsigned i=0;i<ui_menu_extruder.numEntries;++i) {
            const auto* e=menuEntry(&ui_menu_extruder,i);
            if(e->entryKind==MenuEntryKind::EditAction && e->action==UI_ACTION_FLOWRATE_MULTIPLY) {
                ++flow; assert(e->showEntry());
            }
        }
        assert(flow==1);
        assert(ui_menu_disable_stepper.showEntry()==idleNow);
        assert(ui_menu_output_object.showEntry()==idleNow);
        assert(ui_menu_conf_pid.showEntry()==idleNow && ui_menu_conf_preheat.showEntry()==idleNow);
        assert(ui_menu_conf_accel.showEntry()==idleNow && ui_menu_conf_feed.showEntry()==idleNow);
        assert(ui_menu_conf_wobble.showEntry()==!runningNow);
        assert(ui_menu_conf_maintenance.showEntry()==idleNow);
        assert(ui_menu_bed_cutoff.showEntry()==idleNow);
        assert(ui_menu_pid_ext0_cond.showEntry()==idleNow);
#if NUM_EXTRUDER > 1
        assert(ui_menu_pid_ext1_cond.showEntry()==idleNow);
#endif
        assert(ui_menu_pid_bed_cond.showEntry()==idleNow);
        assert(ui_menu_quick_preheat_a.showEntry()==idleNow && ui_menu_quick_preheat_b.showEntry()==idleNow);
        assert(ui_menu_quick_cooldown.showEntry()==idleNow);
        orderedEntries(&ui_submenu_settings_sense_offset,senseOffset,true);
        orderedEntries(&ui_menu_ports,ports,true);
    }
    setMenuState(savedState);
}
// CU-068: check every disappearing entry on the reorganized pages,
// not just the two Main/Stop Print examples below. A stale OK may
// reposition the cursor but must never trigger the replacement action.
void cu068ModeTransitions() {
    const auto savedState=menuState();
    UIMenu* pages[]={&ui_menu_main,&ui_menu_positions,&ui_menu_extruder,&ui_menu_ports,
        &ui_menu_configuration,&ui_menu_idle,&ui_menu_calibration,&ui_menu_pid,&ui_menu_pid_bed,&ui_menu_motor};
    unsigned checked=0;
    for (auto* page : pages) for (uint8_t from : menuStates) {
        setMenuState(from);
        std::vector<unsigned> before;
        for (unsigned i=0;i<page->numEntries;++i)
            if (menuEntry(page,i)->showEntry()) before.push_back(i);
        for (uint8_t to : menuStates) {
            setMenuState(to);
            std::vector<unsigned> after;
            for (unsigned i=0;i<page->numEntries;++i)
                if (menuEntry(page,i)->showEntry()) after.push_back(i);
            for (unsigned selected : before) {
                if (std::find(after.begin(),after.end(),selected)!=after.end()) continue;
                UIDisplay panel;
                panel.menuLevel=1; panel.menu[1]=page;
                panel.menuPos[1]=panel.menuTop[1]=selected;
                panel.activeAction=123; panel.confirmation_=1;
                panel.okAction();
                assert(!panel.executed && !panel.finished && !panel.activeAction && !panel.confirmation_);
                ++checked;
                if(after.empty()) {
                    assert(page==&ui_menu_pid && panel.menuLevel==0 && panel.menuPos[1]==0 && panel.menuTop[1]==0);
                    continue;
                }
                auto following=std::upper_bound(after.begin(),after.end(),selected);
                const unsigned expected=following==after.begin()?after.front():*--following;
                assert(panel.menuLevel==1 && panel.menu[1]==page && panel.menuPos[1]==expected);
                unsigned selectors=0;
                for (uint8_t row=0;row<UI_ROWS;++row) {
                    panel.renderNormalRow(row);
                    selectors+=panel.printCols[0]==char(CHAR_SELECTOR);
                }
                assert(selectors==1);
            }
        }
    }
    // Independent inventory: Main 56, Position 42, Configuration 28,
    // Calibration 29+14*tools, Temperatures 14+7*tools, Bed PID 7,
    // Stepper 14+7*tools. Wobble is available in both pause masks;
    // each of the three heat actions has one visible state and seven hidden.
    assert(checked==190+28*NUM_EXTRUDER);
    setMenuState(savedState);
}
void chooseEntry(const UIMenuEntry* target) {
    auto* page=const_cast<UIMenu*>(uid.menu[uid.menuLevel]);
    for(unsigned i=0;i<page->numEntries;++i) if(menuEntry(page,i)==target) {
        assert(target->showEntry());
        uid.menuPos[uid.menuLevel]=i;
        uid.okAction();
        return;
    }
    assert(false && "requested entry absent from actual live page");
}
void openConfiguration() {
    setMenuState(0);
    uid.executed=uid.finished=uid.activeAction=uid.confirmation_=0;
    show(&ui_menu_main,1);
    chooseEntry(&ui_menu_main5);
    assert(uid.menuLevel==2 && uid.menu[2]==&ui_menu_configuration);
}
void linkedAncestorGuards() {
    // These pages deliberately keep visible children. Only the actual live
    // parent edge can revoke an already-open editor or confirmation page.
    const unsigned routes=NUM_EXTRUDER>1?8:7;
    unsigned checked=0;
    for(unsigned route=0;route<routes;++route) for(uint8_t state:menuStates) {
        const bool running=(state & MENU_MODE_HOMING) ||
            ((state & MENU_MODE_PRINTING) && !(state & MENU_MODE_PAUSED));
        if(!state || (route==6 && !running)) continue; // Wobble remains available in pause.
        for(unsigned event=0;event<4;++event) {
            openConfiguration();
            if(route==0) { chooseEntry(&ui_menu_conf_accel); chooseEntry(&ui_menu_accel_printx); }
            if(route==1) { chooseEntry(&ui_menu_conf_feed); chooseEntry(&ui_menu_feedrate_maxx); }
            if(route==2) {
                chooseEntry(&ui_menu_conf_pid); chooseEntry(&ui_menu_conf_preheat);
                chooseEntry(&ui_menu_preheat_a_bed);
            }
            if(route==3) {
                chooseEntry(&ui_menu_conf_pid); chooseEntry(&ui_menu_pid_bed_cond);
                chooseEntry(&ui_menu_bed_cutoff);
            }
            if(route==4) {
                chooseEntry(&ui_menu_conf_pid); chooseEntry(&ui_menu_pid_ext0_cond);
                chooseEntry(&ui_menu_pid_choose_robust);
            }
            if(route==5) {
                chooseEntry(&ui_menu_conf_maintenance); chooseEntry(&ui_menu_restore_defaults);
            }
            if(route==6) {
                chooseEntry(&ui_menu_conf_calibration); chooseEntry(&ui_menu_conf_wobble);
                chooseEntry(&ui_menu_wobble_fix_pxy);
            }
#if NUM_EXTRUDER > 1
            if(route==7) { chooseEntry(&ui_menu_conf_calibration); chooseEntry(&ui_menu_extruder_offset_x); }
#endif
            assert(uid.menuLevel>=3);
            uid.confirmation_=1;
            const auto writes=HAL::writes.size();
            const auto candidate=uid.bedCutoffCandidate_;
            setMenuState(state);
            if(event==0) uid.redraw();
            if(event==1) uid.okAction();
            if(event==2) uid.nextPreviousAction(1);
            if(event==3) uid.nextPreviousAction(-1);
            const bool calibration=route>=6;
            assert(uid.menuLevel==(calibration?3:2));
            assert(uid.menu[uid.menuLevel]==(calibration?&ui_menu_calibration:&ui_menu_configuration));
            assert(!uid.executed && !uid.finished && !uid.activeAction && !uid.confirmation_);
            assert(uid.bedCutoffCandidate_==candidate && HAL::writes.size()==writes);
            const auto* current=menuEntry(const_cast<UIMenu*>(uid.menu[uid.menuLevel]),uid.menuPos[uid.menuLevel]);
            assert(current->showEntry());
            ++checked;
        }
    }
    assert(checked==(6*7+5+(NUM_EXTRUDER>1?7:0))*4);
    // A nonlinked message is a modal boundary, not a removable menu child.
    // Keep it while a hidden ancestor waits below; dismissing it then validates
    // that stale ancestor before the old editor can receive another event.
    for(bool recovery:{false,true}) for(uint8_t state:menuStates) if(state) {
        openConfiguration(); chooseEntry(&ui_menu_conf_accel); chooseEntry(&ui_menu_accel_printx);
        const auto oldAction=uid.activeAction;
        uid.showMessage("Fixture message",recovery?EEPROM::recoveryDialogTag():"Owner message",nullptr,nullptr);
        assert(uid.menuLevel==4 && uid.menu[4]==&ui_menu_message);
        EEPROM::pending=recovery; EEPROM::ackOK=false; EEPROM::ackCalls=0;
        setMenuState(state); uid.redraw(); uid.adjustMenuPos();
        assert(uid.menuLevel==4 && uid.menu[4]==&ui_menu_message && uid.activeAction==oldAction);
        assert(!uid.executed && !uid.finished && !EEPROM::ackCalls);
        uid.okAction();
        if(recovery) {
            assert(uid.menuLevel==4 && EEPROM::ackCalls==1 && !uid.finished);
            EEPROM::ackOK=true; uid.okAction();
            assert(uid.menuLevel==3 && EEPROM::ackCalls==2 && !uid.finished);
        } else {
            assert(uid.menuLevel==3 && uid.finished==UI_ACTION_DUMMY && !EEPROM::ackCalls);
        }
        uid.finished=0; uid.redraw();
        assert(uid.menuLevel==2 && uid.menu[2]==&ui_menu_configuration && !uid.activeAction);
        assert(!uid.executed && !uid.finished);
        EEPROM::pending=false; EEPROM::ackOK=false;
    }
    // The selected edge must match the child. An unrelated explicit push
    // cannot be identified as the selected Acceleration submenu.
    openConfiguration();
    uid.menuPos[2]=4; // actual Acceleration link
    uid.pushMenu((void*)&ui_menu_feedrate);
    setMenuState(MENU_MODE_HOMING); uid.adjustMenuPos();
    assert(uid.menuLevel==3 && uid.menu[3]==&ui_menu_feedrate);
    uid.exitmenu(); setMenuState(0);
    EEPROM::ackCalls=0; uid.executed=uid.finished=0;
}
void portsAlignment() {
    const char* prefixes[]={
#if MOTHERBOARD == DEVICE_TYPE_RF2000 || MOTHERBOARD == DEVICE_TYPE_RF2000v2
        "230V ","Light ",
#endif
        "X19 "
#if FET1_IS_ACCESSORY
        ,"X42 "
#endif
#if FET2_IS_ACCESSORY
        ,"X44 "
#endif
#if X45_IS_CASE_FAN
        ,"X45 "
#endif
    };
    assert(sizeof(prefixes)/sizeof(prefixes[0])==ui_menu_ports.numEntries);
    setMenuState(0);
    const unsigned count=ui_menu_ports.numEntries;
    const unsigned lastTop=count>UI_ROWS?count-UI_ROWS:0;
    auto expect=[&](unsigned selected,unsigned top,bool accessoryOn,unsigned fanMode) {
        (void)fanMode;
        assert(uid.menuPos[uid.menuLevel]==selected && uid.menuTop[uid.menuLevel]==top);
        for(unsigned row=0;row<UI_ROWS;++row) {
            const unsigned index=top+row;
            if(index>=count) { rowIs(row,' ',""); continue; }
            std::string value=accessoryOn?"On":"Off";
#if X45_IS_CASE_FAN
            if(index==count-1)value=fanMode==2?"Auto":fanMode==1?"On":"Off";
#endif
            rowIs(row,index==selected?CHAR_SELECTOR:' ',std::string(prefixes[index])+value);
            assert(uid.lcd[row].substr(1+std::strlen(prefixes[index]),value.size())==value);
        }
    };
    // All three X45 modes are independent of every accessory output.
    for(bool accessoryOn:{false,true}) for(unsigned fanMode=0;fanMode<=(X45_IS_CASE_FAN?2U:0U);++fanMode) {
        AccessoryOutputs::resetFixture(accessoryOn);
#if X45_IS_CASE_FAN
        CaseFan::selected=static_cast<CaseFan::Mode>(fanMode);
#endif
        for(unsigned selected=0;selected<count;++selected) {
            show(&ui_menu_ports,selected);
            expect(selected,selected>=UI_ROWS?selected+1-UI_ROWS:0,accessoryOn,fanMode);
        }
        // Enter through Configuration, then use real navigation to scroll the
        // fifth entry into view, wrap, and scroll back up to the first entry.
        openConfiguration();
        chooseEntry(&ui_menu_main_ports); uid.redraw();
        assert(uid.menuLevel==3 && uid.menu[3]==&ui_menu_ports);
        expect(0,0,accessoryOn,fanMode);
        for(unsigned selected=1;selected<count;++selected) {
            uid.nextPreviousAction(1); uid.redraw();
            expect(selected,selected>=UI_ROWS?selected+1-UI_ROWS:0,accessoryOn,fanMode);
        }
        uid.nextPreviousAction(1); uid.redraw();
        expect(0,0,accessoryOn,fanMode);
        uid.nextPreviousAction(-1); uid.redraw();
        expect(count-1,lastTop,accessoryOn,fanMode);
#if X45_IS_CASE_FAN
        assert(menuEntry(&ui_menu_ports,count-1)==&ui_menu_case_fan);
        const unsigned stores=EEPROM::portStores[3], calls=CaseFan::setCalls;
        const unsigned next[]={2,0,1};
        unsigned wanted=fanMode;
        for(unsigned press=1;press<=3;++press) {
            wanted=next[wanted];
            uid.okAction();uid.redraw();
            assert(uid.executed==UI_ACTION_CASE_FAN && unsigned(CaseFan::mode())==wanted);
            assert(CaseFan::setCalls==calls+press && EEPROM::portStores[3]==stores+press);
            assert(EEPROM::storedModes[3]==wanted);
            for(auto value:AccessoryOutputs::values)assert(value==accessoryOn);
            expect(count-1,lastTop,accessoryOn,wanted);
        }
        assert(wanted==fanMode);
#endif
        unsigned top=lastTop;
        for(unsigned selected=count-1;selected>0;--selected) {
            uid.nextPreviousAction(-1); uid.redraw();
            if(selected-1<top)top=selected-1;
            expect(selected-1,top,accessoryOn,fanMode);
        }
    }
    AccessoryOutputs::resetFixture(false);
#if X45_IS_CASE_FAN
    CaseFan::selected=CaseFan::Mode::Auto;
#endif
    uid.executed=0;
}
// Same RF2000 single-tool executable, two independent sets of factory settings.
// Exercise real navigation, mode changes, LCD rows and requests to the storage layer.
void singlePrinterPorts() {
#if MOTHERBOARD == DEVICE_TYPE_RF2000 && NUM_EXTRUDER == 1 && FET2_IS_ACCESSORY
    using AccessoryOutputs::Output;
    for(bool water:{false,true}) {
        AccessoryOutputs::resetFixture(false);
        CaseFan::selected=CaseFan::Mode::Auto;
        for(unsigned i=0;i<4;++i) {
            EEPROM::portStores[i]=0;
            EEPROM::storedModes[i]=i==3?2:0;
        }
        openConfiguration();
        chooseEntry(&ui_menu_main_ports);
        assert(uid.menu[uid.menuLevel]==&ui_menu_ports);
        const unsigned target=water?2:4; // X19 or X44
        for(unsigned i=0;i<target;++i)uid.nextPreviousAction(1);
        for(unsigned press=1;press<=(water?2U:1U);++press) {
            uid.okAction();
            uid.redraw();
            assert(uid.executed==(water?UI_ACTION_X19_OUTPUT:UI_ACTION_FET2_OUTPUT));
            rowIs(target-uid.menuTop[uid.menuLevel],CHAR_SELECTOR,
                  water?(press==1?"X19 Auto":"X19 On"):"X44 Auto");
            for(unsigned channel=0;channel<4;++channel) {
                const bool changed=channel==(water?0U:2U);
                assert(EEPROM::portStores[channel]==(changed?press:0U));
                assert(EEPROM::storedModes[channel]==(changed?(press==1?2:1):(channel==3?2:0)));
            }
        }
        assert(!AccessoryOutputs::state(Output::Mains) && !AccessoryOutputs::state(Output::CaseLight));
        assert(AccessoryOutputs::state(Output::X19)==(water?1:0));
        assert(!AccessoryOutputs::state(Output::Fet1));
        assert(AccessoryOutputs::state(Output::Fet2)==(water?0:2));
        assert(CaseFan::mode()==CaseFan::Mode::Auto);
        openConfiguration();
        chooseEntry(&ui_menu_main_ports);
        const char* rows[]={"230V Off","Light Off",water?"X19 On":"X19 Off",
                            "X42 Off",water?"X44 Off":"X44 Auto","X45 Auto"};
        assert(ui_menu_ports.numEntries==6);
        for(unsigned i=0;i<6;++i) {
            if(i)uid.nextPreviousAction(1);
            uid.redraw();
            rowIs(i-uid.menuTop[uid.menuLevel],CHAR_SELECTOR,rows[i]);
        }
    }
    AccessoryOutputs::resetFixture(false);
    uid.executed=0;
#endif
}
void wobblePauseTransitions() {
    UIMenu* pages[]={&ui_menu_main,&ui_menu_positions,&ui_menu_extruder,&ui_menu_ports,
        &ui_menu_configuration,&ui_menu_idle,&ui_menu_calibration,&ui_menu_pid,&ui_menu_pid_bed,&ui_menu_motor};
    for(uint8_t state:menuStates) if(state & MENU_MODE_PAUSED) {
        // The extra derived transition bit changes only Wobble visibility.
        // Live heating actions and the ordinary Pause Position route retain
        // their independently tested lifecycle filters.
        for(auto* page:pages) for(unsigned i=0;i<page->numEntries;++i) {
            const auto* entry=menuEntry(page,i);
            setMenuState(state);
            const bool before=entry->showEntry();
            Printer::pause.settled=false;
            assert(entry->showEntry()==(entry==&ui_menu_conf_wobble?false:before));
        }
        for(unsigned event=0;event<4;++event) {
            openConfiguration();
            setMenuState(state & ~MENU_MODE_HOMING);
            chooseEntry(&ui_menu_conf_calibration); chooseEntry(&ui_menu_conf_wobble);
            chooseEntry(&ui_menu_wobble_fix_pxy);
            assert(uid.menuLevel==4 && uid.activeAction==UI_ACTION_WOBBLE_FIX_PHASEXY);
            uid.confirmation_=1;
            const auto writes=HAL::writes.size();
            setMenuState(state|MENU_MODE_PAUSE_TRANSITION);
            if(event==0) uid.redraw();
            if(event==1) uid.okAction();
            if(event==2) uid.nextPreviousAction(1);
            if(event==3) uid.nextPreviousAction(-1);
            assert(uid.menuLevel==3 && uid.menu[3]==&ui_menu_calibration);
            assert(!uid.executed && !uid.finished && !uid.activeAction && !uid.confirmation_);
            assert(HAL::writes.size()==writes);
        }
    }
    setMenuState(0);
}
void visibility() {
    reorganizedMenus();
    std::set<UIMenu*> seen;
    auditMenus(&ui_menu_main,seen);
    for (auto page : ui_pages) {
        assert(static_cast<uint8_t>(page->pageKind)==0 && page->numEntries==4);
        auditMenus(page,seen);
    }
    assert(seen.count(&ui_menu_extruder));
    assert(finishIds.size()==6);
    for (int id : finishIds) {
        assert(std::any_of(seen.begin(),seen.end(),[id](UIMenu* page){
            return page->pageKind==MenuPageKind::Modification && page->id==id;
        }));
    }
    visibilityRendering=true;
    cu068ModeTransitions();
    linkedAncestorGuards();
    wobblePauseTransitions();
    singlePrinterPorts();
    portsAlignment();
    setMenuState(0);
    // Position retains its one Move route; Extruder has no redundant route.
    // Enter and leave through the actual remaining menu record.
    for (UIMenu* parent : {&ui_menu_positions,&ui_menu_extruder}) {
        unsigned jogEntries=0;
        for (int i=0;i<parent->numEntries;++i) {
            const auto* entry=menuEntry(parent,i);
            if (static_cast<uint8_t>(entry->entryKind)!=2 || entry->action!=uintptr_t(&ui_menu_maintenance)) continue;
            ++jogEntries;
            assert(entry->showEntry());
            show(parent,i); uid.okAction();
            assert(uid.maintenanceOpen() && uid.menu[2]==&ui_menu_maintenance);
            uid.menuEsc();
            assert(!uid.maintenanceOpen() && uid.menu[1]==parent);
        }
        assert(jogEntries==(parent==&ui_menu_positions?1U:0U));
    }
    setMenuState(0);
    assert(menuEntry(&ui_menu_calibration,0)==&ui_menu_heat_bed_scan);
    assert(menuEntry(&ui_menu_calibration,1)==&ui_menu_mhier_z_scan);
    const auto bed=Extruder::bed, hotend=Extruder::hotend;
    show(&ui_menu_calibration,0);
    uid.okAction();
    assert(bedScanRequests==1 && uid.menuLevel==0);
    // Admission can open an error page; exiting the menu after launch would hide it.
    denyBedScan=true;
    show(&ui_menu_calibration,0);
    uid.okAction();
    assert(bedScanRequests==2 && uid.menuLevel==1 && uid.menu[1]==&ui_menu_message);
    assert(Extruder::bed==bed && Extruder::hotend==hotend);
    for(uint8_t mode : {MENU_MODE_PRINTING,MENU_MODE_PAUSED}) {
        setMenuState(mode);
        assert(!ui_menu_heat_bed_scan.showEntry());
    }
    setMenuState(0);
    uid.executed=uid.finished=0;
    // A vanished Position selection moves to Fan Speed without executing
    // its newly selected replacement on that same physical OK.
    show(&ui_menu_main,3);
    cursorAt(2);
    setMenuState(MENU_MODE_PRINTING);
    uid.okAction();
    assert(uid.menuLevel==1 && uid.menuPos[1]==2 && uid.menuTop[1]==0);
    assert(!uid.executed && !uid.finished && !uid.activeAction);
    uid.redraw(); cursorAt(2);
    uid.okAction();
    assert(uid.menuLevel==1 && uid.activeAction==UI_ACTION_FANSPEED);
    assert(!uid.executed && !uid.finished);
    // A vanished Stop Print selects Speed Multiply, also without editing
    // or executing it until another physical OK.
    show(&ui_menu_main,0); cursorAt(0);
    setMenuState(0);
    uid.okAction();
    assert(uid.menuLevel==1 && uid.menuPos[1]==1 && uid.menuTop[1]==0);
    assert(!uid.executed && !uid.finished && !uid.activeAction);
    uid.redraw(); cursorAt(0);
    uid.okAction(); assert(uid.menuLevel==1 && uid.activeAction==UI_ACTION_FEEDRATE_MULTIPLY);
    // Both paused-state masks use the same Position label and go directly
    // to Move, returning directly to Main when closed.
    for(uint8_t mode:{MENU_MODE_PAUSED,MENU_MODE_PRINTING|MENU_MODE_PAUSED}) {
        setMenuState(mode);
        show(&ui_menu_main,4);
        uid.okAction();
        assert(uid.menuLevel==2 && uid.menu[2]==&ui_menu_maintenance && uid.maintenanceOpen());
        uid.menuEsc();
        assert(uid.menuLevel==1 && uid.menu[1]==&ui_menu_main && !uid.maintenanceOpen());
    }
    // Pause Position disappears in idle, where the ordinary Position link
    // becomes the predecessor. No hidden homing/disable route is added.
    setMenuState(MENU_MODE_PRINTING|MENU_MODE_PAUSED);
    show(&ui_menu_main,4); cursorAt(3);
    setMenuState(0);
    uid.redraw(); assert(uid.menuPos[1]==3 && uid.menuTop[1]==0); cursorAt(2);
    uid.okAction(); assert(uid.menu[2]==&ui_menu_positions);
    // Maintenance has two idle-only records. Starting a print or pause
    // while it is open must unwind to Configuration without a side effect.
    for(uint8_t mode:menuStates) if(mode) {
        for(unsigned selected=0;selected<2;++selected) for(unsigned event=0;event<4;++event) {
            setMenuState(0); uid.executed=uid.finished=0;
            show(&ui_menu_configuration,9);
            uid.okAction();
            assert(uid.menuLevel==2 && uid.menu[2]==&ui_menu_maintenance_settings);
            uid.menuPos[2]=selected; uid.redraw();
            setMenuState(mode);
            if(event==0) uid.redraw();
            if(event==1) uid.okAction();
            if(event==2) uid.nextPreviousAction(1);
            if(event==3) uid.nextPreviousAction(-1);
            assert(uid.menuLevel==1 && uid.menu[1]==&ui_menu_configuration);
            assert(uid.menuPos[1]==8);
            assert(!uid.executed && !uid.finished && !uid.activeAction);
        }
    }
    // The test-only two-item parent/child retains the generic empty-menu
    // stress case, including navigation before the next refresh.
    static const uint8_t busy=MENU_MODE_BUSY;
    static UIMenuEntry itemA={"Fixture A",ui_menu_quick_cooldown.entryKind,UI_ACTION_COOLDOWN,0,busy};
    static UIMenuEntry itemB={"Fixture B",ui_menu_quick_cooldown.entryKind,UI_ACTION_COOLDOWN,0,busy};
    static const UIMenuEntry* const childEntries[]={&itemA,&itemB};
    static UIMenu child={MenuPageKind::Submenu,0,2,childEntries};
    static UIMenuEntry parentEntry={"Fixture menu",MenuEntryKind::Link,reinterpret_cast<uintptr_t>(&child),0,0};
    static UIMenuEntry fallback={"Fixture fallback",MenuEntryKind::DirectAction,UI_ACTION_COOLDOWN,0,0};
    static const UIMenuEntry* const parentEntries[]={&fallback,&parentEntry};
    static UIMenu parent={MenuPageKind::Submenu,0,2,parentEntries};
    for(uint8_t mode : menuStates) if(mode) {
        for(int event=0;event<4;++event) {
            setMenuState(0); uid.executed=uid.finished=0;
            show(&parent,1); cursorAt(1);
            uid.okAction();
            assert(uid.menuLevel==2 && uid.menu[2]==&child);
            uid.nextPreviousAction(1); uid.redraw(); cursorAt(1);
            assert(uid.menuPos[2]==1 && uid.menuTop[2]==0);
            setMenuState(mode);
            if(event==0) uid.redraw();
            if(event==1) uid.okAction();
            if(event==2) uid.nextPreviousAction(1);
            if(event==3) uid.nextPreviousAction(-1);
            assert(uid.menuLevel==1 && uid.menu[1]==&parent);
            assert(uid.menuPos[1]==1 && uid.menuTop[1]==0 && uid.menuPos[2]==0 && uid.menuTop[2]==0);
            assert(!uid.executed && !uid.finished && !uid.activeAction);
            uid.nextPreviousAction(-1); uid.redraw(); cursorAt(0);
            uid.okAction(); assert(uid.executed==UI_ACTION_COOLDOWN);
        }
    }
    // The configuration menu has one unconditional carrier selector,
    // two raw endpoints, and the same demand edit as the main menu.
    setMenuState(0); uid.executed=uid.finished=0;
    assert(ui_menu_settings_fan.numEntries==4);
    assert(menuEntry(&ui_menu_settings_fan,0)==&ui_menu_fan_carrier);
    assert(menuEntry(&ui_menu_settings_fan,3)==&ui_menu_fan_fanspeed);
    show(&ui_menu_settings_fan,0);
    uid.okAction(); assert(uid.activeAction==UI_ACTION_FAN_CARRIER);
    HAL::fanDivisor=1;
    for(uint8_t next:{2,3,7,0,1}) {
        uid.changeSetting(UI_ACTION_FAN_CARRIER,1);
        assert(HAL::fanDivisor==next);
    }
    for(uint8_t next:{0,7,3,2,1}) {
        uid.changeSetting(UI_ACTION_FAN_CARRIER,-1);
        assert(HAL::fanDivisor==next);
    }
    HAL::fanMinDuty=1; HAL::fanMaxDuty=254;
    uid.changeSetting(UI_ACTION_FAN_PART_FAN_PWM_MAX,1);
    assert(HAL::fanMaxDuty==255);
    auto writes=HAL::writes.size();
    uid.changeSetting(UI_ACTION_FAN_PART_FAN_PWM_MAX,1);
    assert(HAL::fanMaxDuty==255 && HAL::writes.size()==writes);
    for(int i=0;i<254;++i) uid.changeSetting(UI_ACTION_FAN_PART_FAN_PWM_MIN,1);
    assert(HAL::fanMinDuty==254);
    writes=HAL::writes.size();
    uid.changeSetting(UI_ACTION_FAN_PART_FAN_PWM_MIN,1);
    uid.changeSetting(UI_ACTION_FAN_PART_FAN_PWM_MAX,-1);
    EEPROM::storeFanDuty(false,255);
    EEPROM::storeFanDivisor(4);
    EEPROM::storeFanDivisor(5);
    EEPROM::storeFanDivisor(6);
    assert(HAL::fanMinDuty==254 && HAL::fanMaxDuty==255 && HAL::fanDivisor==1 && HAL::writes.size()==writes);
    HAL::fanMinDuty=1; HAL::fanMaxDuty=254;
    HAL::fanSpeed=0; uid.changeSetting(UI_ACTION_FANSPEED,-1); assert(!HAL::fanSpeed);
    HAL::fanSpeed=255; uid.changeSetting(UI_ACTION_FANSPEED,1); assert(HAL::fanSpeed==255);
    uid.okAction(); assert(!uid.activeAction);
    setMenuState(0); visibilityRendering=false;
}
// Transmit each bounded row, then check physical clipping of longer input.
// Both paths exercise empty/full rows, padding and both LCD geometries.
static void directRows() {
    UIDisplay u;
    unsigned cases=0;
    for(unsigned row=0; row<UI_ROWS; ++row) {
        for(unsigned n=0; n<=UI_COLS+8; ++n) {
            std::string source;
            for(unsigned i=0;i<n;++i) source+=char('A'+i%26);
            std::string expected=source.substr(0,UI_COLS);
            expected.resize(UI_COLS,' ');
            u.printRow(row,source.c_str());
            assert(u.lcd[row]==expected);
            if(n<=UI_COLS) {
                strcpy(u.printCols,source.c_str());
                u.printRow(row,u.printCols);
                assert(u.lcd[row]==expected);
                assert(std::string(u.printCols)==source);
            }
            assert(u.rowGuard==0xa5);
            ++cases;
        }
    }
    assert(cases==UI_ROWS*(UI_COLS+9));
}
// The selector and submenu arrow stay in their physical columns, even when
// text reaches/exceeds the display width. Editing retains the selected mark.
static void rowBoundaries() {
    for(unsigned n=0;n<=UI_COLS+8;++n) {
        const std::string text(n,'A');
        const UIMenuEntry submenu={text.c_str(),MenuEntryKind::Link,UI_ACTION_DUMMY,0,0};
        const UIMenuEntry edit={text.c_str(),MenuEntryKind::EditAction,UI_ACTION_PREHEAT_A_BED,0,0};
        const UIMenuEntry action={text.c_str(),MenuEntryKind::DirectAction,UI_ACTION_DUMMY,0,0};
        const UIMenuEntry* const entries[]={&submenu,&edit,&action};
        const UIMenu fixture={MenuPageKind::Submenu,0,3,entries};
        for(unsigned selected=0;selected<3;++selected) {
            for(unsigned editing=0;editing<2;++editing) {
                const int active=editing?UI_ACTION_PREHEAT_A_BED:0;
                uid.rowGuard=0xa5;
                show(&fixture,selected,active);
                for(unsigned r=0;r<3;++r) {
                    const char marker=r==1 && editing?CHAR_SELECTED:
                        (r==selected?CHAR_SELECTOR:' ');
                    const unsigned width=r==0?UI_COLS-2:UI_COLS-1;
                    std::string expected=(marker==CHAR_SELECTOR?char(0):marker)+text.substr(0,width);
                    expected.resize(r==0?UI_COLS-1:UI_COLS,' ');
                    if(r==0) expected+=CHAR_RIGHT;
                    assert(uid.lcd[r]==expected);
                }
                assert(uid.lcd[3]==std::string(UI_COLS,' '));
                assert(uid.rowGuard==0xa5 && uid.printCols[UI_COLS]==0);
            }
        }
    }
}
// Exercise the real PID links under reordered entries and different parent depths.
static void pidMenuContext() {
    UIMenu* expected[] = {&ui_menu_pid_ext0,
#if NUM_EXTRUDER > 1
                          &ui_menu_pid_ext1,
#endif
                          &ui_menu_pid_bed};
    const UIMenuEntry* links[] = {&ui_menu_pid_ext0_cond,
#if NUM_EXTRUDER > 1
                                &ui_menu_pid_ext1_cond,
#endif
                                &ui_menu_pid_bed_cond};
    const UIMenuEntry* reversed[NUM_TEMPERATURE_LOOPS];
    for (unsigned heater=0;heater<NUM_TEMPERATURE_LOOPS;++heater) {
        assert(menuEntry(&ui_menu_pid,heater)==links[heater]);
        assert(reinterpret_cast<UIMenu*>(links[heater]->action)==expected[heater]);
        assert(expected[heater]->entries==(heater==NUM_EXTRUDER ? ui_menu_pid_bed_entries : ui_menu_pid_choose_entries));
        reversed[NUM_TEMPERATURE_LOOPS-1-heater]=links[heater];
    }
    UIMenu reordered = {MenuPageKind::Submenu,0,NUM_TEMPERATURE_LOOPS,reversed};
    UIMenu* prefixes[]={&ui_menu_main,&ui_menu_configuration,&ui_menu_idle};
    for (unsigned heater=0;heater<NUM_TEMPERATURE_LOOPS;++heater)
        for (unsigned prefix=0;prefix<3;++prefix)
            for (unsigned method=0;method<2;++method) {
                UIDisplay panel;
                for (unsigned i=0;i<prefix;++i) panel.pushMenu((void*)prefixes[i]);
                panel.pushMenu((void*)&reordered);
                panel.menuPos[panel.menuLevel]=NUM_TEMPERATURE_LOOPS-1-heater;
                panel.okAction();
                assert(panel.menu[panel.menuLevel]==expected[heater] && panel.pidMenuHeater()==heater);
                panel.menuPos[panel.menuLevel]=method;
                panel.okAction();
                assert(panel.menu[panel.menuLevel]==(method?&ui_menu_pid_choose_dynamic_ack:&ui_menu_pid_choose_robust_ack));
                assert(panel.pidMenuHeater()==heater);
                panel.menuEsc();
                assert(panel.pidMenuHeater()==heater);
                panel.menuEsc();
                assert(panel.pidMenuHeater()==NUM_TEMPERATURE_LOOPS);
                panel.exitmenu();
                assert(panel.pidMenuHeater()==NUM_TEMPERATURE_LOOPS);
            }
}
// Plain rows must not be interpreted as executable/filterable UIMenuEntry data.
// Exercise both macro layouts, action indentation, PID row alignment and OK.
static void compactPages() {
    show(&compact_info_fixture,0);
    for (unsigned r=0;r<UI_ROWS;++r) {
        std::string expected=static_cast<const char* const*>(compact_info_fixture.entries)[r];
        expected.resize(UI_COLS,' ');
        assert(uid.lcd[r]==expected);
    }
    show(&compact_edit_fixture,0);
    rowIs(0,' ',"First"); rowIs(1,' ',"Second");
    rowIs(2,' ',""); rowIs(3,' ',"");
    uid.finished=0;
    uid.okAction();
    assert(uid.finished==UI_ACTION_DUMMY && uid.menuLevel==0);
    visibilityRendering=true;
    UIMenu* pages[]={&ui_menu_pid_choose_robust_ack,&ui_menu_pid_choose_dynamic_ack};
    const char* labels[]={"Less overshoot","Faster response"};
    for(unsigned i=0;i<2;++i) {
        show(pages[i],0);
        std::string expected=labels[i]; expected.resize(UI_COLS,' ');
        assert(uid.lcd[1]==expected);
        assert(uid.lcd[0][0]==' '); // Existing indentation on the other rows.
    }
    show(&ui_menu_maintenance,0);
    for(unsigned row=0;row<4;++row) {
        assert(uid.lcd[row].substr(UI_COLS-9)==std::string(1,"XYZE"[row])+":   0.00");
    }
    assert(uid.lcd[3].substr(0,UI_COLS-9)==std::string(UI_COLS-9,' '));
    assert(uid.lcd[1].find("OK")!=std::string::npos);
    uid.menuLevel=0; uid.menuPos[0]=0; uid.redraw();
    assert(uid.lcd[0][0]=='\005'); // Fixed thermometer glyph survives in both widths.
    visibilityRendering=false;
}
// Recovery acknowledgment is a physical-OK operation on the tagged
// dialog, not a string comparison or a generic menu action.
static void recoveryDialog() {
    UIDisplay u;
    char sameText[]="EEPROM recovery";
    for (unsigned bits=0;bits<16;++bits) {
        const bool tagged=bits&1, pending=bits&2, accepted=bits&4, uiError=bits&8;
        u.menuLevel=2; u.menu[1]=&ui_menu_main; u.menuPos[1]=1;
        u.menu[2]=&ui_menu_message; u.menuPos[2]=0;
        u.messageLine2=tagged?EEPROM::recoveryDialogTag():sameText;
        EEPROM::pending=pending; EEPROM::ackOK=accepted; EEPROM::ackCalls=0;
        Printer::uiError=uiError; u.finished=0; u.executed=0;
        u.okAction();
        if (tagged && pending) {
            assert(EEPROM::ackCalls==1 && !u.finished && !u.executed);
            assert(u.menuLevel==(accepted?1:2));
            assert(Printer::uiError==uiError);
        } else {
            assert(EEPROM::ackCalls==0 && !u.executed);
            assert(!Printer::uiError);
            assert(u.menuLevel==(uiError?2:1));
            assert(u.finished==(uiError?0:UI_ACTION_DUMMY));
        }
    }
    EEPROM::pending=false; EEPROM::ackOK=false; EEPROM::ackCalls=0; Printer::uiError=false;
}
static void physicalConfirmation() {
    UIDisplay panel;
    visibilityRendering=true;
    panel.menuLevel=1; panel.menu[1]=&ui_menu_pid_choose_robust_ack;
    panel.changeSwitchCase(UI_ACTION_CHOOSE_PID_ROBUST,1);
    assert(panel.confirmation_ && panel.confirmationRows_==UI_ROWS);
    for(unsigned i=0;i<UI_ROWS*(UI_COLS+1);++i){
        panel.mainSwitchCase(UI_ACTION_OK);
        assert(panel.confirmation_ && !panel.finished);
        panel.refreshPage(); // periodic updates cannot postpone a confirmation
        panel.serviceDisplay();
    }
    assert(!panel.confirmationRows_);
    panel.mainSwitchCase(UI_ACTION_OK);
    assert(panel.finished==UI_ACTION_CHOOSE_PID_ROBUST && !panel.confirmation_);
    panel.refreshPage();
    panel.mainSwitchCase(UI_ACTION_OK);
    assert(panel.menuLevel==1 && panel.menu[1]==&ui_menu_main);

    EEPROM::pending=EEPROM::ackOK=true;
    EEPROM::ackCalls=0;
    panel.showMessage("Info",EEPROM::recoveryDialogTag(),"verify","OK");
    for(unsigned i=0;i<UI_ROWS*(UI_COLS+1);++i){
        panel.mainSwitchCase(UI_ACTION_OK); assert(!EEPROM::ackCalls);
        panel.serviceDisplay();
    }
    panel.mainSwitchCase(UI_ACTION_OK);
    assert(EEPROM::ackCalls==1 && panel.menuLevel==1);
    EEPROM::pending=EEPROM::ackOK=false;

    panel.pushMenu((void*)&ui_menu_bed_cutoff_edit);
    panel.mainSwitchCase(UI_ACTION_OK);
    assert(panel.menuLevel==2 && panel.finished!=UI_ACTION_BED_CUTOFF);
    panel.redraw();
    const auto fullRow=[](std::string value) {value.resize(UI_COLS,' ');return value;};
    assert(panel.lcd[0]==fullRow(" Bed max. Temp."));
    for(uint8_t cutoff:{40,150}) {
        panel.bedCutoffCandidate_=cutoff;
        panel.redraw();
        assert(panel.lcd[1]==fullRow(" Max: "+std::to_string(cutoff-10)+"\002C"));
    }
    panel.changeSwitchCase(UI_ACTION_BED_CUTOFF,-1);
    panel.mainSwitchCase(UI_ACTION_OK); assert(panel.menuLevel==2);
    panel.redraw();
    panel.mainSwitchCase(UI_ACTION_OK);
    assert(panel.menuLevel==1 && panel.finished==UI_ACTION_BED_CUTOFF);
}

UI_PAGE4(oldPage,"aaaaaaaaaaaaaaaaaaaa","aaaaaaaaaaaaaaaaaaaa","aaaaaaaaaaaaaaaaaaaa","aaaaaaaaaaaaaaaaaaaa")
UI_PAGE4(newPage,"bbbbbbbbbbbbbbbbbbbb","bbbbbbbbbbbbbbbbbbbb","bbbbbbbbbbbbbbbbbbbb","bbbbbbbbbbbbbbbbbbbb")
static void partialPageChanges() {
    visibilityRendering=true;
    // Change the real menu stack with an LCD transfer already in progress.
    // Back and repeated open/close at every block must never send an old suffix.
    UIDisplay panel;
    panel.pushMenu((void*)&oldPage);
    panel.serviceDisplay();
    assert(panel.lcd[0].empty() && panel.transmitColumn_==1);
    for (unsigned block = 1; block < 2*UI_ROWS*(UI_COLS+1); ++block) {
        const bool open = block & 1;
        if (open) panel.pushMenu((void*)&newPage);
        else panel.menuEsc();
        panel.refreshPage(); // ordinary telemetry must preserve navigation invalidation
        panel.serviceDisplay();
        const unsigned row = (block / (UI_COLS+1)) % UI_ROWS;
        const unsigned column = block % (UI_COLS+1);
        assert(panel.visited.back()==row);
        assert(panel.lcd[row].size()==column);
        if(column) assert(panel.lcd[row].back()==(open ? 'b' : 'a'));
    }
    panel.redraw();
    for (const auto& line : panel.lcd) assert(line==std::string(UI_COLS,'b'));

    // Compare the next bus payload with a fresh independent render of that view.
    const auto checkNextBlock=[](UIDisplay& actual) {
        const unsigned row=actual.nextRow_, column=actual.transmitColumn_;
        assert(column && actual.rowNeedsFormatting_);
        UIDisplay expected=actual;
        expected.renderNormalRow(row);
        std::string text=expected.printCols;
        for(auto& c:text) if(c==8)c=0;
        text.resize(UI_COLS,' ');
        actual.serviceDisplay();
        assert(actual.lcd[row].size()==column && actual.lcd[row].back()==text[column-1]);
    };
    UIDisplay status;
    status.pushMenu((void*)&oldPage);
    status.serviceDisplay();
    status.exitmenu();
    checkNextBlock(status);
    status.mainSwitchCase(UI_ACTION_NEXT);
    checkNextBlock(status);
    status.mainSwitchCase(UI_ACTION_OK); // enter the main menu from a status page
    checkNextBlock(status);

    UIDisplay message;
    message.showMessage("Info", "Heat bed scan", "Measuring pressure", nullptr);
    for (unsigned i=0; i<2*(UI_COLS+1)+5; ++i) message.serviceDisplay();
    assert(message.lcd[2]=="Meas");
    message.showMessage("Error", "Heat bed scan", "Scan aborted", nullptr);
    checkNextBlock(message);
    assert(message.lcd[2].substr(4)==" ");
    for(unsigned i=0;i<3;++i) message.serviceDisplay();
    assert(message.lcd[2].substr(4)==" abo");

    UIDisplay scrolling;
    scrolling.pushMenu((void*)&ui_menu_main);
    scrolling.serviceDisplay();
    for (unsigned i=0; !scrolling.menuTop[1] && i<20; ++i)
        scrolling.mainSwitchCase(UI_ACTION_NEXT);
    assert(scrolling.menuTop[1]);
    checkNextBlock(scrolling);
}

static void displayServiceOrder() {
    UIDisplay panel;
    visibilityRendering=true;
    scanActive=true;
    for (unsigned i=0; i<3; ++i) panel.refreshPage();
    assert(panel.visited.empty());
    panel.postTemperatureAfterRow=0;
    for(unsigned row=0;row<UI_ROWS;++row) {
        for(unsigned block=0;block<UI_COLS+1;++block){
            const auto before=panel.bytes;
            panel.serviceDisplay();
            assert(panel.bytes-before==1);
            assert(panel.visited.size()==row+1 && panel.visited.back()==row);
        }
        assert(HAL::temperatureDue && !Extruder::thermalPasses);
    }
    const auto done=panel.bytes;
    panel.serviceDisplay();
    assert(panel.bytes==done && panel.visited.size()==UI_ROWS);
    for(const auto& line : panel.lcd) assert(line.size()==UI_COLS);

    // Every logical row still reaches the panel under continuous requests.
    for(unsigned i=0;i<12;++i){
        for(unsigned block=0;block<UI_COLS+1;++block){
            panel.refreshPage(); panel.serviceDisplay();
            assert(panel.visited.back()==i%UI_ROWS);
        }
    }
    panel.refreshPage(); panel.serviceDisplay();
    assert(panel.transmitColumn_==1);
    Printer::printJob.terminal=true;
    assert(ThermalEmergency::faults.record(0, ThermalEmergency::Cause::SensorInvalid, {}));
    const char* faultRows[] = {"THERMAL ERROR", "E0:SENSOR", "E0:?/? C", "CHECK SERIAL LOG"};
    for(unsigned row=0;row<UI_ROWS;++row){
        for(unsigned block=0;block<UI_COLS+1;++block){
            panel.refreshEmergencyPage(); panel.serviceDisplay();
            assert(panel.visited.back()==row);
        }
        auto expected = std::string(faultRows[row]);
        expected.resize(UI_COLS, ' ');
        assert(panel.lcd[row]==expected);
    }
}
int main() { checkInfoPageBinding(); temperatureKeys(); meshSelection(); preheat(); offset(); navigation(); visibility(); directRows(); rowBoundaries(); pidMenuContext(); compactPages(); recoveryDialog(); physicalConfirmation(); partialPageChanges(); displayServiceOrder(); }
'''


if __name__ == "__main__":
    main()

