#!/usr/bin/env python3
"""CU-047: actual shared-byte accessors, status setters and ack precedence.

Existing status-width, boot-eye, menu/recovery and thermal/terminal replays
remain the independent oracles. This fills the gap where those tests use a
mocked Printer::error bool rather than the actual flag1 RMW implementation.
The inventory is diagnostic, not a C++ reachability proof or a prohibition
on future explicit error publishers. No concurrent ISR claim follows from
this sequential witness.
"""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "Repetier"

# Preserve string literals as single tokens and discard comments. Inventory all
# conditional branches, not just one host preprocessing configuration.
LEX = re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|'
                 r"'(?:\\.|[^'\\])*'|[A-Za-z_]\w*|::|[^\s]")
NAMES = {"isUIErrorMessage", "setUIErrorMessage", "uiErrorMessageMask",
         "flag1", "isAllSwitchedOff", "setAllSwitchedOff", "allSwitchedOffMask",
         "setStatus", "setStatusP", "UI_STATUS", "UI_STATUS_UPD", "UI_STATUS_UPD_RAM"}


def inventory():
    files = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "Repetier"], cwd=ROOT
    ).decode().split("\0")
    count = 0
    calls = []
    explicit = []
    for name in sorted(p for p in files if p):
        path = ROOT / name
        if path.suffix.lower() not in {".h", ".hpp", ".hh", ".c", ".cpp", ".cc",
                                       ".ino", ".inc", ".s"}:
            continue
        count += 1
        src = path.read_text(encoding="utf-8", errors="surrogateescape")
        tokens = [(m.group(), m.start()) for m in LEX.finditer(src)
                  if not m.group().startswith(("//", "/*"))]
        for i, (token, pos) in enumerate(tokens):
            if token not in NAMES:
                continue
            line = src.count("\n", 0, pos) + 1
            snippet = src.splitlines()[line - 1].strip()
            print(f"CU047 REF {name}:{line}: {snippet}")
            if token not in {"setStatus", "setStatusP"}:
                continue
            if i + 1 == len(tokens) or tokens[i + 1][0] != "(":
                print(f"CU047 NONCALL {name}:{line} {token} (review separately)")
                continue
            preceding = [t for t, _ in tokens[max(0, i - 3):i]]
            if preceding[-1:] == ["void"] or preceding == ["void", "UIDisplay", "::"]:
                continue
            depth, nargs, j = 0, 1, i + 2
            while j < len(tokens):
                t = tokens[j][0]
                if depth == 0 and t == ")":
                    break
                if t in ("(", "[", "{"):
                    depth += 1
                elif t in (")", "]", "}"):
                    depth -= 1
                elif t == "," and depth == 0:
                    nargs += 1
                j += 1
            if j == len(tokens) or depth != 0:
                raise AssertionError((name, line, "unbalanced status invocation"))
            call = f"{name}:{line} {token} {nargs} argument(s)"
            calls.append(call)
            if nargs != 1:
                explicit.append(call)
    print(f"CU047 INVENTORY {count} tracked production code files, {len(calls)} status call sites")
    for call in calls:
        print("CU047 CALL", call)
    print("CU047 EXPLICIT ERROR-ARGUMENT SITES:", len(explicit))
    for call in explicit:
        print("CU047 EXPLICIT", call)


def section(src, first, last):
    start = src.index(first)
    return src[start:src.index(last, start + len(first))]


def actual_fragments():
    h = (FW / "Printer.h").read_text()
    ui = (FW / "Ui.cpp").read_text()
    fmt = (FW / "UiFormatting.cpp").read_text()
    consts = "\n".join(
        re.search(r"^\s*static constexpr int " + name + r"\s*=\s*[^;]+;", h, re.M)[0]
        for name in ("allSwitchedOffMask", "uiErrorMessageMask"))
    accessors = section(h, "    static INLINE uint8_t isAllSwitchedOff()",
                        "    static INLINE bool isXMinEndstopHit()")
    setters = section(fmt, "void UIDisplay::setStatusP(", "} // setStatus\n") + "}\n"
    ok = section(ui, "void UIDisplay::okAction() {", "    if (menuLevel == 0)")
    next_prev = section(ui, "void UIDisplay::nextPreviousAction(int8_t next) {",
                        "    if (menuLevel == 0)")
    # Only early gates are under test here. The untouched ui-workflows fixture
    # covers the complete menu paths and actual recovery acknowledgement.
    return consts + "\n" + accessors, setters + ok + "    ++fallthrough;\n}\n" + \
        next_prev + "    (void)next;\n    ++fallthrough;\n}\n"


