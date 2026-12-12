"""Task0043: installed selection lifetime across actual idle/job owners.

The former P0/AutoStart and two-field overlay experiment is preserved at
e52c0d7. The installed policy has one saved cap and a positive live P; only
explicit selection boundaries reset P. Physical motion and storage are
supplied here and exercised by the maintained motion/load suites.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def section(s, first, last):
    start = s.index(first)
    return s[start:s.index(last, start)]


def replace(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f"review Task0043 lifetime anchor {old!r}")
    return s.replace(old, new, 1)


def standby_fragment(source):
    # CU034 added a terminal guard before the same idle transition and
    # moved inactivity processing into a new owner. Keep both in scope.
    return section(source, "    if (Printer::blockAll || Printer::printJob.emergencyLocked()) return;\n\n    if (!Printer::pause.isPaused() && !Printer::startLine.active()) {",
                   "\n\n    const auto active = [] {")


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    def read(name):
        return (fw / name).read_text(encoding="utf-8")
    printer = read("Printer.cpp")
    admission = section(printer, "void Printer::admitPrintMotion()", "\nbool Printer::needsCMPwait(")
    selection = section(printer, "void Printer::beginSenseOffsetSelection()", "void Printer::loseSenseOffsetReferenceLocked()")
    idle = read("IdleStatus.cpp").replace('#include "HAL.h"\n', "")
    finish = section(read("StepExecutor.cpp"), "    if (queue.count() == 0 && !isAnyScanRunning()) {", "\n}\n\nvoid StepExecutor::initializeQueuedPath(")
    standby = standby_fragment(read("RF.cpp"))
    with TemporaryDirectory(prefix="rfx-task0043-lifetime-") as temp:
        build = Path(temp)
        for name, content in (("admission.inc", admission), ("selection.inc", selection), ("idle.inc", idle), ("finish.inc", finish), ("standby.inc", standby)):
            (build / name).write_text(content, encoding="utf-8")
        exe = build / "lifetime"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw), str(tests / "task0043-selection-lifetime.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], cwd=build, check=True, timeout=30)


if __name__ == "__main__":
    main()
