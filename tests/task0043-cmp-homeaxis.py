"""Private actual homeAxis/XY composition; finite motor/service inputs only.

Reuse the qualified FullHome builder and selected CMP/one-shot policy. No
presenter, geometric epoch reopen, production writes or hardware timing claim.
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
    shared = runpy.run_path(str(tests / "task0043-preset-writers.py"))
    replace, section = shared["replace"], shared["section"]
    builder = runpy.run_path(str(tests / "task0043-cmp-full-home.py"))
    fw, fixture, pieces, _ = builder["full_home_inputs"](tests)

    def read(name):
        return (fw / name).read_text(encoding="utf-8")

    printer, homing = read("Printer.h"), read("Homing.cpp")
    original = section(homing, "int8_t Printer::anyHomeDir(", "bool Printer::anyEndstop(")
    original += homing[homing.index("static __attribute__((noinline,noclone)) bool moveHomeAxis("):]
    old_prefix = section(homing, "        // Homing ausschalten und zCMP (...) auch.",
                         "\n        //1. Schnelles Fahren")
    pieces["full-home-source.inc"] = replace(original, old_prefix, pieces["home.inc"])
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
                         ("Configuration.h", "constexpr int ACCELERATION_MAX_XY"),
                         ("Motion.h", "constexpr int FLAG_QUEUE_TASK")):
        rows = [line for line in read(name).splitlines() if line.startswith(anchor)]
        assert len(rows) == 1, (name, anchor)
        pieces["home-constants.inc"] += rows[0] + "\n"

    fixture = replace(fixture, "#define NUM_EXTRUDER 2\n", "#ifndef NUM_EXTRUDER\n#define NUM_EXTRUDER 1\n#endif\n")
    fixture = replace(fixture, "#define Z_MIN_PIN 1\n", "#define X_MIN_PIN 5\n#define Y_MIN_PIN 6\n#define Z_MIN_PIN 1\n")
    fixture = replace(fixture, "static bool minSwitchClosed=false, directionPositive=false, stepHigh=false;",
                      "static bool minSwitchClosed=false, xSwitchClosed=false, ySwitchClosed=false, directionPositive=false, stepHigh=false;")
    fixture = replace(fixture, "        if(PinNumber==Z_MIN_PIN)return !minSwitchClosed;",
                      "        if(PinNumber==X_MIN_PIN)return !xSwitchClosed;\n        if(PinNumber==Y_MIN_PIN)return !ySwitchClosed;\n        if(PinNumber==Z_MIN_PIN)return !minSwitchClosed;")
    fixture = replace(fixture, "constexpr uint8_t X_AXIS=0,Y_AXIS=1,Z_AXIS=2;",
                      "constexpr uint8_t X_AXIS=0,Y_AXIS=1,Z_AXIS=2,E_AXIS=3;\n#define TASK0043_HOMEAXIS_SUPPORT\n#include \"task0043-cmp-homeaxis.inc\"\n#undef TASK0043_HOMEAXIS_SUPPORT")
    fixture = replace(fixture, "static bool scan=false,prime=false,paused=false,calibration=true,unlocked=true;",
                      "static bool scan=false,prime=false,paused=false,calibration=true;")
    fixture = replace(fixture, "    bool allowsSenseOffsetLearning() const{return !paused;}",
                      "    bool allowsSenseOffsetLearning() const{return !paused;}\n    bool isPaused() const{return paused;}")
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
    shared = runpy.run_path(str(tests / "task0043-preset-writers.py"))
    replace, section = shared["replace"], shared["section"]
    # Restore the actual old no-CMP writer only in the rejecting build. Its
    # retired disable() body is extracted unchanged, never a shipping shim.
    original_pressure = (fw / "PressureFeatures.cpp").read_text()
    context_start = "    if (!Printer::zMotion.compensationEnabled()) {"
    context_end = "\n    const auto limits = controller.limits();"
    old_context = section(original_pressure, context_start, context_end)
    selected_context = section(pieces["service.inc"], context_start, context_end)
    old_disable = section((fw / "SenseOffsetControl.h").read_text(),
                          "    bool disable() {", "    bool autoStart() const")
    with TemporaryDirectory(prefix="rfx-task0043-homeaxis-") as temp:
        build = Path(temp)
        (build / "homeaxis.cpp").write_text(fixture)
        for name, content in pieces.items():
            (build / name).write_text(content)
        variants = (("single", 1, None), ("dual", 2, None),
                    ("old-no-cmp-p-clear", 1, "selected P survives outer homeAxis"),
                    ("recognition-rearm", 1, "outer homeAxis context cleanup rearmed recognition"))
        for name, extruders, assertion in variants:
            header = pieces["SenseOffsetControl.h"]
            service = pieces["service.inc"]
            if name == "old-no-cmp-p-clear":
                service = replace(service, selected_context, old_context)
                anchor = "    bool inLearningRange() const { return inLearningRange_; }"
                header = replace(header, anchor, old_disable + anchor)
            if name == "recognition-rearm":
                header = replace(header,
                    "    void suspendMeasurementLocked() {\n        revokePresetLocked();",
                    "    void suspendMeasurementLocked() {\n        if (preset_ != PresetPhase::Idle) preset_ = PresetPhase::Revoked;")
            (build / "SenseOffsetControl.h").write_text(header)
            (build / "service.inc").write_text(service)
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
                if name == "old-no-cmp-p-clear":
                    assert "Task0043 old no-CMP writer reached in actual XY wait" in result.stderr, result.stderr
                print("Task0043 homeAxis negative control: " + name + " compiled, precise SIGABRT PASS")


if __name__ == "__main__":
    main()
