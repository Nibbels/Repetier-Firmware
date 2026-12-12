"""Retained settings/lifecycle obligations after M3909 retirement.

The unselected wire proposal (P0/AutoStart, field masks, blocked-command
admission and full-home reset) remains at published46dc53a4/e52c0d7. Its
actual wire replacement is task0043-m3909-retirement.py's full dispatch
gate. This runner now exercises the installed saved-field transaction,
read-only access, idle/home lifetime and accepted end/Stop owners.
"""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    shared = runpy.run_path(str(tests / "task0043-preset-writers.py"))
    section = shared["section"]
    files = shared["settings_fragments"](fw)
    printer = (fw / "Printer.cpp").read_text()
    homing = (fw / "Homing.cpp").read_text()
    files.update({
        "admission.inc": section(printer, "void Printer::admitPrintMotion()", "\nbool Printer::needsCMPwait("),
        "selection.inc": section(printer, "void Printer::beginSenseOffsetSelection()", "void Printer::loseSenseOffsetReferenceLocked()"),
        "home.inc": homing[homing.index("void Printer::homeAxesAndEnableCompensation("):],
        "completion.inc": section((fw / "PrintJob.cpp").read_text(), "void PrintJob::runCompletion(", "\nnamespace {"),
        "stop.inc": section(printer, "void Printer::stopPrint()", "\nvoid Printer::finishPrintStop()"),
        "idle.inc": (fw / "IdleStatus.cpp").read_text().replace('#include "HAL.h"\n', ""),
        "standby.inc": runpy.run_path(str(tests / "task0043-selection-lifetime.py"))["standby_fragment"]((fw / "RF.cpp").read_text()),
    })
    for name in ("GCodeCommands.cpp", "GCodeCommands.h", "GCodeMotion.cpp", "QueueTask.h", "StepExecutor.cpp", "Printer.cpp", "Printer.h"):
        source = (fw / name).read_text()
        for retired in ("setSenseOffsetParameters", "EnableSenseOffset", "enableSenseOffsetnow"):
            assert retired not in source, (name, retired)
    with TemporaryDirectory(prefix="rfx-task0043-m3909-selection-") as temp:
        build = Path(temp)
        for name, content in files.items():
            (build / name).write_text(content)
        exe = build / "selection"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                        str(tests / "task0043-m3909-selection.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], cwd=build, check=True, timeout=30)


if __name__ == "__main__":
    main()
