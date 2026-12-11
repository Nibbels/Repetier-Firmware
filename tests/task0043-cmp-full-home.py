"""Private complete Z-home composition, with finite movement/endstop inputs.

No current-tree writes, full homeAxis/XY/presentation claim or job/tag policy.
"""
import os
from pathlib import Path
import runpy
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True


def full_home_inputs(tests):
    fw = tests.parent / "Repetier"
    shared = runpy.run_path(str(tests / "task0043-preset-writers.py"))
    cmp = runpy.run_path(str(tests / "task0043-cmp-selection.py"))
    standard = runpy.run_path(str(tests / "task0043-standard-selection.py"))
    epoch = runpy.run_path(str(tests / "task0043-selection-epoch.py"))
    owners = runpy.run_path(str(tests / "task0043-epoch-owners.py"))
    replace, section = shared["replace"], shared["section"]
    def read(name):
        return (fw / name).read_text(encoding="utf-8")
    original = read("SenseOffsetControl.h")
    header = epoch["once_per_epoch"](standard["single_threshold_header"](original, shared), replace)
    pieces = cmp["fragments"](fw, header, shared, True)
    reference = owners["fragments"](fw)
    printer, homing, z_motion = read("Printer.h"), read("Homing.cpp"), read("ZMotion.cpp")
    pieces["home-reference.inc"] = reference["xy-home.inc"] + reference["home-query.inc"]
    # Use the actual reference owner without the separate research tag hook.
    pieces["home-reference.inc"] += section(printer, "    static inline void setHomed(",
                                           "    static INLINE uint8_t isAllSwitchedOff()")
    pieces["home-reference.inc"] += section(printer, "    static INLINE void setZAxisSteps(",
                                           "    static INLINE void setEPositionMM(")
    pieces["home-reference.inc"] += section(printer, "    static INLINE bool isZMinEndstopHit()",
                                           "    static INLINE bool isXMaxEndstopHit()")
    for anchor in ("    static float mmPerStep(", "    static bool zStepperEnabled()"):
        pieces["home-reference.inc"] += next(line + "\n" for line in printer.splitlines() if line.startswith(anchor))
    pieces["cmp-wait.inc"] = section(read("Printer.cpp"), "bool Printer::needsCMPwait(",
                                      "// The thermal caller has already revoked heater duty")
    pieces["z-correction.inc"] = section(z_motion, "void ZMotion::configureTravel(",
                                          "bool ZMotion::correctionDelaysQueue()")
    pieces["z-correction.inc"] += section(z_motion, "int32_t ZMotion::stepCorrection()",
                                           "bool ZMotion::balanceOpposingCorrection(")
    full_home = section(homing, "int8_t Printer::anyHomeDir(", "bool Printer::anyEndstop(")
    full_home += section(homing, "static __attribute__((noinline,noclone)) bool moveHomeAxis(",
                         "static bool moveHomeXY(")
    full_home += section(homing, "void Printer::homeZAxis()", "void Printer::homeDigits()")
    old_prefix = section(homing, "        // Homing ausschalten und zCMP (...) auch.",
                         "\n        //1. Schnelles Fahren")
    pieces["full-home-source.inc"] = replace(full_home, old_prefix, pieces["home.inc"])
    pieces["home-constants.inc"] = ""
    for name, anchor in (("RF1000.h", "#define Z_ENDSTOP_MAX_HYSTERESIS "),
                         ("RFx000Defaults.h", "#define ENDSTOP_Z_BACK_MOVE "),
                         ("RFx000Defaults.h", "#define ENDSTOP_Z_RETEST_REDUCTION_FACTOR ")):
        rows = [line for line in read(name).splitlines() if line.startswith(anchor)]
        assert len(rows) == 1, (name, anchor)
        pieces["home-constants.inc"] += rows[0] + "\n"

    # Reuse the small CMP fixture only, not the broad shared pause replay.
    fixture = (tests / "task0043-cmp-selection.cpp").read_text().split("#ifdef TASK0043_SELECTED_CMP\n", 1)[0]
    fixture = replace(fixture, '#include <cassert>\n', '#include <cassert>\n#include <cmath>\n')
    fixture = replace(fixture, "namespace Gpio {\n", "static bool minSwitchClosed=false, directionPositive=false, stepHigh=false;\nstatic unsigned stepRises=0;\nnamespace Gpio {\n")
    fixture = replace(fixture, "    static int read(){return 1;}\n    static void write(bool){}\n    static void low(){}\n    static void high(){}", """    static int read(){
        if(PinNumber==Z_MIN_PIN)return !minSwitchClosed;
        if(PinNumber==Z_DIR_PIN)return directionPositive;
        assert(PinNumber==Z_MAX_PIN);return 1;
    }
    static void write(bool v){assert(PinNumber==Z_DIR_PIN);directionPositive=v;}
    static void low(){assert(PinNumber==Z_STEP_PIN&&stepHigh);stepHigh=false;}
    static void high(){assert(PinNumber==Z_STEP_PIN&&!stepHigh);stepHigh=true;++stepRises;}""")
    fixture = replace(fixture, '#include "SenseOffsetControl.h"\n', '#include "XYMotion.h"\n#include "CartesianPlanner.h"\n#include "MoveTarget.h"\n#include "MachineInactivity.h"\n#include "MotorWake.h"\n#include "ManualMotion.h"\n#include "home-constants.inc"\nMotorWake motorWake;\n#include "SenseOffsetControl.h"\n')
    fixture = replace(fixture, "constexpr uint8_t Z_AXIS=2;", "constexpr uint8_t X_AXIS=0,Y_AXIS=1,Z_AXIS=2;")
    fixture = replace(fixture, "bool areAxisHomed(){return zMotion.isHomed();} // XY held homed in this fixture\n", "")
    fixture = replace(fixture, "void disableCMPnow();void enableCMPnow();", "void disableCMPnow();void disableCMPnow(bool);bool needsCMPwait();void enableCMPnow();")
    fixture = replace(fixture, "// Actual homeZAxis prefix calls the real CMP transaction via setHomed.\n// XY admission and physical endstop motion are outside this replay.\nvoid setHomed(int8_t x,int8_t y,int8_t z){assert(x==-1&&y==-1&&z==0);zMotion.setHomed(false);disableCMPnow();}", """XYMotion xyMotion;
CartesianPlanner cartesianPlanner;
MoveTarget moveTarget;
MachineInactivity inactivity;
static constexpr uint8_t xHomedMask=1,yHomedMask=2,toolHomingShift=2;
static uint8_t xyReferenceFlags=0;
float axisMMPerSteps_[3]={1.0f/160,1.0f/160,1.0f/1280};
float homingFeedrate_[3]={60,60,5};
bool queueRelativeMMCoordinates(float,float,float,float,float,bool,QueueMoveMode);
int8_t anyHomeDir(uint8_t);
void homeZAxis();
#include "home-reference.inc"
""")
    fixture = replace(fixture, 'namespace Printer {void beginZHome(){\n#include "home.inc"\n}}\n', '')
    fixture += '\n#include "task0043-cmp-full-home.inc"\n'
    return fw, fixture, pieces, full_home


def main():
    tests = Path(__file__).resolve().parent
    fw, fixture, pieces, full_home = full_home_inputs(tests)
    with TemporaryDirectory(prefix="rfx-task0043-full-z-home-") as temp:
        build = Path(temp)
        (build / "full-home.cpp").write_text(fixture)
        for name, content in pieces.items():
            (build / name).write_text(content)
        for name, source in (("selected", pieces["full-home-source.inc"]), ("old-p-clear", full_home)):
            (build / "full-home-source.inc").write_text(source)
            exe = build / name
            command = [os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(tests), "-I", str(fw), str(build / "full-home.cpp"), "-o", str(exe)]
            subprocess.run(command, check=True, cwd=build)
            result = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30, cwd=build)
            if name == "selected":
                assert result.returncode == 0, result.stderr
                print(result.stdout, end="")
            else:
                assert result.returncode == -signal.SIGABRT, result.stderr
                assert "selected P survives full Z home" in result.stderr, result.stderr
        print("Task0043 full Z home negative control: actual old P-clear rejected by SIGABRT PASS")



if __name__ == "__main__":
    main()
