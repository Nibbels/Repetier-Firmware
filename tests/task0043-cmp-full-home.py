"""Private complete Z-home composition, with finite movement/endstop inputs.

No current-tree writes, full homeAxis/XY/presentation claim or job/tag policy.
"""
import os
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True


def replace(source, old, new):
    assert source.count(old) == 1, (old, source.count(old))
    return source.replace(old, new, 1)


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start + len(first))]


def reset_service(pressure):
    """Actual foreground reset owner with supplied ADC/context boundary.

    These physical-home tests deliberately do not execute learning. The full
    fresh-runtime replay owns ADC/context admission and decisions. Retain the
    complete reset prefix, including pending-Lower, numeric retirement and S.
    """
    source = section(pressure, "SenseOffsetService beginSenseOffsetService(",
                     "    const bool thermal = senseThermalReady(")
    source = replace(source, "StrainGauge::Sample previous;", "SenseOffsetResetGauge::Sample previous;")
    source = replace(source, "Printer::strainGauge.latest(now, previous) == StrainGauge::Availability::Fault",
                     "senseOffsetResetGauge.latest(now, previous) == SenseOffsetResetGauge::Fault")
    source = replace(source, "            controller.discardObservationLocked();",
                     "            controller.discardObservationLocked();\n            observerRetired = true;")
    return '''#include "PressureFeatures.h"
static bool observerRetired=false;
struct SenseOffsetResetGauge {
    struct Sample {};
    enum Availability { Waiting, Fault };
    Availability latest(uint32_t,Sample&)const{return Waiting;}
} senseOffsetResetGauge;
''' + source + "    return {0, false}; // supplied ineligible context; no ADC event/learning in this replay\n}\n"


def cmp_inputs(fw):
    """Installed CMP/reference/decoder owners shared by the narrow replays."""
    def read(name):
        return (fw / name).read_text(encoding="utf-8")
    printer = read("Printer.h")
    motion = read("Motion.h")
    pieces = {
        "SenseOffsetControl.h": read("SenseOffsetControl.h"),
        "SenseOffsetMinimum.h": read("SenseOffsetMinimum.h"),
        "disable.inc": section(printer, "    static inline void disableCMPnow() {",
            "    static void disableCMPnow(bool wait);").replace(
                "    static inline void disableCMPnow() {", "void Printer::disableCMPnow() {", 1),
        "enable.inc": section(read("Printer.cpp"), "void Printer::enableCMPnow(",
            "\nvoid Printer::admitPrintMotion("),
        "service.inc": reset_service(read("PressureFeatures.cpp")),
        "decoder.inc": section(read("EepromZoneLive.cpp").split("bool LiveSettings::applyBlock(", 1)[1],
            "    case SenseOffset: {", "    case Pressure: {"),
        "home.inc": section(read("Homing.cpp"), "        // Homing ausschalten und zCMP (...) auch.",
            "\n        //1. Schnelles Fahren"),
        "lifecycle.inc": section(read("Printer.cpp"), "void Printer::beginSenseOffsetSelection()",
            "void Printer::disableCMPnow(bool wait)"),
    }
    # A supplied slot view shares the actual axis/guard accessors. Publication
    # and execution are covered by the separate actual first-model replay.
    pieces["home-model-slot.inc"] = '#include "QueueTask.h"\n'
    pieces["home-model-slot.inc"] += section(motion, "constexpr int FLAG_WARMUP", "enum DirectMovePhase")
    pieces["home-model-slot.inc"] += """struct PrintLine {
    uint8_t flags=0,joinFlags=0,dir=0,primaryAxis=X_AXIS;
    int32_t delta[4]{},stepsRemaining=0;
    QueueTask task=QueueTask::None;
    void setQueueTaskId(QueueTask value){task=value;}
    static bool hasLines();
    static bool directMoveActive();
    static int32_t guardedAxisPosition(uint8_t);
#ifdef TASK0043_PRESENTATION_CMP
    static void stopDirectMove();
    static void discardQueuedMoves();
    static GuardedMoveResult runGuardedMoveTo(uint8_t,int32_t,uint16_t,GuardedStop,GuardedMoveOwner);
#endif
""" + section(motion, "    inline bool isXPositiveMove()", "    static const MoveQueue& queuedMoves()")
    pieces["home-model-slot.inc"] += section(motion, "    inline bool isWarmUp() const", "    inline void setWaitForXLinesFilled(")
    pieces["home-model-slot.inc"] += next(row + "\n" for row in motion.splitlines()
        if row.startswith("    QueueTask queueTaskId()")) + "};\n"
    return pieces


def full_home_inputs(tests):
    fw = tests.parent / "Repetier"
    def read(name):
        return (fw / name).read_text(encoding="utf-8")
    printer, homing, z_motion = read("Printer.h"), read("Homing.cpp"), read("ZMotion.cpp")
    pieces = cmp_inputs(fw)
    pieces["home-reference.inc"] = section(printer, "    static void setXYHomed(", "    static float feedrate;")
    pieces["home-reference.inc"] += section(printer, "    static INLINE uint8_t isAxisHomed(", "    } // isAxisHomed") + "    }\n"
    pieces["home-reference.inc"] += section(printer, "    static INLINE bool areAxisHomed()", "    static inline void setHomed(")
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
    pieces["full-home-source.inc"] = full_home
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
        reset_selection = replace(full_home, "        setHomed(-1, -1, false);",
            "        beginSenseOffsetSelection();\n        setHomed(-1, -1, false);")
        for name, source in (("selected", full_home), ("home-resets-selection", reset_selection)):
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
        print("Task0043 full Z home negative control: selection reset in actual home owner rejected by SIGABRT PASS")



if __name__ == "__main__":
    main()
