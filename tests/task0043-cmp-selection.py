"""Installed selected-P and physical CMP/home-reset owners.

The shared reset prefix uses an explicitly waiting ADC and ineligible context;
unique conversion admission and learning belong to task0043-fresh-runtime.py.
The obsolete optional successful-once recognition comparison remains pinned at
historical d771; no private preset/controller implementation is rebuilt here.
"""
import os
from pathlib import Path
import runpy
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True


def compile_fixture(build, tests, fw, pieces, name):
    for path, content in pieces.items():
        (build / path).write_text(content, encoding="utf-8")
    exe = build / name
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                    "-fsanitize=undefined", "-fno-sanitize-recover=all", "-DTASK0043_SELECTED_CMP",
                    "-I", str(build), "-I", str(fw), str(tests / "task0043-cmp-selection.cpp"),
                    "-o", str(exe)], check=True)
    return exe


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    common = runpy.run_path(str(tests / "task0043-cmp-full-home.py"))
    replace = common["replace"]
    selected = common["cmp_inputs"](fw)
    selected["ZOffset.h"] = (fw / "ZOffset.h").read_text()
    variants = [("selected", dict(selected), None)]
    rearm = dict(selected)
    rearm["lifecycle.inc"] = replace(rearm["lifecycle.inc"],
        "    senseOffsetControl.revokeObservationLocked();",
        "    senseOffsetControl.discardObservationLocked();")
    variants.append(("context-reopens-old", rearm, "CMP context cleanup reopened an old observation"))
    home = dict(selected)
    home["home.inc"] = replace(home["home.inc"], "        setHomed(-1, -1, false);",
        "        beginSenseOffsetSelection();\n        setHomed(-1, -1, false);")
    variants.append(("home-resets-selection", home, "selected P survives physical context loss"))
    service = dict(selected)
    service["service.inc"] = replace(service["service.inc"], "    if (clearSense) {",
        "    if (clearSense) {\n        controller.beginSelection();")
    variants.append(("no-sample-resets-selection", service, "selected P survives no-CMP service"))
    cap = dict(selected)
    cap["ZOffset.h"] = replace(cap["ZOffset.h"],
        "        if (!increment || senseMicrometers_ >= limit)", "        if (!increment)")
    variants.append(("cap-withdraws-clearance", cap, "lowered cap withdrew existing clearance"))
    with TemporaryDirectory(prefix="rfx-task0043-cmp-selection-") as temp:
        build = Path(temp)
        for name, pieces, assertion in variants:
            exe = compile_fixture(build, tests, fw, pieces, name)
            result = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30, cwd=build)
            if assertion is None:
                assert result.returncode == 0, (result.stdout, result.stderr)
                print(result.stdout, end="")
            else:
                assert result.returncode == -signal.SIGABRT, (name, result.returncode, result.stderr)
                assert assertion in result.stderr, (name, result.stderr)
        print("Task0043 installed CMP negative controls: old observation, home/no-sample selection and cap withdrawal rejected PASS")


if __name__ == "__main__":
    main()