HARNESS = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include "PrintJob.h"
#define INLINE inline
using PGM_P = const char*;
static unsigned flashReads;
static uint8_t pgm_read_byte(const char* p) { ++flashReads; return uint8_t(*p); }
struct Printer {
    static PrintJob printJob;
    static uint8_t flag1;
#include "accessors.inc"
};
PrintJob Printer::printJob;
uint8_t Printer::flag1=0;
namespace EEPROM {
    static bool pending;
    static const char tag[]="recovery";
    const char* recoveryDialogTag() { return tag; }
    bool recoveryPending() { return pending; }
}
static const int ui_menu_message=0;
struct UIDisplay {
    char statusMsg[UI_COLS+1]{};
    uint8_t menuLevel=0;
    const void* menu[2]{};
    const char* messageLine2=nullptr;
    unsigned fallthrough=0, acknowledgements=0;
    void acknowledgeRecoveryDialog() { ++acknowledgements; }
    void setStatusP(PGM_P, bool=false);
    void setStatus(const char*, bool=false);
    void okAction();
    void nextPreviousAction(int8_t);
};
#include "firmware.inc"

static void checkByte(unsigned expected) {
    // Independent historical bit encoding; do not derive expected masks from
    // the implementation under test. Other six bits are adversarial sentinels.
    assert(Printer::flag1==expected);
    assert(bool(Printer::isAllSwitchedOff())==bool(expected&8));
    assert(bool(Printer::isUIErrorMessage())==bool(expected&16));
}
int main() {
    unsigned cases=0;
    const std::string input="a%os1234567890123456789012345";
    const std::string clipped=input.substr(0,UI_COLS);
    for (unsigned raw=0; raw<256; ++raw)
      for (bool flash : {false,true})
        for (bool ok : {false,true}) {
            UIDisplay u;
            Printer::flag1=uint8_t(raw);
            std::strcpy(u.statusMsg,"OLD");
            unsigned reads=flashReads;
            auto set=[&](const char* s,bool e) {
                if(flash) u.setStatusP(s,e); else u.setStatus(s,e);
            };
            set(input.c_str(),false);
            checkByte(raw);
            assert(std::string(u.statusMsg)==((raw&16)?"OLD":clipped));
            assert((flashReads>reads)==(flash && !(raw&16)));
            set("FAULT",true);
            checkByte(raw|16);
            assert(std::string(u.statusMsg)=="FAULT");
            Printer::setAllSwitchedOff(true);
            checkByte(raw|16|8);
            u.setStatusP("ordinary FLASH");
            u.setStatus("ordinary RAM");
            assert(std::string(u.statusMsg)=="FAULT");
            Printer::setAllSwitchedOff(false);
            checkByte((raw|16)&~8u);
            set(input.c_str(),true);
            assert(std::string(u.statusMsg)==clipped);
            checkByte((raw|16)&~8u);

            // A blocked recovery OK must consume the key without acknowledging
            // recovery or releasing the independent LCD latch. When idle, recovery
            // OK retains priority over that latch.
            u.menuLevel=1;
            u.menu[1]=&ui_menu_message;
            u.messageLine2=EEPROM::recoveryDialogTag();
            EEPROM::pending=true;
            assert(Printer::printJob.beginCompletion());
            u.okAction();
            assert(u.acknowledgements==0 && u.fallthrough==0);
            checkByte((raw|16)&~8u);
            Printer::printJob.leaveCompletion();
            assert(Printer::printJob.isIdle());
            assert(Printer::printJob.beginThermalEmergency());
            u.okAction();
            assert(u.acknowledgements==0 && u.fallthrough==0);
            checkByte((raw|16)&~8u);
            Printer::printJob=PrintJob{};
            u.okAction();
            assert(u.acknowledgements==1 && u.fallthrough==0);
            checkByte((raw|16)&~8u);
            EEPROM::pending=false;
            if(ok) u.okAction(); else u.nextPreviousAction(-1);
            assert(u.fallthrough==0 && u.acknowledgements==1);
            checkByte(raw&~24u);
            assert(std::string(u.statusMsg)==clipped);
            set("NEW",false);
            assert(std::string(u.statusMsg)=="NEW");
            if(ok) u.okAction(); else u.nextPreviousAction(1);
            assert(u.fallthrough==1);
            checkByte(raw&~24u);
            ++cases;
        }
    std::printf("CU047 actual-owner: %u sequential cases PASS, %d cols\n",cases,UI_COLS);
}
'''


def main():
    inventory()
    accessors, firmware = actual_fragments()
    with TemporaryDirectory(prefix="rfx-cu047-") as directory:
        p = Path(directory)
        (p / "accessors.inc").write_text(accessors)
        (p / "firmware.inc").write_text(firmware)
        (p / "test.cpp").write_text(HARNESS)
        for width in (16,20):
            exe = p / "status-test"
            subprocess.run([os.environ.get("CXX","c++"), "-std=c++11", "-O2",
                            "-Wall","-Wextra","-Werror",
                            "-fsanitize=undefined", f"-DUI_COLS={width}",
                            "-I", str(FW), str(p / "test.cpp"), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=10)


if __name__ == "__main__":
    main()
