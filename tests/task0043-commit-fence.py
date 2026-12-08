"""Task0043: actual old SenseOffset commit versus test-only sticky fence.

Use real controller, offset, PrintPause and job fragments. No real ADC or
motion is executed; every revocation is a directed fixture event.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start)]


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    pressure = (firmware / "PressureFeatures.cpp").read_text(encoding="utf-8")
    original = section(pressure, "static void serviceSenseOffset(", "\nvoid handleStrainGaugeFeatures(")
    anchor = "    // A queued pause or settings change can arrive while calculating the increment.\n"
    assert original.count(anchor) == 1
    candidate = original.replace(anchor, "    const bool witnessed=fence.takeLocked();\n" + anchor)
    anchor = "    if (Printer::pause.allowsSenseOffsetLearning() &&"
    assert candidate.count(anchor) == 1
    candidate = candidate.replace(anchor, "    if (witnessed && Printer::pause.allowsSenseOffsetLearning() &&")
    pause = (firmware / "PrintPause.cpp").read_text(encoding="utf-8")
    fragments = [section(pause, "bool PrintPause::acceptsPauseRequest()", "\nvoid PrintPause::queueRequest("),
                 section(pause, "void PrintPause::cancelLocked()", "\nvoid PrintPause::serviceMotion("),
                 section(pause, "PrintPause::SenseOffsetSample PrintPause::beginSenseOffsetSample()", "\nvoid PrintPause::waitUntilSettled(")]
    with TemporaryDirectory(prefix="rfx-task0043-commit-fence-") as temp:
        build = Path(temp)
        for name, value in (("commit-original.inc", original), ("commit-fenced.inc", candidate),
                            ("commit-pause-firmware.inc", "\n".join(fragments))):
            (build / name).write_text(value, encoding="utf-8")
        exe = build / "commit-fence"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(firmware),
                        str(tests / "task0043-commit-fence.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=10)


if __name__ == "__main__":
    main()
