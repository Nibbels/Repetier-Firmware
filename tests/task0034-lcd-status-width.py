#!/usr/bin/env python3
"""Actual-source literal status and bounded flash templates at both LCD widths."""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

fw = Path(__file__).resolve().parents[1] / "Repetier"
h = (fw / "Ui.h").read_text()
fmt = (fw / "UiFormatting.cpp").read_text()

def section(s, first, last):
    start = s.index(first)
    return s[start:s.index(last, start + len(first))]

geometry = section(h, "#define UI_ROWS 4", "// Menu record kinds")
storage = re.search(r"^\s*char statusMsg\[[^\n;]+\];", h, re.M)[0]
parser = section(fmt, "void UIDisplay::parse(", "// Format a complete placeholder")
percent = section(fmt, "        case '%': {", "        case 'V': {")
status = section(fmt, "        case 'o': {", "            if (c2 == 'f')")
messages = section(fmt, "        case 'm': {", "        case 'M': {")
setters = section(fmt, "void UIDisplay::setStatusP(", "} // setStatus\n") + "}\n"

harness = r'''
#include <cassert>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <string>
#define DEVICE_TYPE_RF1000 1
#define DEVICE_TYPE_RF2000 2
#define DEVICE_TYPE_RF2000v2 3
using PGM_P = const char*;
unsigned flashReads=0;
uint8_t pgm_read_byte(const char* p) { ++flashReads; return uint8_t(*p); }
namespace Printer {
bool error = false;
bool isUIErrorMessage() { return error; }
void setUIErrorMessage(bool v) { error = v; }
}
#define CHAR_SELECTED '*'
#include "geometry.inc"
static_assert(UI_ROWS == 4 && UI_COLS == EXPECTED_COLS, "physical geometry");
struct UIDisplay {
    uint8_t left = 0xa5;
#include "storage.inc"
    uint8_t right = 0x5a;
    uint8_t col = 0;
    char printCols[UI_COLS+1] = {};
    const char* messageLine1 = nullptr;
    const char* messageLine2 = nullptr;
    const char* messageLine3 = nullptr;
    const char* messageLine4 = nullptr;
    char confirmation_ = 0;
    void parse(const char*, bool = true);
    void renderField(char, char, bool);
    void setStatusP(PGM_P, bool = false);
    void setStatus(const char*, bool = false);
    void checkGuards() const {
        assert(left == 0xa5 && right == 0x5a);
    }
    std::string rendered() {
        char field[] = "%os";
        col = 0;
        parse(field);
        checkGuards();
        return printCols;
    }
};
static_assert(sizeof(UIDisplay::statusMsg) == UI_COLS+1, "status capacity");
#include "firmware.inc"

// Independent expectation for percent escapes and incomplete flash fields.
// RAM status text never reaches this parser.
std::string templateExpected(const std::string& clipped) {
    std::string out;
    for (size_t i = 0; i < clipped.size();) {
        char ch = clipped[i++];
        if (ch != '%') { out += ch; continue; }
        if (i == clipped.size()) { out += '%'; break; }
        char first = clipped[i++];
        if (i == clipped.size()) { out += '%'; out += first; break; }
        char second = clipped[i++];
        if (first == '%' && second == '%') out += '%';
        else assert(false && "unsupported oracle token");
    }
    return out;
}

int main() {
    UIDisplay ui;
    unsigned cases = 0;
    auto check = [&](std::string input) {
        const auto clipped = input.substr(0, UI_COLS);
        for (bool flash : {false,true}) {
            Printer::error = false;
            std::memset(ui.statusMsg, 0x7e, sizeof(ui.statusMsg));
            const unsigned readsBefore=flashReads;
            if (flash) ui.setStatusP(input.c_str());
            else ui.setStatus(input.c_str());
            assert(flash ? flashReads>readsBefore : flashReads==readsBefore);
            assert(std::string(ui.statusMsg) == clipped);
            assert(ui.rendered() == clipped);
            // An error freezes ordinary updates, regardless of source type.
            ui.setStatusP("FAULT", true);
            assert(Printer::error);
            ui.setStatusP(input.c_str());
            ui.setStatus(input.c_str());
            assert(ui.rendered() == "FAULT");
            // Another explicit error may replace it.
            ui.setStatus(input.c_str(), true);
            assert(ui.rendered() == clipped);
            ui.checkGuards();
            ++cases;
        }
    };
    for (unsigned n = 0; n <= 64; ++n) check(std::string(n, 'X'));
    for (unsigned prefix = 0; prefix <= 32; ++prefix) {
        for (unsigned suffix = 0; suffix <= 32; ++suffix) {
            for (const char* token : {"%%%","%os"}) {
                check(std::string(prefix,'X') + token + std::string(suffix,'Y'));
            }
        }
        check(std::string(prefix,'X') + "%");
        check(std::string(prefix,'X') + "%o");
    }
    check("%%%foo%osbar%%%baz");
    // Every nonzero normal CGRAM slot is a literal status byte, including
    // when it is the first byte or falls at the display clipping boundary.
    const std::string glyphs("\001\002\003\004\005\006\007");
    for (unsigned prefix = 0; prefix <= UI_COLS + 2; ++prefix)
        check(std::string(prefix, 'X') + glyphs + "Y");
    // Flash templates retain percent escaping and printable incomplete tails.
    for (unsigned prefix = 0; prefix <= UI_COLS + 2; ++prefix) {
        for (const char* ending : {"%%%", "%", "%o"}) {
            const std::string input = std::string(prefix, 'X') + ending;
            const auto expected = templateExpected(input).substr(0, UI_COLS);
            ui.col = 0;
            ui.parse(input.c_str());
            assert(std::string(ui.printCols) == expected);
            ui.checkGuards();
            ++cases;
        }
    }
    // One message expansion, including self-reference and cross-reference.
    ui.messageLine1 = "%m1tail";
    ui.messageLine2 = "%m1tail";
    ui.messageLine3 = "%m4tail";
    ui.messageLine4 = "%m3tail";
    for (const char* field : {"%m1", "%m2", "%m3", "%m4"}) {
        ui.col = 0;
        ui.parse(field);
        assert(std::string(ui.printCols) == "tail");
        ui.col = 0;
        ui.parse(field, false);
        assert(std::string(ui.printCols).empty());
        ui.checkGuards();
        ++cases;
    }
    ui.setStatusP("%m1 %os %%%", true);
    ui.messageLine1 = "%os";
    ui.col = 0;
    ui.parse("%m1");
    assert(std::string(ui.printCols) == "%m1 %os %%%");
    // Null skips expansion; an empty *flash* line is a real replacement
    // and resets column indentation. Exercise both for every row.
    const char* UIDisplay::* lines[]={
        &UIDisplay::messageLine1,&UIDisplay::messageLine2,
        &UIDisplay::messageLine3,&UIDisplay::messageLine4
    };
    const char* fields[]={"x%m1y","x%m2y","x%m3y","x%m4y"};
    for (unsigned i=0;i<4;++i) {
        ui.*lines[i]=nullptr;
        ui.col=0;ui.parse(fields[i]);
        assert(std::string(ui.printCols)=="xy");ui.checkGuards();++cases;
        ui.*lines[i]="";
        ui.col=0;ui.parse(fields[i]);
        assert(std::string(ui.printCols)=="y");ui.checkGuards();++cases;
        ui.*lines[i]="Z";
        ui.col=0;ui.parse(fields[i]);
        assert(std::string(ui.printCols)=="Zy");ui.checkGuards();++cases;
    }
    std::cout << "UI status: " << UI_COLS << " cols, " << cases
              << " storage/render/error cases PASS\n";
}
'''

render = """void UIDisplay::renderField(char c1, char c2, bool allowMessageExpansion) {
    (void)allowMessageExpansion;
    switch(c1) {
""" + percent + messages + status + """
            break;
        }
        default: assert(false && "unexpected fixture field");
    }
}
"""

with TemporaryDirectory(prefix="rfx-ui-status-") as tmp:
    p = Path(tmp)
    (p / "geometry.inc").write_text(geometry + "\n")
    (p / "storage.inc").write_text(storage + "\n")
    (p / "firmware.inc").write_text(parser + render + setters)
    (p / "test.cpp").write_text(harness)
    for board, width, extruders in ((1,16,1),(2,20,2),(3,20,2),(2,20,1)):
        exe = p / "test"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O1",
                        "-Wall", "-Wextra", "-Werror", "-fno-pie", "-no-pie",
                        "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                        f"-DMOTHERBOARD={board}", f"-DEXPECTED_COLS={width}",
                        f"-DNUM_EXTRUDER={extruders}", str(p / "test.cpp"),
                        "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=10,
                       env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"})

