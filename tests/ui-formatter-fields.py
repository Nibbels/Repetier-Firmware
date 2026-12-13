#!/usr/bin/env python3
"""Actual-source fixtures for retained LCD fields after formatter consolidation.

Exercise the shared axis/current/position/PID/manual-mode renderers with real
numeric helpers. Expected display text is independent of the renderer code;
hardware state is supplied by small stubs. Both panel widths and extruder
counts run with bounds and undefined-behavior sanitizers.
"""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import sys
sys.dont_write_bytecode = True  # Preserve the exact CI checkout.
from fixtures.pid_menu_context import fixture_records, resolver_source, menu_records


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start + len(first))]


def main():
    fw = Path(__file__).resolve().parents[1] / "Repetier"
    source = (fw / "UiFormatting.cpp").read_text()
    header = (fw / "Ui.h").read_text()
    menu = (fw / "UiMenu.h").read_text()
    definitions = "\n".join((fw / name).read_text() for name in
                            ("Printer.h", "Constants.h", "Ui.h"))
    macros = "\n".join(re.findall(
        r"^constexpr int [XYZE]_AXIS = \d+;",
        definitions, re.M))
    macros += "\n" + section(header, "#define UI_ROWS 4", "// Menu record kinds")
    menus = menu_records(fw)
    menus += section(menu, "#define UI_STRING(", "#define UI_MENU_ACTION2(")
    menus += re.search(r"^constexpr int UI_ACTION_DUMMY = \d+;", header, re.M)[0] + "\n"
    menus += section(menu, "#if UI_COLS <= 16\nUI_TEXT4(ui_menu_maintenance", "UI_MENU_LINK(ui_menu_go_maintenance")
    menus += fixture_records(fw, include_layout=False)
    # Keep whole production functions and selected complete switch branches.
    # Unrelated hardware fields are excluded rather than reimplemented.
    selected = "".join(section(source, first, last) for first, last in (
        ("        case 'j':", "        case '%':"),
        ("        case 'a':", "        case 'H':"),
        ("        case 'e':", "        case 'F':"),
        ("        case 'f':", "        case 'i':"),
        ("        case 'h':", "        case 'l':"),
        ("        case 'M':", "        case 'o':"),
        ("        case 'x':", "        case 's':")))
    selected += "        case 'o': {\n" + section(source, "            // Only configured hotends", "        case 'x':")
    generated = section(source, "void UIDisplay::addInt(", "FSTRINGVALUE(")
    generated += section(source, "void UIDisplay::parse(", "// Format a complete placeholder")
    generated += """void UIDisplay::renderField(char c1, char c2, bool allowMessageExpansion) {
        (void)allowMessageExpansion;
        switch (c1) {
    """ + selected + """
        case 's': case 'p': renderCalibrationField(c1, c2); break;
        case 'L': case 'w': renderCompensationField(c1, c2); break;
        default: assert(false && "field outside focused fixture");
        }
    }
    """
    generated += section(source, "void UIDisplay::renderTemperatureField(",
                         "void UIDisplay::renderCalibrationField(")
    calibration = section(source, "void UIDisplay::renderCalibrationField(",
                          "void UIDisplay::renderCompensationField(")
    generated += "void UIDisplay::renderCalibrationField(char c1, char c2) { switch (c1) {\n"
    generated += section(calibration, "        case 's':", "            if (c2 == 'S')")
    generated += section(calibration, "            if (c2 == '1')", "            break;")
    generated += "break; }\n"
    generated += calibration[calibration.index("        case 'p':"):]
    compensation = section(source, "void UIDisplay::renderCompensationField(", "void UIDisplay::setStatusP(")
    generated += "void UIDisplay::renderCompensationField(char c1, char c2) { switch(c1) {\n"
    generated += compensation[compensation.index("        case 'L':"):]
    generated += resolver_source(fw)
    with TemporaryDirectory(prefix="rfx-ui-fields-") as temporary:
        build = Path(temporary)
        (build / "defs.inc").write_text(macros)
        (build / "menus.inc").write_text(menus)
        (build / "firmware.inc").write_text(generated)
        (build / "test.cpp").write_text(HARNESS)
        for board, width, extruders in ((1, 16, 1), (2, 20, 2), (3, 20, 2), (2, 20, 1)):
            exe = build / "test"
            subprocess.run([
                os.environ.get("CXX", "c++"), "-std=c++11", "-O1", "-Wall", "-Wextra", "-Werror",
                "-fsanitize=address,undefined,float-cast-overflow", "-fno-sanitize-recover=all",
                "-fno-pie", "-no-pie", "-I", str(fw), f"-DMOTHERBOARD={board}",
                f"-DEXPECTED_COLS={width}", f"-DNUM_EXTRUDER={extruders}",
                str(build / "test.cpp"), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=10,
                           env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"})


HARNESS = r'''
#include <cassert>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <limits>
#include <string>
#define DEVICE_TYPE_RF1000 1
#define DEVICE_TYPE_RF2000 2
#define DEVICE_TYPE_RF2000v2 3
#define NUM_TEMPERATURE_LOOPS (NUM_EXTRUDER + 1)
#define PROGMEM
#define PSTR(text) (text)
#define FSTRINGPARAM(text) const char* text
#include "defs.inc"
#include "UiLang.h"
#include "DisplayModes.h"
#include "TemperatureSensorCatalog.h"
#include "DecimalDigits.h"
#include "menus.inc"
static_assert(UI_COLS == EXPECTED_COLS, "physical panel width");
float pgm_read_float(const float* p) { return *p; }
uint8_t pgm_read_byte(const char* p) { return uint8_t(*p); }
uint8_t pgm_read_byte(const uint8_t* p) { return *p; }
uint8_t pgm_read_byte(const MenuPageKind* p) { return static_cast<uint8_t>(*p); }
uint16_t pgm_read_word(const int* p) { return uint16_t(*p); }
namespace HAL { uint32_t now = 0; uint32_t timeInMilliseconds() { return now; }
uint8_t readFlashByte(const char* p) { return uint8_t(*p); }
uint8_t duties[NUM_TEMPERATURE_LOOPS] = {};
uint8_t outputDuty(uint8_t channel) { assert(channel < NUM_TEMPERATURE_LOOPS); return duties[channel]; } }
const char *ui_text_on = UI_TEXT_ON, *ui_text_off = UI_TEXT_OFF;
const char *ui_text_z_compensation_active = UI_TEXT_Z_COMPENSATION_ACTIVE;

struct TemperatureController {
    uint8_t pidDriveMin = 0, pidDriveMax = 0, pidMax = 0, sensorType = 0;
    float currentTemperatureC = 0, targetTemperatureC = 0;
    bool fresh = true;
    uint8_t pwmIndex = NUM_EXTRUDER;
    bool displayReadingFresh() const { return fresh; }
};
struct Extruder {
    float maxFeedrate = 0, advanceL = 0, maxAcceleration = 0, maxEJerk = 0;
    TemperatureController tempControl;
    static Extruder* current;
} extruder[NUM_EXTRUDER];
Extruder* Extruder::current = &extruder[0];
TemperatureController heatedBedController;
TemperatureController* tempController[NUM_TEMPERATURE_LOOPS];
#include "Drv8711.h"
namespace Drv8711 {
uint8_t currents[3 + NUM_EXTRUDER] = {};
bool standby = false;
uint8_t configuredCurrent(uint8_t motor) { return currents[motor]; }
uint8_t effectiveCurrent(uint8_t motor) { return motor >= 3 && standby ? 32 : currents[motor]; }
MicrostepMode xyMode = MicrostepMode::Steps16;
MicrostepMode eMode = MicrostepMode::Steps16;
MicrostepMode microstepMode(MicrostepGroup group) {
    return group == MicrostepGroup::XY ? xyMode : eMode;
}
}
#include "ZScrewAdjustment.h"
namespace ZScrewAdjustment {
Advice result{};
Advice current() { return result; }
}
namespace Printer {
struct {
    bool fresh = false;
    int16_t digits = 0;
    bool readDigits(uint32_t now, int16_t& out) const {
        assert(now == HAL::now);
        if (!fresh) return false;
        out = digits;
        return true;
    }
} strainGauge;
float printAcceleration(uint8_t axis) { const float v[] = {123,456,789}; return v[axis]; }
float travelAcceleration(uint8_t axis) { const float v[] = {987,654,321}; return v[axis]; }
float axisMaxFeedrate(uint8_t axis) { const float v[] = {12,34,56}; return v[axis]; }
float axisHomingFeedrate(uint8_t axis) { const float v[] = {21,43,65}; return v[axis]; }
float xyJerkLimit() { return 12.5; }
float zJerkLimit() { return .25; }
float mmPerStep(uint8_t axis) { const float v[] = {.125,.25,.0625}; return v[axis]; }
uint8_t homed = 0;
bool isAxisHomed(uint8_t axis) { return homed & (1 << axis); }
struct {
    bool compensation = false;
    int32_t nominal = -24, motor = -32;
    bool isHomed() const { return homed & 4; }
    bool compensationEnabled() const { return compensation; }
    int32_t nominalSteps() const { return nominal; }
    int32_t motorOffsetSteps() const { return motor - nominal; }
} zMotion;
struct { int32_t nominalSteps(uint8_t axis) const { return axis == X_AXIS ? 8 : 16; } } xyMotion;
int32_t directSteps(uint8_t axis) { return axis == X_AXIS ? 4 : -8; }
struct { int16_t manualMicrometers() const { return 42; } } zOffset;
bool injectedFault=false;struct {bool machineFaulted()const{return injectedFault;}} printJob;
struct {
    bool paused = false, warm = false;
    bool isPaused() const { return paused; }
    bool isWarmPause() const { return warm; }
} pause;
struct Limits { int32_t minimum, maximum; };
struct {
    Limits pauseLimits() const { return {-12345,23456}; }
    Limits stopLimits() const { return {-30000,30000}; }
} pressureProtection;
struct {
    int32_t currentLayerSteps() const { return 20; }
    int32_t previousLayerSteps() const { return 16; }
    int32_t fadeStartSteps() const { return 8; }
} layers;
struct {
    float ratio() const { return .25f; }
} extrusionCompensation;
struct {
    struct Profile { int16_t xMicrometers, yAtXMinMicrometers, yAtXMaxMicrometers; uint8_t phase; };
    Profile profile() const { return {12, 34, 56, 20}; }
    float offsetMM(uint8_t axis) const { return axis == X_AXIS ? .125f : -.125f; }
} wobbleCorrection;
}
long bedMeshFadeEndSteps() { return 24; }

struct UIDisplay {
    float travel[4] = {0,0,0,0};
    float maintenanceMM(uint8_t axis) const {return travel[axis];}
    uint8_t col = 0, menuLevel = 0, menuPos[6] = {};
    UIMenu* menu[6] = {};
    uint8_t pidMenuHeater() const;
    uint8_t left = 0xa5;
    char printCols[UI_COLS + 1] = {};
    uint8_t right = 0x5a;
    void parse(const char*, bool = true);
    void renderField(char, char, bool);
    void renderTemperatureField(char, char);
    void renderPositionField(char, char);
    void renderExtruderField(char, char);
    void renderCalibrationField(char, char);
    void renderCompensationField(char, char);
    void addInt(int16_t, uint8_t, char = ' ');
    void addLong(int32_t, char, char = ' ');
    void addFloat(float, char, uint8_t);
    void addMovePosition(uint8_t);
    void addStringP(const char*);
    std::string rendered(const std::string& text) {
        col = 0;
        parse(text.c_str());
        assert(left == 0xa5 && right == 0x5a && col <= UI_COLS);
        assert(printCols[col] == 0);
        return printCols;
    }
};
#include "firmware.inc"

// Panel numbers put their sign before any padding; these fixtures use no
// fractional rounding oracle except the exact rational current conversion.
std::string integer(int value, unsigned width) {
    std::string number = std::to_string(value < 0 ? -value : value);
    unsigned length = number.size() + (value < 0);
    return std::string(value < 0 ? "-" : "")
        + std::string(length < width ? width - length : 0, ' ') + number;
}

int main() {
    UIDisplay ui;
    unsigned cases = 0;
    auto check = [&](std::string field, std::string expected) {
        const auto actual = ui.rendered(field);
        expected = expected.substr(0, UI_COLS);
        if (actual != expected) {
            std::cerr << field << ": [" << actual << "] != [" << expected << "]\n";
            std::abort();
        }
        ++cases;
    };
    for (unsigned i = 0; i < NUM_EXTRUDER; ++i) {
        extruder[i].maxFeedrate = 72 + i;
        extruder[i].advanceL = 31 + i;
        extruder[i].maxAcceleration = 831 + i;
        extruder[i].maxEJerk = 11 + i;
        tempController[i] = &extruder[i].tempControl;
    }
    tempController[NUM_EXTRUDER] = &heatedBedController;
    check("%Xb|%Xf|%Xh", " 31|  831|   11");
#if NUM_EXTRUDER > 1
    check("%Xc|%XF|%XH", " 32|  832|   12");
#else
    check("%Xc|%XF|%XH", "||");
#endif
    check("%LC", "  1.25");
    check("%LH", "0.25");
    check("%LP", "25.00");
    check("%Lm", "0.50");
    check("%LM", " 1.50");
    check("%wx|%wy", " 125|-125");
    check("%wa|%wb|%wc", "  12|  34|  56");
    check("%wP", "  36");
    check("%L?|%w?", "|");
    check("%s1", "-----");
    HAL::now = 325;
    Printer::strainGauge.fresh = true;
    check("%s1", "    0");
    Printer::strainGauge.digits = -231;
    check("%s1", "- 231");
    Printer::strainGauge.fresh = false;
    check("%s1", "-----");
    Printer::strainGauge.digits = 45;
    Printer::strainGauge.fresh = true;
    check("%s1", "   45");

    const char* axisFields[] = {"%ax","%ay","%az","%aX","%aY","%aZ",
                               "%fx","%fy","%fz","%fX","%fY","%fZ"};
    const int axisValues[] = {123,456,789,987,654,321,12,34,56,21,43,65};
    for (unsigned i = 0; i < 12; ++i) check(axisFields[i], integer(axisValues[i], 5));
    check("%aj", " 12.5"); check("%aJ", "  0.25"); check("%fe", "   72");
#if NUM_EXTRUDER > 1
    check("%fE", "   73");
#endif
    for (Printer::homed = 0; Printer::homed < 8; ++Printer::homed) {
        for (unsigned axis = 0; axis < 3; ++axis) {
            const bool homed = Printer::homed & (1 << axis);
            check(std::string("%h") + char('x' + axis), homed ? "*" : "");
            check(std::string("%h") + char('X' + axis), homed ? ":" : "?");
        }
    }
    const char* motorFields[] = {"%MX","%MY","%MZ","%M0","%M1"};
    for (unsigned motor = 0; motor < 3 + NUM_EXTRUDER; ++motor) {
        for (unsigned current = 0; current <= 255; ++current) {
            Drv8711::currents[motor] = current;
            for (bool standby : {false,true}) {
                Drv8711::standby = standby;
                const unsigned effective = motor >= 3 && standby ? 32 : current;
                const unsigned hundredths = (effective * 100 + 31) / 63;
                const std::string amps = std::to_string(hundredths / 100) + "."
                    + (hundredths % 100 < 10 ? "0" : "") + std::to_string(hundredths % 100) + "A ";
                check(motorFields[motor], amps + (effective != current ? "P" : "") + integer(current,3));
            }
        }
    }
    // Independent literal display goldens: distinct groups in all nine pairs.
    const Drv8711::MicrostepMode modes[] = {Drv8711::MicrostepMode::Steps16,
        Drv8711::MicrostepMode::Steps32, Drv8711::MicrostepMode::Steps64};
    const char* const microstepText[] = {" 16", " 32", " 64"};
    for (unsigned xy = 0; xy < 3; ++xy) {
        for (unsigned e = 0; e < 3; ++e) {
            Drv8711::xyMode = modes[xy];
            Drv8711::eMode = modes[e];
            check("%Xx", microstepText[xy]);
            check("%XE", microstepText[e]);
            check("%XE|%Xx", std::string(microstepText[e]) + "|" + microstepText[xy]);
        }
    }
    ZScrewAdjustment::result.status = ZScrewAdjustment::Status::Unmeasured;
    for (const char* field : {"%zs", "%zS", "%zD"}) check(field, "?");
    check("%zF", "No scan estimate");
    ZScrewAdjustment::result = {40, 39, ZScrewAdjustment::Status::NoWindow};
    for (const char* field : {"%zs", "%zS", "%zD"}) check(field, "?");
    check("%zF", "Last: no window");
    ZScrewAdjustment::result.status = ZScrewAdjustment::Status::Estimate;
    for (int32_t um : {-251,-250,-249,-40,-1,0,1,39,40,41,249,250,251}) {
        ZScrewAdjustment::result.micrometres = um;
        auto fixed = [](int32_t milli) {
            const bool negative = milli < 0;
            if (negative) milli = -milli;
            std::string fraction = std::to_string(milli % 1000);
            return std::string(negative ? "-" : "") + std::to_string(milli / 1000)
                + "." + std::string(3 - fraction.size(), '0') + fraction;
        };
        check("%zF", "Last: est. only");
        check("%zs", fixed(um));
        check("%zS", fixed(2 * um));
        check("%zD", um > 0 ? "Out" : um < 0 ? "In" : "None");
        check(UI_TEXT_HEAT_BED_ZOFFSET_FIX_Z1, "Screw:" + fixed(um) + "mm");
        const auto turnRow = fixed(2 * um) + "rev " + (um > 0 ? "Out" : um < 0 ? "In" : "None");
        check(UI_TEXT_HEAT_BED_ZOFFSET_FIX_Z2, turnRow);
    }
    check("%z0", "  42");
    const char* positions[] = {
#if UI_COLS <= 16
        "1.00","4.00","-1.50","0.50","-2.00"," -0.50"
#else
        "  1.00","  4.00","- 1.50","  0.50","- 2.00"," - 0.50"
#endif
    };
    for (unsigned n = 0; n < 6; ++n) {
        const std::string field = std::string("%x") + char('0' + n);
        Printer::injectedFault = false; check(field, positions[n]);
        Printer::injectedFault = true; check(field, " def");
        check(field + "|%e?", " def| ? ");
    }
    Printer::injectedFault = false;
    check("%x5|%e?", UI_COLS <= 16 ? " -0.50| ? " : " - 0.50| ? ");
    for(bool active : {false,true}) {
        Printer::zMotion.compensation=active;
        Printer::zMotion.motor=-20;
        check("%x2%x5", UI_COLS <= 16 ? "-1.50 0.25" : "- 1.50   0.25");
        Printer::zMotion.motor=-24;
        check("%x2%x5", UI_COLS <= 16 ? "-1.50 0.00" : "- 1.50   0.00");
        Printer::zMotion.motor=-32;
        check("%x2%x5", UI_COLS <= 16 ? "-1.50 -0.50" : "- 1.50 - 0.50");
    }
    Printer::zMotion.compensation=false;
    check("%pl", "-12345"); check("%ph", " 23456");
    check("%pL", "-30000"); check("%pH", " 30000");
    const auto* travelRows = static_cast<const char* const*>(ui_menu_maintenance.entries);
    ui.travel[0]=-123.45f;ui.travel[1]=7.0f;ui.travel[2]=-0.15f;ui.travel[3]=12.5f;
    check(travelRows[0], UI_COLS==16?"   \001   X:-123.45":"     \001     X:-123.45");
    check(travelRows[1], UI_COLS==16?"\004 OK  \006Y:   7.00":"  \004 OK  \006  Y:   7.00");
    check(travelRows[2], UI_COLS==16?"   \003   Z:  -0.15":"     \003     Z:  -0.15");
    check(travelRows[3], UI_COLS==16?"       E:  12.50":"           E:  12.50");
    const struct {float value;const char* text;} travelCases[]={
        {0.0f,"   0.00"},{-0.0f,"   0.00"},{0.004f,"   0.00"},{-0.004f,"   0.00"},
        {0.005f,"   0.01"},{-0.005f,"  -0.01"},{.25f,"   0.25"},{-.25f,"  -0.25"},
        {999.5f," 999.50"},{-999.5f,"-999.50"},{9999.5f,"9999.50"},
        {10000,"-------"},{-1000,"-------"},
        {std::numeric_limits<float>::infinity(),"-------"},
        {-std::numeric_limits<float>::infinity(),"-------"},
        {std::numeric_limits<float>::quiet_NaN(),"-------"}
    };
    for(unsigned axis=0;axis<4;++axis) for(const auto& item:travelCases) {
        ui.travel[axis]=item.value;
        const std::string field=std::string("%j")+char('0'+axis);
        check(field,item.text);
        for(unsigned prefix=0;prefix<=UI_COLS;++prefix) {
            const std::string lead(prefix,'x');
            // Deliberately clipped suffixes exercise the row-buffer bounds.
            const auto rendered=ui.rendered(lead+field);
            assert(rendered.size()<=UI_COLS);
            assert(rendered.substr(0,prefix)==lead);
            if(prefix+7<=UI_COLS) assert(rendered==lead+item.text);
        }
    }
    for (unsigned i = 0; i < NUM_TEMPERATURE_LOOPS; ++i) {
        tempController[i]->pidDriveMin = 13 + 14*i;
        tempController[i]->pidDriveMax = 137 + 30*i;
        tempController[i]->pidMax = 51 + 51*i;
    }
    for (unsigned current = 0; current < NUM_EXTRUDER; ++current) {
        Extruder::current = &extruder[current];
        for (unsigned level=0; level<6; ++level) for (unsigned selection = 0; selection < NUM_TEMPERATURE_LOOPS+2; ++selection) {
            ui.menuLevel = level;
            for (auto& item:ui.menu) item=&fixtureUnrelatedMenu;
            for (auto& pos:ui.menuPos) pos=255;
            if (level && selection<=NUM_TEMPERATURE_LOOPS)
                ui.menu[(level+1)/2]=fixturePidMenu(selection);
            if (level>1) ui.menu[level]=&fixturePidActionMenu;
            if (level<5) ui.menu[level+1]=fixturePidMenu(0); // stale
            const bool selectedHeater = level && selection < NUM_TEMPERATURE_LOOPS;
            const unsigned heater = selectedHeater ? selection : current;
            check("%Xm", integer((selectedHeater ? -1 : 1) * (13 + 14*int(heater)), 3));
            check("%XM", integer(137 + 30*heater, 3));
            check("%XD", integer(20 + 20*heater, 3));
        }
    }
    const unsigned sensors[] = {1,3,4,8,13,0,2,53,99,255};
    const char* sensorText[] = {
#if UI_COLS == 16
        "1 Pico/RepRa", "3 V1/V2 EPCOS", "4 10k NTC", "8 E3D Semitec", "13 V3 NTC3950",
#else
        "1 Pico/RepR EPCOS", "3 V1/2 EPCOS G550", "4 10k NTC", "8 E3D Semitec GT2", "13 Conrad V3 3950",
#endif
        "0", "2", "53", "99", "255"
    };
    for (unsigned sensor = 0; sensor < sizeof(sensors)/sizeof(sensors[0]); ++sensor) {
        for (unsigned heater = 0; heater < NUM_TEMPERATURE_LOOPS; ++heater) {
            ui.menuLevel = 1+heater;
            for (auto& item:ui.menu) item=&fixtureUnrelatedMenu;
            ui.menu[ui.menuLevel]=fixturePidMenu(heater);
            tempController[heater]->sensorType = sensors[sensor];
            check("%XS", sensorText[sensor]);
            // Leave one column for the menu selection marker, and check the
            // complete actual menu format without allowing clipped labels.
            const std::string menuText = " S:" + std::string(sensorText[sensor]);
            assert(menuText.size() <= UI_COLS);
            check(std::string(" ") + UI_TEXT_EXTR_SENSOR_TYPE, menuText);
        }
        ui.menuLevel = 3;
        for (auto& item:ui.menu) item=&fixtureUnrelatedMenu;
        ui.menu[4]=fixturePidMenu(0);
        check("%XS", integer(sensors[sensor], 3));
    }
    Extruder::current->tempControl.fresh = false;
    heatedBedController.currentTemperatureC = 61;
    check("%ec/%eb", " ? / 61");
    Extruder::current->tempControl.fresh = true;
    heatedBedController.fresh = false;
    check("%eb", " ? ");
    heatedBedController.fresh = true;
    Extruder::current->tempControl.currentTemperatureC = 203.25;
    Extruder::current->tempControl.targetTemperatureC = 215;
    check("%ec/%Ec", "203/215");
    check("%x0|%e?", UI_COLS <= 16 ? "1.00| ? " : "  1.00| ? ");
    for (unsigned tool = 0; tool < NUM_EXTRUDER; ++tool) {
        auto& control = extruder[tool].tempControl;
        control.currentTemperatureC = 200 + tool;
        control.targetTemperatureC = 210 + tool;
        HAL::duties[tool] = 51 * (tool + 1);
    }
    heatedBedController.targetTemperatureC = 65;
    HAL::duties[NUM_EXTRUDER] = 153;
    for (unsigned tool = 0; tool < NUM_EXTRUDER; ++tool) {
        Extruder::current = &extruder[tool];
        const char index = '0' + tool;
        const std::string actual = std::to_string(200 + tool);
        const std::string target = std::to_string(210 + tool);
        check(std::string("%e") + index + "/%Ec", actual + "/" + target);
        check(std::string("%E") + index + "/%ec", target + "/" + actual);
        check(std::string("%o") + index + "/%ob", integer(20 * (tool + 1), 3) + "%/ 60%");
        for (char invalid = '0' + NUM_EXTRUDER; invalid <= '9'; ++invalid) {
            check(std::string("%ec|%e") + invalid, actual + "| ? ");
            check(std::string("%Ec|%E") + invalid, target + "| ? ");
            check(std::string("%o0|%o") + invalid, " 20%|");
        }
    }
    check("%eb/%Eb", " 61/ 65");
    check("%Ec|%E?", std::to_string(209 + NUM_EXTRUDER) + "| ? ");
    check("%o0|%o?", " 20%|");
    check("%o0|%ob|%o0", " 20%| 60%| 20%");
    Extruder::current->tempControl.fresh = false;
    check("%ec/%Ec", " ? /" + std::to_string(209 + NUM_EXTRUDER));
    Extruder::current->tempControl.fresh = true;
    for (unsigned prefix = 0; prefix <= UI_COLS+1; ++prefix) {
        for (const char* field : {"%MX","%M0","%px","%pz","%x5","%Xm","%XS"})
            ui.rendered(std::string(prefix, 'a') + field); // guard + terminator checks
    }
    std::cout << "UI retained fields: " << UI_COLS << " cols, " << NUM_EXTRUDER
              << " extruders, " << cases << " output fixtures PASS\n";
}
'''


if __name__ == "__main__":
    main()
