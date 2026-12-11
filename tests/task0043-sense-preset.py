"""Actual saved default/live P lifetime, panel actions and admission.

The superseded AutoStart/P0/admission-reset prototype is preserved at
e52c0d7 and documented in adaptive-sense-offset-settings.md. Actual M3909
wire retirement has its separate full-dispatch gate; this runner retains
the settings, failed-write, consecutive-admission and tail invariants.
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
    printer = (fw / "Printer.cpp").read_text()
    files = shared["settings_fragments"](fw)
    files["admission.inc"] = section(printer, "void Printer::admitPrintMotion()", "\nbool Printer::needsCMPwait(")
    files["selection.inc"] = section(printer, "void Printer::beginSenseOffsetSelection()", "void Printer::loseSenseOffsetReferenceLocked()")
    # No callable or delayed activation can restore an earlier stored P.
    for name in ("GCodeMotion.cpp", "QueueTask.h", "StepExecutor.cpp", "Printer.cpp", "Printer.h"):
        source = (fw / name).read_text()
        assert "setSenseOffsetParameters" not in source, name
        assert "EnableSenseOffset" not in source, name
        assert "enableSenseOffsetnow" not in source, name
    with TemporaryDirectory(prefix="rfx-task0043-sense-preset-") as temp:
        build = Path(temp)
        for name, content in files.items():
            (build / name).write_text(content)
        exe = build / "sense-preset"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                        str(tests / "task0043-sense-preset.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], cwd=build, check=True, timeout=30)


if __name__ == "__main__":
    main()
