"""Actual rare XY/E admission fragments with the qualified boundary marks.

Reuse the full motion replay's exact hook generator. Independent small
hardware-free owner fixture, not a full ISR or physical timing witness.
"""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start)]


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    hook = runpy.run_path(str(tests.parent / "research/task0043/motion-boundary-hooks.py"))
    source = hook["mark_boundary_events"]((firmware / "StepExecutor.cpp").read_text(encoding="utf-8"))
    xy = section(source, "template <int8_t limitDirection>", "\n#ifdef __AVR__")
    overtravel = section(source, "static inline bool hasQueuedOvertravel()", "\nMotorWake motorWake;")
    retry = section(source, "        if (move->isEMove() &&\n            !Printer::extrusionOutput.blocked()", "\n\n        if (move->isEMove())")
    guard = section(source, "            if (Printer::extrusionOutput.blocked() || Printer::printJob.machineFaulted() ||", "\n\n            if (doESteps)")
    with TemporaryDirectory(prefix="rfx-task0043-boundary-faults-") as temp:
        build = Path(temp)
        (build / "boundary-faults-firmware.inc").write_text(
            xy + "\n" + overtravel + "\n"
            "static uint16_t retryGuard(PrintLine* move,bool forQueue,bool due) {\n"
            "    struct { int32_t value[4]; } errors{{0,0,0,due?0:1}};\n" + retry + "\n    return 0;\n}\n"
            "static bool eGuard(bool forQueue,bool doESteps) {\n" + guard + "\n    return doESteps;\n}\n",
            encoding="utf-8")
        exe = build / "boundary-faults"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(firmware),
                        str(tests / "task0043-boundary-faults.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=10)


if __name__ == "__main__":
    main()
