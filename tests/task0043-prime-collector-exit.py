"""Join actual StartLine/StrainGauge/PrimeReference/PrimePreset in one replay.

The simulated bus and admitted rate/aperture schedule are explicit premises;
this is not a physical or linked motion/clock experiment.
"""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def fragments(tests, fw):
    shared = runpy.run_path(str(tests / "task0043-prime-producer-exit.py"))
    replace = shared["replace"]
    prime = shared["instrument"]((fw / "StartLine.cpp").read_text(encoding="utf-8"))
    anchor = "    const bool settled = Commands::waitForMotion(Commands::MotionWait::QueueAndZ, Commands::PauseWait::Resume);"
    prime = replace(prime, anchor, anchor + "\n    prepareRecognition(settled);\n    lateRecognitionEvent();")
    fixture = (tests / "task0043-prime-producer-exit.cpp").read_text(encoding="utf-8")
    fixture = fixture[:fixture.index("// Proposed minimal sticky producer witness.")]
    fixture = replace(fixture, "bool recognition, ready;", "bool recognition;")
    fixture = replace(fixture, "GCode(bool enable,bool valid):recognition(enable),ready(valid){}", "explicit GCode(bool enable):recognition(enable){}")
    fixture = replace(fixture, "namespace Commands {", "static void observeDuringPrime();\nnamespace Commands {")
    fixture = replace(fixture, "assert(Printer::printJob.beginStop());}\n}", "assert(Printer::printJob.beginStop());observeDuringPrime();}\n}")
    device = (tests / "strain-gauge-device.h").read_text(encoding="utf-8")
    device = replace(device, "struct InterruptProtectedBlock { ~InterruptProtectedBlock() {} };\n", "")
    gauge = (fw / "StrainGauge.cpp").read_text(encoding="utf-8")
    return {"prime.inc": prime, "gauge-device.inc": device,
            "e-position.inc": shared["e_position_fragment"](fw),
            "strain-gauge-firmware.inc": gauge[gauge.index("namespace {"):],
            "collector.cpp": fixture + '#include "task0043-prime-collector-exit.inc"\n'}


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    with TemporaryDirectory(prefix="rfx-task0043-collector-exit-") as temp:
        build = Path(temp)
        for name, content in fragments(tests, fw).items():
            (build / name).write_text(content, encoding="utf-8")
        for tools in (1, 2):
            exe = build / f"collector-{tools}"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw), "-I", str(tests), f"-DNUM_EXTRUDER={tools}", str(build / "collector.cpp"), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], cwd=build, check=True, timeout=30)


if __name__ == "__main__":
    main()
