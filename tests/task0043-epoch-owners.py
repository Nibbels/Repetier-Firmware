"""Task0043: installed reference/Stop/completion observation owners.

The retired geometric-epoch/preset prototype remains at e52c0d7. Compile
actual minimum, controller and lifecycle functions; retain all independent
reference flags, admission, tail, manual-offset and clearance assertions.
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
    homed = section(printer, "    static inline void setHomed(", "    static INLINE uint8_t isAllSwitchedOff()")
    stop = section(read("Printer.cpp"), "void Printer::stopPrint()", "\nvoid Printer::finishPrintStop()")
    complete = section(read("PrintJob.cpp"), "void PrintJob::runCompletion(", "\nnamespace {")
    # Counters observe actual owner calls without supplying their behavior.
    lifecycle = section(read("Printer.cpp"), "void Printer::beginSenseOffsetSelection()", "void Printer::disableCMPnow(bool wait)")
    lifecycle = replace(lifecycle, "void Printer::beginSenseOffsetSelection() {", "void Printer::beginSenseOffsetSelection() {\n    ++retirements;")
    lifecycle = replace(lifecycle, "void Printer::loseSenseOffsetReferenceLocked() {", "void Printer::loseSenseOffsetReferenceLocked() {\n    ++retirements;")
    return {
        "flags.inc": section(motion, "constexpr int FLAG_WARMUP", "enum DirectMovePhase"),
        "axis.inc": section(motion, "    inline bool isXPositiveMove()", "    static const MoveQueue& queuedMoves()"),
        "axis-set.inc": section(read("Motion.cpp"), "void PrintLine::setAxisSteps(", "void PrintLine::setSegmentGeometry("),
        "flow.inc": section(planner, "    move.joinFlags &= ~(FLAG_JOIN_EXTRUDING", "    // Both calibrated"),
        "xy-home.inc": section(printer, "    static void setXYHomed(", "    static float feedrate;"),
        "home-query.inc": section(printer, "    static INLINE uint8_t isAxisHomed(", "    } // isAxisHomed") + "    }\n"
                          + section(printer, "    static INLINE bool areAxisHomed()", "    static inline void setHomed("),
        "set-homed.inc": homed, "stop.inc": stop, "completion.inc": complete,
        "lifecycle.inc": lifecycle,
        "disable-cmp.inc": section(printer, "    static inline void disableCMPnow()", "    static void disableCMPnow(bool wait);"),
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
        subprocess.run([str(exe)], cwd=build, check=True, timeout=30)


if __name__ == "__main__":
    main()
