"""Private actual homeAxis/XY composition; finite motor/service inputs only.

Reuse the FullHome builder and actual controller/minimum/CMP owners. No
presenter, production writes or hardware timing claim.
"""
import os
from pathlib import Path
import runpy
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True


def homeaxis_inputs(tests):
    builder = runpy.run_path(str(tests / "task0043-cmp-full-home.py"))
    replace, section = builder["replace"], builder["section"]
    fw, fixture, pieces, _ = builder["full_home_inputs"](tests)

    def read(name):
        return (fw / name).read_text(encoding="utf-8")

    printer, homing = read("Printer.h"), read("Homing.cpp")
    original = section(homing, "int8_t Printer::anyHomeDir(", "bool Printer::anyEndstop(")
    original += homing[homing.index("static __attribute__((noinline,noclone)) bool moveHomeAxis("):]
    pieces["full-home-source.inc"] = original
    pieces["homeaxis-reference.inc"] = section(printer, "    static INLINE void setXAxisSteps(",
                                               "    static INLINE void setZAxisSteps(")
    pieces["homeaxis-reference.inc"] += section(printer, "    static INLINE void resetDirectAxis(",
                                                "    static INLINE const DirectPosition& directPosition(")
    pieces["homeaxis-reference.inc"] += section(printer, "    static INLINE bool isXMinEndstopHit()",
                                                "    static INLINE bool isZMinEndstopHit()")
    pieces["homeaxis-reference.inc"] += section(printer, "    static INLINE bool isMinEndstopHit(",
                                                "    static INLINE bool isXYMaxEndstopHitLocked(")
    pieces["homeaxis-reference.inc"] += section(printer, "    static inline uint8_t isZHomeSafe()",
                                                "    static int8_t anyHomeDir(")
    pieces["homeaxis-reference.inc"] += section(printer, "    static bool toolHomingRequired()",
                                                "#if NUM_EXTRUDER > 1\n    static void requireToolHoming(")
    pieces["homeaxis-reference.inc"] += section(printer, "    static bool movementUnlocked()",
                                                "    static INLINE uint8_t activeMenuModes()")
    pieces["wait.inc"] = section(read("Commands.cpp"), "void MachineInactivity::WaitOwner::admit()",
                                  "void Commands::printCurrentPosition()")
    pieces["queue.inc"] = section(read("MoveQueue.h"), "class MoveQueue {", "inline const MoveQueue&")
    pieces["gauge-zero.inc"] = read("StrainGauge.cpp")[read("StrainGauge.cpp").index("void StrainGauge::clearZeroOffset()"):]
    pieces["idle.inc"] = read("IdleStatus.cpp").replace('#include "HAL.h"\n', "")
    pieces["guarded-position.inc"] = section(read("Motion.cpp"), "int32_t PrintLine::guardedAxisPosition(",
                                              "GuardedMoveResult PrintLine::runGuardedMoveTo(")
    # The class body is unchanged; global axis constants come from this fixture.
    pieces["WobbleCorrection.h"] = read("WobbleCorrection.h").replace('#include "Constants.h"\n', "")
    for name, anchor in (("RFx000Defaults.h", "#define ENDSTOP_X_BACK_MOVE "),
                         ("RFx000Defaults.h", "#define ENDSTOP_Y_BACK_MOVE "),
                         ("RFx000Defaults.h", "#define ENDSTOP_X_RETEST_REDUCTION_FACTOR "),
                         ("RFx000Defaults.h", "#define ENDSTOP_Y_RETEST_REDUCTION_FACTOR "),
                         ("Configuration.h", "constexpr int ACCELERATION_MIN_XY"),
                         ("Configuration.h", "constexpr int ACCELERATION_MAX_XY")):
        rows = [line for line in read(name).splitlines() if line.startswith(anchor)]
        assert len(rows) == 1, (name, anchor)
        pieces["home-constants.inc"] += rows[0] + "\n"

    fixture = replace(fixture, "#define NUM_EXTRUDER 2\n", "#ifndef NUM_EXTRUDER\n#define NUM_EXTRUDER 1\n#endif\n")
    fixture = replace(fixture, "#define Z_MIN_PIN 1\n", "#define X_MIN_PIN 5\n#define Y_MIN_PIN 6\n#define Z_MIN_PIN 1\n")
    fixture = replace(fixture, "static bool minSwitchClosed=false, directionPositive=false, stepHigh=false;",
                      "static bool minSwitchClosed=false, xSwitchClosed=false, ySwitchClosed=false, directionPositive=false, stepHigh=false;")
    fixture = replace(fixture, "        if(PinNumber==Z_MIN_PIN)return !minSwitchClosed;",
                      "        if(PinNumber==X_MIN_PIN)return !xSwitchClosed;\n        if(PinNumber==Y_MIN_PIN)return !ySwitchClosed;\n        if(PinNumber==Z_MIN_PIN)return !minSwitchClosed;")
    fixture = replace(fixture, '#include "home-model-slot.inc"',
                      '#define TASK0043_HOMEAXIS_SUPPORT\n#include "task0043-cmp-homeaxis.inc"\n#undef TASK0043_HOMEAXIS_SUPPORT')
    fixture = replace(fixture, "static bool scan=false,prime=false,paused=false,calibration=true,unlocked=true;",
                      "static bool scan=false,prime=false,paused=false,calibration=true;")
    fixture = replace(fixture, "    bool allowsQueueAdvance() const{return !paused;}",
                      "    bool allowsQueueAdvance() const{return !paused;}\n    bool isPaused() const{return paused;}")
    fixture = replace(fixture, "bool movementUnlocked(){return unlocked;}\n", "")
    fixture = replace(fixture, "float stepsPerMm(uint8_t axis){assert(axis==Z_AXIS);return axisStepsPerMM_[axis];}",
                      "float stepsPerMm(uint8_t axis){assert(axis<=Z_AXIS);return axisStepsPerMM_[axis];}")
    fixture = replace(fixture, '#include "home-reference.inc"',
                      '#define TASK0043_HOMEAXIS_PRINTER\n#include "task0043-cmp-homeaxis.inc"\n#undef TASK0043_HOMEAXIS_PRINTER\n#include "home-reference.inc"\n#include "homeaxis-reference.inc"')
    fixture = replace(fixture, '#include "task0043-cmp-full-home.inc"', '#include "task0043-cmp-homeaxis.inc"')
    return fw, fixture, pieces, original


