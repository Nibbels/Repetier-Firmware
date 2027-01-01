"""Task0043: positive base demand versus tagged deposition alone.

Actual E admission/Bresenham/ECMP and ADC effect code; fixed slot/service
schedule and E output sink supplied. No production hook or rate selection.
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
    fw = tests.parent / "Repetier"
    adc = runpy.run_path(str(tests / "task0043-adc-events.py"))
    replace = adc["replace_once"]
    executor = (fw / "StepExecutor.cpp").read_text()
    effect = section(executor, "        if (move->isEMove()) {\n            HAL::allowInterrupts();", "        if (move->isXMove()) {")
    effect = replace(effect, "\n                Printer::extrusionOutput.addSteps(dir);",
                     "\n                Printer::extrusionOutput.addSteps(dir);\n                noteDemand(forQueue, forward);")
    errors = section((fw / "StepExecutor.h").read_text(), "    struct StepErrors {", "    enum class DirectionOwner")
    motion = (fw / "Motion.h").read_text()
    axes = section(motion, "    inline bool isEPositiveMove()", "    inline bool isENegativeMove()") + section(motion, "    inline bool isEMove()", "    inline bool isEOnlyMove()")
    axes += section(motion, "    inline bool isXOrYMove()", "    inline bool isZMove()")
    header, driver = ((fw / "StrainGauge.h").read_text(), (fw / "StrainGauge.cpp").read_text())
    driver = adc["instrument"](driver[driver.index("namespace {"):])
    device = replace((tests / "strain-gauge-device.h").read_text(), "struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };\n", "")
    fresh = (tests / "task0043-fresh-window.cpp").read_text()
    first = fresh.index("constexpr int cap=30, P=1500, allowance=500;")
    last = fresh.index("void controls() {", first)
    with TemporaryDirectory(prefix="rfx-task0043-positive-demand-") as temp:
        build = Path(temp)
        for name, value in (("e-effect.inc", effect), ("errors.inc", errors), ("axes.inc", axes),
                            ("strain-gauge-firmware.inc", driver), ("StrainGauge.h", header), ("device.inc", device),
                            ("fresh-block.inc", fresh[first:last].rstrip() + "\n")):
            (build / name).write_text(value)
        exe = build / "demand"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                        str(tests / "task0043-positive-demand.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
