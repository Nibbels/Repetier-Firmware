"""Installed selection versus physical learning eligibility.

The superseded M3909/AutoStart comparison remains at e52c0d7. Reuse the
actual fresh service/driver fixture with the real PrintJob state machine;
retain the independent112 contexts,4 late-transition and270900 cap assertions.
Three supplied foreground contexts interrupt a nine-sample window between
services; the actual Timer1 terminal remains at the final preparation cut.
Full accepted Stop/completion selection lifetimes are checked separately.
Physical motion/thermal inputs are supplied; no timing/calibration claim.
"""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    fresh = runpy.run_path(str(tests / "task0043-fresh-runtime.py"))
    files = fresh["fragments"](tests, fw)
    source = (tests / "task0043-fresh-runtime.cpp").read_text()
    fixture = source[:source.index("static void basicGainAndFreshness()")]
    fixture = fresh["replace"](fixture, '#include "SenseOffsetControl.h"', '#include "PrintJob.h"\n#include "SenseOffsetControl.h"')
    fixture = fresh["replace"](fixture,
        "struct Job {bool printing=true,blocked=false;bool isPrinting(){return printing;}bool commandsBlocked(){return blocked;}bool machineFaulted() { return injectedFault || emergencyLocked(); } bool emergencyLocked(){return blocked;}}printJob;",
        "PrintJob printJob;")
    files["selection-runtime-fixture.inc"] = fixture
    with TemporaryDirectory(prefix="rfx-task0043-sense-selection-") as temp:
        build = Path(temp)
        for name, content in files.items():
            (build / name).write_text(content)
        exe = build / "sense-selection"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                        "-I", str(tests), str(tests / "task0043-sense-selection.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], cwd=build, check=True, timeout=30)


if __name__ == "__main__":
    main()