def main():
    tests = Path(__file__).resolve().parent
    fw, fixture, pieces, _ = homeaxis_inputs(tests)
    builder = runpy.run_path(str(tests / "task0043-cmp-full-home.py"))
    replace = builder["replace"]
    with TemporaryDirectory(prefix="rfx-task0043-homeaxis-") as temp:
        build = Path(temp)
        (build / "homeaxis.cpp").write_text(fixture)
        for name, content in pieces.items():
            (build / name).write_text(content)
        variants = (("single", 1, None), ("dual", 2, None),
                    ("no-cmp-resets-selection", 1, "selected P survives outer homeAxis"),
                    ("reference-discards-observation", 1, "outer homeAxis context cleanup reopened an old observation"))
        for name, extruders, assertion in variants:
            service = pieces["service.inc"]
            lifecycle = pieces["cmp-wait.inc"]
            if name == "no-cmp-resets-selection":
                service = replace(service, "    if (clearSense) {",
                    "    if (clearSense) {\n"
                    "        assert(servicePhase==2&&!cmpVisits&&!moves&&exclusions==1);\n"
                    "        assert(axisCount==1&&axisOrder[0]==X_AXIS&&!axisMoves[Z_AXIS]);\n"
                    '        std::fputs("Task0043 wrong no-CMP selection writer reached in actual XY wait\\n",stderr);\n'
                    "        controller.beginSelection();")
            if name == "reference-discards-observation":
                lifecycle = replace(lifecycle, "    senseOffsetControl.revokeObservationLocked();",
                    "    senseOffsetControl.discardObservationLocked();")
            (build / "service.inc").write_text(service)
            (build / "cmp-wait.inc").write_text(lifecycle)
            exe = build / name
            command = [os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                       "-fsanitize=undefined", "-fno-sanitize-recover=all", "-DNUM_EXTRUDER=" + str(extruders),
                       "-I", str(build), "-I", str(tests), "-I", str(fw), str(build / "homeaxis.cpp"), "-o", str(exe)]
            subprocess.run(command, check=True, cwd=build)
            result = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30, cwd=build)
            if assertion is None:
                assert result.returncode == 0, result.stderr
                print(result.stdout, end="")
            else:
                assert result.returncode == -signal.SIGABRT, (name, result.returncode, result.stderr)
                assert assertion in result.stderr, (name, result.stderr)
                if name == "no-cmp-resets-selection":
                    assert "Task0043 wrong no-CMP selection writer reached in actual XY wait" in result.stderr, result.stderr
                print("Task0043 homeAxis negative control: " + name + " compiled, precise SIGABRT PASS")


if __name__ == "__main__":
    main()
