"""Task0043: real thermal metadata/writers, supplied DMS chronology.

Reuse the prior thermal fixture and scalar time-window comparator. No
shipping hooks, physical response or changes to independent heater grants.
"""
import os
from pathlib import Path
import runpy
import subprocess
from tempfile import TemporaryDirectory


def replace(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new, 1)


def fragments(tests, fw):
    shared = runpy.run_path(str(tests / "task0043-thermal-cadence.py"))
    files = shared["fragments"](fw)
    thermal = (fw / "TemperatureControl.cpp").read_text()
    targets = shared["section"](thermal, "void TemperatureController::invalidatePidCalibration()", "// A fresh conversion is necessary to complete a wait.")
    targets = replace(targets, "    targetTemperatureC = 0;", "    noteTargetChange(targetTemperatureC, 0);\n    targetTemperatureC = 0;")
    assert targets.count("        targetTemperatureC = target;") == 2
    targets = targets.replace("        targetTemperatureC = target;", "        noteTargetChange(targetTemperatureC, target);\n        targetTemperatureC = target;")
    files["targets.inc"] = targets
    reading = files["reading.inc"]
    reading = replace(reading, "    ControllerReading& reading = controllerReadings[pwmIndex];\n    reading.state = valid", "    ControllerReading& reading = controllerReadings[pwmIndex];\n    beforeThermalPublication(*this);\n    reading.state = valid")
    reading = replace(reading, "    reading.publishedAt = observation.publishedAt;\n    return valid;", "    reading.publishedAt = observation.publishedAt;\n    afterThermalPublication(*this);\n    return valid;")
    files["reading.inc"] = reading
    harness = files.pop("cadence.cpp")
    harness = replace(harness, '#include "reading.inc"', 'static void beforeThermalPublication(TemperatureController&);\nstatic void afterThermalPublication(TemperatureController&);\n#include "reading.inc"')
    harness = replace(harness, "BedTemperatureLimit TemperatureController::bedLimit_{BedTemperatureLimit::DefaultC};\n", "")
    harness = replace(harness, "void TemperatureController::invalidatePidCalibration(){tunedSensorType=tunedPowerLimit=0;}\n", "")
    harness = replace(harness, "static uint32_t clockNow=0,rawAt=0;", "static uint32_t clockNow=0,rawAt=0,conversionDelay=0;")
    harness = replace(harness, "    currentTemperatureC=measured;o->rawKnown=rawKnown;", "    clockNow+=conversionDelay;\n    currentTemperatureC=measured;o->rawKnown=rawKnown;")
    # The unchanged cadence/expiry test runs independently. This test shares
    # its actual metadata and fixture, not another converter or predicate.
    harness = harness[:harness.index("static uint32_t clockMs(")]
    files["thermal-window.cpp"] = harness + '\n#include "task0043-thermal-window.inc"\n'
    fresh = (tests / "task0043-fresh-window.cpp").read_text()
    first = fresh.index("constexpr int cap=30, P=1500, allowance=500;")
    last = fresh.index("void controls() {", first)
    files["thermal-block.inc"] = fresh[first:last].rstrip() + "\n"
    return files


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    with TemporaryDirectory(prefix="rfx-task0043-thermal-window-") as temp:
        build = Path(temp)
        for name, value in fragments(tests, fw).items():
            (build / name).write_text(value)
        exe = build / "thermal-window"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw), "-I", str(tests),
                        str(build / "thermal-window.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
