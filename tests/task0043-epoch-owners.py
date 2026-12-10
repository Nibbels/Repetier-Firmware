"""Task0043: bind retirement to existing reference/Stop/completion owners.

Private source comparison. No new job discriminator or production hooks.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def section(s, first, last):
    start = s.index(first)
    return s[start:s.index(last, start)]


def replace(s, old, new):
    assert s.count(old) == 1, old
    return s.replace(old, new, 1)


def fragments(fw):
    def read(name):
        return (fw / name).read_text(encoding="utf-8")
    printer, motion, planner = read("Printer.h"), read("Motion.h"), read("MotionPlanner.cpp")
    # On real reference loss, before the existing potentially reentrant
    # CMP wait. Do not equate every generic CMP or mesh reset with retirement.
    homed = section(printer, "    static inline void setHomed(", "    static INLINE uint8_t isAllSwitchedOff()")
    homed = replace(homed, "        if (!areAxisHomed())\n            disableCMPnow(true);",
                    "        if (!areAxisHomed()) {\n            retireLearning();\n            disableCMPnow(true);\n        }")
    stop = section(read("Printer.cpp"), "void Printer::stopPrint()", "\nvoid Printer::finishPrintStop()")
    stop = replace(stop, "    if (!printJob.beginStop())\n        return;",
                   "    if (!printJob.beginStop())\n        return;\n    retireLearningLocked();")
    complete = section(read("PrintJob.cpp"), "void PrintJob::runCompletion(", "\nnamespace {")
    complete = replace(complete, "    if (beginPresentation()) {",
                       "    if (beginPresentation()) {\n        Printer::retireLearning();")
    return {
        "flags.inc": section(motion, "constexpr int FLAG_WARMUP", "enum DirectMovePhase"),
        "axis.inc": section(motion, "    inline bool isXPositiveMove()", "    static const MoveQueue& queuedMoves()"),
        "axis-set.inc": section(read("Motion.cpp"), "void PrintLine::setAxisSteps(", "void PrintLine::setSegmentGeometry("),
        "flow.inc": section(planner, "    move.joinFlags &= ~(FLAG_JOIN_EXTRUDING", "    // Both calibrated"),
        "xy-home.inc": section(printer, "    static void setXYHomed(", "    static float feedrate;"),
        "home-query.inc": section(printer, "    static INLINE uint8_t isAxisHomed(", "    } // isAxisHomed") + "    }\n"
                          + section(printer, "    static INLINE bool areAxisHomed()", "    static inline void setHomed("),
        "set-homed.inc": homed, "stop.inc": stop, "completion.inc": complete,
        "idle.inc": read("IdleStatus.cpp").replace('#include "HAL.h"\n', ""),
    }


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    with TemporaryDirectory(prefix="rfx-task0043-epoch-owners-") as temp:
        build = Path(temp)
        for name, value in fragments(fw).items():
            (build / name).write_text(value, encoding="utf-8")
        exe = build / "epoch-owners"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                        str(tests / "task0043-epoch-owners.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
