"""Task0043: at most one successful recognition per explicit selection epoch.

Reuse the prior single-P and writer-fence candidates, not a second controller.
Boundaries and physical exit admission are supplied; no host job-ID decision.
"""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def once_per_epoch(header, replace):
    header = replace(header, "Idle, Collecting, Prepared, Revoked", "Idle, Collecting, Prepared, Revoked, Applied")
    header = replace(header, "        revokePresetLocked();\n        thresholdDigits_ = inheritDefault;",
                     "        if (preset_ == PresetPhase::Applied) preset_ = PresetPhase::Idle;\n"
                     "        else revokePresetLocked();\n        thresholdDigits_ = inheritDefault;")
    header = replace(header, "        const bool apply = exitAdmitted && preset_ == PresetPhase::Prepared",
                     "        if (preset_ == PresetPhase::Applied) return false;\n"
                     "        const bool apply = exitAdmitted && preset_ == PresetPhase::Prepared")
    header = replace(header, "        preset_ = PresetPhase::Idle;\n        if (apply)",
                     "        preset_ = apply ? PresetPhase::Applied : PresetPhase::Idle;\n        if (apply)")
    return replace(header, "        if (preset_ != PresetPhase::Idle) preset_ = PresetPhase::Revoked;",
                   "        if (preset_ == PresetPhase::Collecting || preset_ == PresetPhase::Prepared)\n"
                   "            preset_ = PresetPhase::Revoked;")


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    shared = runpy.run_path(str(tests / "task0043-preset-writers.py"))
    standard = runpy.run_path(str(tests / "task0043-standard-selection.py"))
    original = standard["single_threshold_header"]((fw / "SenseOffsetControl.h").read_text(), shared)
    candidate = once_per_epoch(original, shared["replace"])
    with TemporaryDirectory(prefix="rfx-task0043-selection-epoch-") as temp:
        build = Path(temp)
        for name, header in (("prior", original), ("once", candidate)):
            (build / "SenseOffsetControl.h").write_text(header, encoding="utf-8")
            exe = build / name
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw),
                            str(tests / "task0043-selection-epoch.cpp"), "-o", str(exe)], check=True)
            subprocess.run([str(exe), name], check=True, timeout=30)


if __name__ == "__main__":
    main()
