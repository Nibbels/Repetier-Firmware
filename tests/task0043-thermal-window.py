"""Task0043: real thermal writers with supplied DMS/E chronology.

Reuse the thermal fixture, scalar time-window comparator and bounded
demand arithmetic. No shipping hooks, physical response/settlement proof
or changes to independent heater grants.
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
    # Reuse the existing arithmetic comparison verbatim. Its independent
    # 480-case controls remain in the motion replay; do not print them again.
    demand = (tests / "task0043-demand-bound.inc").read_text()
    files["thermal-demand-bound.inc"] = demand[:demand.index("static void demandBoundControls()")].rstrip() + "\n"
    return files


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / "Repetier"
    with TemporaryDirectory(prefix="rfx-task0043-thermal-window-") as temp:
        build = Path(temp)
        files = fragments(tests, fw)
        files["task0043-thermal-window.inc"] = (tests / "task0043-thermal-window.inc").read_text()
        for name, value in files.items():
            (build / name).write_text(value)
        exe = build / "thermal-window"
        compile_command = [os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                           "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(fw), "-I", str(tests),
                           str(build / "thermal-window.cpp"), "-o", str(exe)]
        subprocess.run(compile_command, check=True)
        subprocess.run([str(exe)], check=True, timeout=30)
        # These deliberately broken bindings must fail the independent
        # ledger/schedule assertions. Keep each change isolated in scratch;
        # never mutate the original arithmetic or fixture source on disk.
        mutations = (
            ("completed-count", "task0043-thermal-window.inc",
             "bound.clear(); // retire every completed block", "/* stale count */ // retire every completed block"),
            ("gap-count", "task0043-thermal-window.inc",
             "policy.revoke();bound.clear(); // restart attribution", "policy.revoke(); // restart attribution"),
            ("late-veto", "task0043-thermal-window.inc",
             "if(!dirty&&!Printer::printJob.emergencyLocked()&&!leaseFault&& // final demand/thermal publication",
             "if(!Printer::printJob.emergencyLocked()&&!leaseFault&& // final demand/thermal publication"),
            ("old-debt-only", "thermal-demand-bound.inc",
             "return count_&&int64_t(bitOnly?1:count_)>debt;", "return int64_t(bitOnly?1:count_)>debt;"),
        )
        for label, name, old, new in mutations:
            (build / name).write_text(replace(files[name], old, new))
            subprocess.run(compile_command, check=True)
            failed = subprocess.run([str(exe)], cwd=build, capture_output=True, text=True, timeout=30)
            assert failed.returncode != 0 and "Assertion" in failed.stderr, (label, failed.returncode, failed.stderr)
            (build / name).write_text(files[name])
        print(f"Task0043 thermal demand mutations: {len(mutations)} compiled reset/retirement/late-veto/old-debt mutants rejected PASS", flush=True)


if __name__ == "__main__":
    main()

