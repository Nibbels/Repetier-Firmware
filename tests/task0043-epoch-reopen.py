"""Task0043: source-backed settled-home epoch comparison, not a shipping job ID."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"

    def read(name):
        return (fw / name).read_text(encoding="utf-8")

    def section(source, first, last):
        start = source.index(first)
        return source[start:source.index(last, start)]

    motion, commands, homing = read("Motion.h"), read("Commands.cpp"), read("Homing.cpp")
    gauge = read("StrainGauge.cpp")
    home = homing[homing.index("void Printer::homeDigits()") :]
    anchor = "    if (homeAxis(xaxis, yaxis, zaxis))\n        enableCMPnow();"
    assert home.count(anchor) == 1
    home = home.replace(anchor, "    if (homeAxis(xaxis, yaxis, zaxis)) {\n"
                        "        if (xaxis && yaxis && zaxis) reopenLearningIfSettled();\n"
                        "        enableCMPnow();\n    }")
    fragments = {
        "flags.inc": section(motion, "constexpr int FLAG_WARMUP", "enum DirectMovePhase"),
        "axis.inc": section(motion, "    inline bool isXPositiveMove()", "    static const MoveQueue& queuedMoves()"),
        "axis-set.inc": section(read("Motion.cpp"), "void PrintLine::setAxisSteps(", "void PrintLine::setSegmentGeometry("),
        "flow.inc": section(read("MotionPlanner.cpp"), "    move.joinFlags &= ~(FLAG_JOIN_EXTRUDING", "    // Both calibrated"),
        "queue.inc": section(read("MoveQueue.h"), "class MoveQueue {", "inline const MoveQueue&"),
        "wait.inc": section(commands, "void MachineInactivity::WaitOwner::admit()", "void Commands::printCurrentPosition()"),
        "home.inc": home,
        "gauge-zero.inc": gauge[gauge.index("void StrainGauge::clearZeroOffset()") :],
        "cmp.inc": section(read("Printer.cpp"), "void Printer::enableCMPnow(", "void Printer::admitPrintMotion()"),
        "idle.inc": read("IdleStatus.cpp").replace('#include "HAL.h"\n', ""),
    }
    with TemporaryDirectory(prefix="rfx-task0043-epoch-reopen-") as temp:
        build = Path(temp)
        for name, value in fragments.items():
            (build / name).write_text(value, encoding="utf-8")
        exe = build / "epoch-reopen"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                        str(tests / "task0043-epoch-reopen.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
