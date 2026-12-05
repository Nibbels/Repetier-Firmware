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


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start + len(first))]


def main():
    fw = Path(__file__).resolve().parents[1] / "Repetier"
    source = (fw / "UiFormatting.cpp").read_text()
    header = (fw / "Ui.h").read_text()
    menu = (fw / "UiMenu.h").read_text()
    definitions = "\n".join((fw / name).read_text() for name in
                            ("ManualMotion.h", "Printer.h", "Constants.h", "Ui.h"))
    macros = "\n".join(re.findall(
        r"^#define (?:MOVE_MODE_\w+|KOSYS_\w+|[XYZE]_AXIS)\s+[^\n]+",
        definitions, re.M))
    macros += "\n" + section(header, "#define UI_ROWS 4", "//mtype usw.")
    menus = section(header, "typedef struct UIMenuData", "// Key codes")
    menus += section(menu, "#define UI_STRING(", "#define UI_MENU_ACTION2(")
    menus += "\n".join(re.findall(r"^#define UI_ACTION_[XYZ]POSITION\s+[^\n]+", header, re.M)) + "\n"
    menus += section(menu, "/** \\brief Positions submenus */", "UI_MENU_ACTION2(ui_menu_epos")
    # Keep whole production functions and selected complete switch branches.
    # Unrelated hardware fields are excluded rather than reimplemented.
    selected = "".join(section(source, first, last) for first, last in (
        ("        case 'a':", "        case 'H':"),
        ("        case 'e':", "        case 'F':"),
        ("        case 'f':", "        case 'i':"),
        ("        case 'h':", "        case 'l':"),
        ("        case 'M':", "        case 'o':"),
        ("        case 'x':", "        case 's':")))
    generated = section(source, "void UIDisplay::addInt(", "FSTRINGVALUE(")
    generated += section(source, "void UIDisplay::parse(", "// Format a complete placeholder")
    generated += """void UIDisplay::renderField(char c1, char c2, bool allowMessageExpansion,
        int& ivalue, float& fvalue) {
        (void)allowMessageExpansion; (void)ivalue;
        switch (c1) {
    """ + selected + """
        case 's': case 'p': renderCalibrationField(c1, c2); break;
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
    generated += section(calibration, "            if (c2 == '1')", "            if (c2 == 'k')")
    generated += "break; }\n"
    generated += calibration[calibration.index("        case 'p':"):]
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
#include "menus.inc"
static_assert(UI_COLS == EXPECTED_COLS, "physical panel width");
float pgm_read_float(const float* p) { return *p; }
uint8_t pgm_read_byte(const char* p) { return uint8_t(*p); }
namespace HAL { uint32_t now = 0; uint32_t timeInMilliseconds() { return now; }
uint8_t readFlashByte(const char* p) { return uint8_t(*p); } }
const char *ui_text_z_mode_min = UI_TEXT_Z_MODE_MIN, *ui_text_z_mode_gcode = UI_TEXT_Z_MODE_GCODE;
const char *ui_ok = UI_TEXT_OK, *ui_neetfix = UI_TEXT_O_SCAN_NEEDFIX, *ui_fail = UI_TEXT_FAIL;
const char *ui_up = UI_TEXT_UP, *ui_down = UI_TEXT_DOWN;
const char *ui_text_on = UI_TEXT_ON, *ui_text_off = UI_TEXT_OFF;
const char *ui_text_z_compensation_active = UI_TEXT_Z_COMPENSATION_ACTIVE;

struct TemperatureController {
    uint8_t pidDriveMin = 0, pidDriveMax = 0, pidMax = 0, sensorType = 0;
    float currentTemperatureC = 0, targetTemperatureC = 0;
    bool defect = false, decoupled = false, fresh = true;
    bool displayReadingFresh() const { return fresh; }
    bool isSensorDefect() const { return defect; }
    bool isSensorDecoupled() const { return decoupled; }
};
struct Extruder {
    float maxFeedrate = 0, advanceL = 0, maxAcceleration = 0, maxEJerk = 0;
    TemperatureController tempControl;
    static Extruder* current;
    static float getHeatedBedTemperature() { return 61; }
} extruder[NUM_EXTRUDER];
Extruder* Extruder::current = &extruder[0];
TemperatureController heatedBedController;
TemperatureController* tempController[NUM_TEMPERATURE_LOOPS];
namespace Drv8711 {
uint8_t currents[3 + NUM_EXTRUDER] = {};
bool standby = false;
uint8_t configuredCurrent(uint8_t motor) { return currents[motor]; }
uint8_t effectiveCurrent(uint8_t motor) { return motor >= 3 && standby ? 32 : currents[motor]; }
uint8_t microstepMode(uint8_t) { return 4; }
}
int drv8711ModeValue_2_MicroSteps(uint8_t mode) { return 1 << mode; }
namespace ZScrewAdjustment {
enum class Status { Unmeasured, Ok, BedTooHigh };
struct Result { float millimetres, turns; Status status; } result{0, 0, Status::Ok};
const Result& current() { return result; }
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
    int32_t offset = -8;
    bool isHomed() const { return homed & 4; }
    bool compensationEnabled() const { return compensation; }
    int32_t motorOffsetSteps() const { return offset; }
} zMotion;
struct { int32_t nominalSteps(uint8_t axis) const { return axis == X_AXIS ? 8 : 16; } } xyMotion;
int32_t directSteps(uint8_t axis) { return axis == X_AXIS ? 4 : -8; }
float currentZ = -1.5;
float currentZPositionMM() { return currentZ; }
bool zMinHit = false;
bool isXMinEndstopHit() { return false; }
bool isYMinEndstopHit() { return false; }
bool isZMinEndstopHit() { return zMinHit; }
bool isZMaxEndstopHit() { return false; }
struct { float machineMM(uint8_t axis) const { assert(axis == E_AXIS); return 16.25; } } moveTarget;
struct { int16_t manualMicrometers() const { return 42; } } zOffset;
bool blockAll = false, temperatureDefect = false;
bool isAnyTempsensorDefect() { return temperatureDefect; }
int displayMode = Z_VALUE_MODE_Z_MIN;
int zDisplayMode() { return displayMode; }
struct {
    bool paused = false, warm = false;
    bool isPaused() const { return paused; }
    bool isWarmPause() const { return warm; }
} pause;
struct {
    uint8_t modes[3] = {1,1,1};
    bool coordinate = KOSYS_GCODE;
    uint8_t mode(uint8_t axis) const { return modes[axis]; }
    uint16_t steps(uint8_t) const { return 4; }
    bool coordinateSystem() const { return coordinate; }
} manualMotion;
struct Limits { int32_t minimum, maximum; };
struct {
    Limits pauseLimits() const { return {-12345,23456}; }
    Limits stopLimits() const { return {-30000,30000}; }
} pressureProtection;
}

struct UIDisplay {
    uint8_t col = 0, menuLevel = 0, menuPos[6] = {};
    uint8_t left = 0xa5;
    char printCols[UI_COLS + 1] = {};
    uint8_t right = 0x5a;
    void parse(const char*, bool = true);
    void renderField(char, char, bool, int&, float&);
    void renderTemperatureField(char, char, float&);
    void renderPositionField(char, char, float&);
    void renderExtruderField(char, char);
    void renderCalibrationField(char, char);
    void addInt(int16_t, uint8_t, char = ' ');
    void addLong(int32_t, char);
    void addFloat(float, char, uint8_t);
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
        tempController[i] = &extruder[i].tempControl;
    }
    tempController[NUM_EXTRUDER] = &heatedBedController;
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
    ZScrewAdjustment::result.status = ZScrewAdjustment::Status::Unmeasured;
    for (const char* field : {"%zs", "%zS", "%zD"}) check(field, "?");
    const char* positions[] = {
#if UI_COLS <= 16
        "1.00","4.00","-1.50","0.50","-2.00","mm","16.25"
#else
        "  1.00","  4.00","- 1.50","  0.50","- 2.00","mm"," 16.25"
#endif
    };
    for (unsigned n = 0; n < 7; ++n) {
        const std::string field = std::string("%x") + char('0' + n);
        Printer::blockAll = false; check(field, positions[n]);
        Printer::blockAll = true; check(field, " def");
        ui.col = 0; float scratch = 7.25;
        ui.renderPositionField('x', '0' + n, scratch);
        assert(scratch == 7.25); // A defect must not overwrite template scratch.
    }
    Printer::blockAll = false;
    ui.col = 0; float scratch = 7.25;
    ui.renderPositionField('x', '5', scratch);
    assert(scratch == 7.25); // The Z-min unit suffix must not change its value.
    Printer::displayMode = Z_VALUE_MODE_LAYER;
    check("%x5", UI_COLS <= 16 ? " -0.50" : " - 0.50");
    check("%pl", "-12345"); check("%ph", " 23456");
    check("%pL", "-30000"); check("%pH", " 30000");
    // Real action-page templates, including their indentation. A signed motor
    // offset, Min state and full compensation label must remain readable.
    const auto* zRows = static_cast<const char* const*>(ui_menu_zpos.entries);
    const auto* xRows = static_cast<const char* const*>(ui_menu_xpos.entries);
    const auto* yRows = static_cast<const char* const*>(ui_menu_ypos.entries);
    Printer::homed = 7; Printer::currentZ = 123.45;
    Printer::zMotion.offset = -16; Printer::zMotion.compensation = true;
#if UI_COLS <= 16
    check(zRows[0], "Z:123.45 -1.00");
    check(zRows[1], " mm Min:Off Cmp");
    Printer::zMinHit = true; check(zRows[1], " mm Min:On Cmp");
    Printer::zMotion.offset = 16; check(zRows[0], "Z:123.45 1.00");
    check(xRows[0], "X:1.00 0.50"); check(xRows[1], " [mm] Min:Off");
    check(yRows[0], "Y:4.00 -2.00"); check(yRows[1], " [mm] Min:Off");
#else
    check(zRows[0], " Z:123.45 - 1.00 Cmp");
    check(zRows[1], " Min:Off Max:Off");
    (void)xRows; (void)yRows;
#endif
    const char* modes[3][5] = {
        {"500 um","1 mm","10 mm","50 mm","Move"},
        {"1000 um","1 mm","10 mm","50 mm","Move"},
        {"250.0 um","1 mm","10 mm","50 mm","Move"}};
    for (unsigned axis = 0; axis < 3; ++axis) {
        for (unsigned mode = 1; mode <= 5; ++mode) {
            Printer::manualMotion.modes[axis] = mode;
            for (bool paused : {false,true}) for (bool gcode : {false,true}) {
                Printer::pause.paused = paused;
                Printer::manualMotion.coordinate = gcode;
                const std::string label = axis == 2 && paused ? "Move" : modes[axis][mode-1];
                const bool usesGcode = axis < 2 && mode < 5 && !paused && gcode;
                const std::string suffix = UI_COLS <= 16
                    ? (usesGcode ? " GCode" : " Offset") : (usesGcode ? " (GCode)" : " (Offset)");
                check(std::string("%p") + char('x' + axis), label + suffix);
            }
        }
    }
    for (unsigned i = 0; i < NUM_TEMPERATURE_LOOPS; ++i) {
        tempController[i]->pidDriveMin = 13 + 14*i;
        tempController[i]->pidDriveMax = 137 + 30*i;
        tempController[i]->pidMax = 51 + 51*i;
    }
    for (unsigned current = 0; current < NUM_EXTRUDER; ++current) {
        Extruder::current = &extruder[current];
        for (unsigned level : {0,3,4,5}) for (unsigned selection = 0; selection < NUM_TEMPERATURE_LOOPS+2; ++selection) {
            ui.menuLevel = level; ui.menuPos[3] = selection;
            const bool selectedHeater = level == 4 && selection < NUM_TEMPERATURE_LOOPS;
            const unsigned heater = selectedHeater ? selection : current;
            check("%Xm", integer((selectedHeater ? -1 : 1) * (13 + 14*int(heater)), 3));
            check("%XM", integer(137 + 30*heater, 3));
            check("%XD", integer(20 + 20*heater, 3));
        }
    }
    const unsigned sensors[] = {1,3,4,8,13,99};
    const char* sensorText[] = {" 1 Pico/RepRa"," 3 EPCOS-G550"," 4 10k NTC"," 8 104-GT2","13 3950-100k","99"};
    for (unsigned sensor = 0; sensor < 6; ++sensor) {
        for (unsigned heater = 0; heater < NUM_TEMPERATURE_LOOPS; ++heater) {
            ui.menuLevel = 4; ui.menuPos[3] = heater;
            tempController[heater]->sensorType = sensors[sensor];
            check("%XS", sensorText[sensor]);
        }
        ui.menuLevel = 3;
        check("%XS", integer(sensors[sensor], 3));
    }
    // Removing historical temperature fields must preserve defect presentation.
    Printer::temperatureDefect = true;
    tempController[0]->defect = true; check("%ec", "def");
    tempController[0]->defect = false; tempController[0]->decoupled = true; check("%ec", "dec");
    Printer::temperatureDefect = false;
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
    check("%x0|%e?", UI_COLS <= 16 ? "1.00|  1" : "  1.00|  1"); // Existing per-template scratch semantics.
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
