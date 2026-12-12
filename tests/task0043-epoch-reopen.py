"""Task0043: actual homing/queue drain preserves the consumed opening.

The optional full-home reopening proposal remains at e52c0d7. It is not the
installed lifetime contract. Retain its complete wait/queue/Advance/ADC-zero
matrix against the actual minimum and reference boundary instead.
"""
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
        "selection.inc": section(read("Printer.cpp"), "void Printer::beginSenseOffsetSelection()", "void Printer::disableCMPnow(bool wait)"),
        "idle.inc": read("IdleStatus.cpp").replace('#include "HAL.h"\n', ""),
    }
    with TemporaryDirectory(prefix="rfx-task0043-epoch-reopen-") as temp:
        build = Path(temp)
        for name, value in fragments.items():
            (build / name).write_text(value, encoding="utf-8")
        anchor = "    if (homeAxis(xaxis, yaxis, zaxis))\n        enableCMPnow();"
        assert home.count(anchor) == 1
        reopened = home.replace(anchor, "    if (homeAxis(xaxis, yaxis, zaxis)) {\n"
                                "        if (xaxis && yaxis && zaxis) beginSenseOffsetSelection();\n"
                                "        enableCMPnow();\n    }")
        for name, source, rejected in (("actual", home, False), ("home-rearms", reopened, True)):
            (build / "home.inc").write_text(source)
            exe = build / name
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                            str(tests / "task0043-epoch-reopen.cpp"), "-o", str(exe)], check=True)
            result = subprocess.run([str(exe)], cwd=build, capture_output=True, text=True, timeout=30)
            if rejected:
                assert result.returncode == -6 and "unusedOpening()" in result.stderr, result.stderr
            else:
                assert result.returncode == 0, result.stderr
                print(result.stdout, end="")
        print("Task0043 full-home selection rearm negative control rejected PASS")


if __name__ == "__main__":
    main()
