#!/usr/bin/env python3
"""Replay actual M84 and panel timeout handlers against the live owner."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

FW = Path(__file__).resolve().parents[1] / "Repetier"
motion = (FW / "GCodeMotion.cpp").read_text()
settings = (FW / "UiSettings.cpp").read_text()


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start + len(first))]


handler = section(motion, "static bool scanOwnsCoordinates()", "void setLogicalPosition(")
handler += section(motion, "void configureStepperShutdown(", "void setFeedrateMultiplier(")
menu = section(settings, "    case UI_ACTION_STEPPER_INACTIVE: {", "    case UI_ACTION_PRINT_ACCEL_X:")
source = r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <initializer_list>
#include "MachineInactivity.h"
#include "UiSettingIncrement.h"
using millis_t = uint32_t;
static bool scan = false, waitOK = true, scanDuringWait = false;
static unsigned waits = 0, motorOff = 0, denied = 0, syntaxErrors = 0;
static unsigned writes = 0;
static bool storedStepper = false;
static uint32_t storedDuration = 0;
bool isAnyScanRunning() { return scan; }
const char* ui_text_operation_denied = "Operation denied";
namespace Com {
void printErrorFLN(const char* text) { assert(text == ui_text_operation_denied); ++denied; }
}
namespace Printer {
MachineInactivity inactivity(600000, 9000000);
void disableAllSteppersNow() { ++motorOff; }
}
namespace Commands {
enum class MotionWait { AllOutputs };
enum class PauseWait { Resume };
bool waitForMotion(MotionWait m, PauseWait p) {
    assert(m == MotionWait::AllOutputs && p == PauseWait::Resume);
    ++waits;
    if (scanDuringWait) scan = true;
    return waitOK;
}
}
namespace EEPROM {
void storeInactivity(bool stepper, uint32_t duration) {
    ++writes; storedStepper = stepper; storedDuration = duration;
}
}
struct GCode {
    int32_t S;
    bool present;
    unsigned M = 84;
    GCode(int32_t s, bool p) : S(s), present(p) {}
    bool hasS() const { return present; }
};
namespace GCodeCommands {
void showInvalidSyntax(unsigned int m) { assert(m == 84); ++syntaxErrors; }
''' + handler + r'''
}
enum { UI_ACTION_STEPPER_INACTIVE, UI_ACTION_MAX_INACTIVE };
static void changeTimeout(int action, int8_t increment) {
    switch (action) {
''' + menu + r'''
    default: assert(false);
    }
}
int main() {
    using namespace GCodeCommands;
    assert(Printer::inactivity.stepperTimeout()==600000);
    for (int32_t seconds=0; seconds<=3600; ++seconds) {
        GCode command(seconds,true);
        configureStepperShutdown(&command);
        assert(Printer::inactivity.stepperTimeout()==uint32_t(seconds)*1000UL);
        assert(Printer::inactivity.shutdownTimeout()==9000000UL);
        assert(!syntaxErrors && !motorOff && !waits && !writes);
    }
    unsigned invalidCases=0;
    for (int32_t seconds : {INT32_MIN,int32_t(-2147484),int32_t(-1),int32_t(3601),
                            int32_t(2147483),int32_t(2147484),int32_t(4294967),
                            int32_t(4294968),INT32_MAX}) {
        Printer::inactivity.setStepperTimeout(123456);
        GCode command(seconds,true);
        configureStepperShutdown(&command);
        assert(++invalidCases==syntaxErrors);
        assert(Printer::inactivity.stepperTimeout()==123456 && !motorOff && !waits && !writes);
    }
    scan=true;
    GCode timed(60,true), invalid(-1,true), immediate(3600,false);
    configureStepperShutdown(&timed); configureStepperShutdown(&invalid);
    configureStepperShutdown(&immediate);
    assert(denied==3 && syntaxErrors==invalidCases && !motorOff && !waits);
    assert(Printer::inactivity.stepperTimeout()==123456);
    scan=false; waitOK=false;
    configureStepperShutdown(&immediate);
    assert(waits==1 && !motorOff);
    waitOK=true; scanDuringWait=true;
    configureStepperShutdown(&immediate);
    assert(waits==2 && !motorOff && denied==4);
    scan=false; scanDuringWait=false;
    configureStepperShutdown(&immediate);
    assert(waits==3 && motorOff==1 && Printer::inactivity.stepperTimeout()==123456);
    // The panel retains its minute increment, whole-second rounding and
    // zero meaning, but saturates at the same bound as M84 and M206.
    auto panel = [&](uint32_t start,int8_t increment,uint32_t expected) {
        Printer::inactivity.setStepperTimeout(start);
        const unsigned before=writes;
        changeTimeout(UI_ACTION_STEPPER_INACTIVE,increment);
        assert(writes==before+1 && storedStepper && storedDuration==expected);
        assert(Printer::inactivity.stepperTimeout()==expected);
        assert(Printer::inactivity.shutdownTimeout()==9000000UL);
    };
    panel(0,-1,0);panel(0,1,60000);panel(60000,-1,0);
    panel(61999,-1,1000);panel(3599000,1,3600000);
    panel(3600000,1,3600000);panel(3600000,-1,3540000);
    panel(10080000UL,-1,3540000);
    panel(0,127,3600000);panel(3600000,-128,0);
    Printer::inactivity.setShutdownTimeout(10020000);
    changeTimeout(UI_ACTION_MAX_INACTIVE,1);
    assert(!storedStepper && storedDuration==10080000UL);
    assert(Printer::inactivity.shutdownTimeout()==10080000UL && Printer::inactivity.stepperTimeout()==0);
    assert(motorOff==1 && syntaxErrors==invalidCases);
    std::puts("M84 actual handler: 3601 valid seconds, 9 invalid, scan/wait and panel limits PASS");
}
'''
with TemporaryDirectory(prefix="rfx-stepper-timeout-") as directory:
    work = Path(directory)
    cpp = work / "timeout.cpp"
    cpp.write_text(source)
    exe = work / "timeout"
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                    "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                    "-fno-sanitize-recover=all", "-I", str(FW),
                    str(cpp), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True, timeout=10)
