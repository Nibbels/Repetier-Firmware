#!/usr/bin/env python3
"""CU-030: actual panel fan fields/edits and host report, independent byte oracle."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "Repetier"

def span(s, first, last):
    begin = s.index(first)
    return s[begin:s.index(last, begin + len(first))]

def main():
    # Match the checked-out tree, not the default branch. Print all maintained
    # references; archived source snapshots are not live production consumers.
    grep = subprocess.run(
        ["git", "grep", "-n", "-E", "getFanSpeed|partFanSpeed|nominalPwmBaseHz",
         "--", "Repetier", "tests", "tools", ".github"],
        cwd=ROOT, text=True, capture_output=True, check=True,
    )
    for line in grep.stdout.splitlines():
        if line.startswith("tests/part-fan-panel.py:"):
            continue
        print(line)
        if line.startswith("Repetier/"):
            assert "getFanSpeed" not in line, line

    settings = (FW / "UiSettings.cpp").read_text()
    fmt = (FW / "UiFormatting.cpp").read_text()
    commands = (FW / "Commands.cpp").read_text()
    # Read the actual owners and calls; no copied replacement implementations.
    code = (
        span(fmt, "void UIDisplay::addInt(", "// Move has a fixed")
        + span(fmt, "void UIDisplay::addStringP(", "FSTRINGVALUE(ui_text_on,")
        + "\nvoid UIDisplay::renderField(char c1, char c2) { switch (c1) {\n"
        + span(fmt, "        case 'F': // FAN speed", "        case 'f': {")
        + "default: break; } }\n"
        + span(commands, "void Commands::setFanSpeed(", "void Commands::emergencyStop(")
        + "\nvoid UIDisplay::edit(int action, int8_t increment) { switch (action) {\n"
        + span(settings, "    case UI_ACTION_FANSPEED: {", "\n    case ")
        + "\ndefault: break; } }\n"
    )
    fixture = r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include "DecimalDigits.h"
#include "UiSettingIncrement.h"
#include "PartFanControl.h"
#define PROGMEM
#define PSTR(s) (s)
#define FSTRINGPARAM(s) const char* s
static float pgm_read_float(const float* p) { return *p; }
namespace HAL {
    uint8_t speed, divider, minimum, maximum;
    unsigned reads, writes;
    uint8_t partFanSpeed() { ++reads; return speed; }
    uint8_t partFanDivisor() { return divider; }
    uint8_t partFanMinDuty() { return minimum; }
    uint8_t partFanMaxDuty() { return maximum; }
    void setPartFanSpeed(uint8_t v) { speed = v; ++writes; }
    uint8_t readFlashByte(const char* p) { return *p; }
}
namespace Printer {
    struct Digit { bool digitZEnabled() { return false; } } digitCompensation;
}
static constexpr char ui_text_on[] = "ON", ui_text_off[] = "OFF";
namespace Com {
    static constexpr char tFanspeed[] = "Fanspeed:";
    unsigned reports;
    int reported;
    void printFLN(const char* label, int value) {
        assert(label == tFanspeed);
        assert(HAL::writes == reports + 1);
        assert(value == (HAL::speed == 1 ? 2 : HAL::speed));
        reported = value; ++reports;
    }
}
namespace Commands { void setFanSpeed(uint8_t); }
enum { UI_ACTION_FANSPEED = 1 };
struct UIDisplay {
    uint8_t col = 0;
    char printCols[UI_COLS + 1] = {};
    void addInt(int16_t, uint8_t, char = ' ');
    void addLong(int32_t, char, char = ' ');
    void addFloat(float, char, uint8_t);
    void addStringP(const char*);
    void renderField(char, char);
    void edit(int, int8_t);
};
'''
    checks = r'''
static std::string padded(unsigned value, unsigned width) {
    std::string text = std::to_string(value);
    if (text.size() < width) text.insert(0, width - text.size(), ' ');
    return text;
}
static std::string decimal(unsigned tenths, unsigned width) {
    return padded(tenths / 10, width) + "." + std::to_string(tenths % 10);
}
static unsigned lcdCases = 0, editCases = 0;
static void checkField(char field, const std::string& expected) {
    for (unsigned prefix = 0; prefix <= UI_COLS; ++prefix) {
        UIDisplay d;
        std::memset(d.printCols, 'x', prefix);
        d.col = prefix;
        HAL::reads = 0;
        d.renderField('F', field);
        const auto wanted = (std::string(prefix, 'x') + expected).substr(0, UI_COLS);
        assert(std::string(d.printCols) == wanted);
        assert(d.col == wanted.size() && d.printCols[d.col] == 0);
        assert(HAL::reads == unsigned(field == 's'));
        ++lcdCases;
    }
}
int main() {
    // Decimal rounding of raw * 1000 / 255, independent integer arithmetic.
    for (unsigned raw = 0; raw < 256; ++raw) {
        HAL::speed = uint8_t(raw);
        checkField('s', decimal((raw * 1000u + 127u) / 255u, 3));
        HAL::minimum = HAL::maximum = uint8_t(raw);
        checkField('U', padded(raw, 3));
        checkField('O', padded(raw, 3));
    }
    for (unsigned div : {0u, 1u, 2u, 3u, 7u}) {
        assert(PartFanControl::validCarrier(uint8_t(div)));
        HAL::divider = uint8_t(div);
        // F_CPU / prescaler / compare stride / PWM phases / carrier,
        // rounded to tenths with exact rational arithmetic.
        if (div == 0) checkField('h', "PDM");
        else {
            const unsigned denominator = 64u * 64u * 256u * div;
            const unsigned tenths = (160000000u + denominator / 2u) / denominator;
            checkField('h', "PWM " + decimal(tenths, 2) + "Hz");
        }
    }
    checkField('H', ""); // retired Digit Homing toggle formatter
    checkField('C', "OFF");

    // Every raw input and signed increment. Actual panel setter calls the
    // real Commands::setFanSpeed; publish before host output, no report on
    // unchanged demand, and the historical raw 1 -> host 2 workaround.
    for (unsigned raw = 0; raw < 256; ++raw) {
        for (int increment = -128; increment <= 127; ++increment) {
            HAL::speed = uint8_t(raw);
            HAL::reads = HAL::writes = Com::reports = 0;
            Com::reported = -1;
            const int expected = std::max(0, std::min(255, int(raw) + increment));
            UIDisplay d;
            d.edit(UI_ACTION_FANSPEED, int8_t(increment));
            assert(HAL::speed == expected && HAL::reads == 2);
            assert(HAL::writes == unsigned(expected != int(raw)));
            assert(Com::reports == HAL::writes);
            assert(Com::reported == (HAL::writes ? (expected == 1 ? 2 : expected) : -1));
            ++editCases;
        }
    }
    std::printf("CU-030 %u columns: %u exact LCD/clipping cases, %u actual edit/host cases PASS\n",
                unsigned(UI_COLS), lcdCases, editCases);
}
'''
    with TemporaryDirectory(prefix="rfx-part-fan-panel-") as directory:
        cpp = Path(directory) / "fan.cpp"
        exe = Path(directory) / "fan"
        cpp.write_text(fixture + "\n" + code + "\n" + checks)
        for cols in (16, 20):
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                            "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined,float-cast-overflow",
                            "-fno-sanitize-recover=all", "-I", str(FW),
                            "-DUI_COLS=" + str(cols), str(cpp), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True)

if __name__ == "__main__":
    main()
