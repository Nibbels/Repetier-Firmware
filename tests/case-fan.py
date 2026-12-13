#!/usr/bin/env python3
"""Actual X45 owner and temperature-tick call: measured threshold, all modes,
freshness, fault priority and reset. No physical fan/ADC or AVR timing claim.
The removed M3120/M3121 timer-domain oracle remains in Git history.
"""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

tests = Path(__file__).resolve().parent
fw = tests.parent / "Repetier"
fan = (fw / "CaseFan.cpp").read_text()
config = (fw / "Configuration.h").read_text()
thermal = (fw / "TemperatureControl.cpp").read_text()
threshold = re.search(r"^#define CASE_FAN_ON_TEMPERATURE\s+(\d+)", config, re.M)
assert threshold and threshold[1] == "50"
assert "CASE_FAN_OFF_DELAY" not in config
tick = thermal[thermal.index("void Extruder::manageTemperatures()"):thermal.index("} // manageTemperatures")]
call = tick[tick.index("    CaseFan::service();"):].splitlines()[0]
assert tick.count(call) == 1
assert tick.index("}  // for controller") < tick.index(call) < tick.index("HAL::completeThermalWatchdogPass")
assert thermal.count("CaseFan::service();") == 1
assert "CaseFan::" not in (fw / "Extruder.cpp").read_text()
dispatch = (fw / "GCodeCommands.cpp").read_text()
assert not re.search(r"\bcase\s+312[01]\s*:", dispatch)
assert "case 3:" not in (fw / "GCodeThermal.cpp").read_text().split("void setAccessoryFet(", 1)[1].split("void setMainsOutput(", 1)[0]
with TemporaryDirectory(prefix="rfx-x45-") as temp:
    build = Path(temp)
    (build / "case-fan-firmware.inc").write_text(
        threshold[0] + "\n" + fan[fan.index("namespace CaseFan {"):fan.rindex("#endif")] +
        "\nvoid replayTemperatureTick() {\n" + call + "\n}\n")
    for count in (1, 2):
        exe = build / f"case-fan-{count}"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                        "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                        "-fno-sanitize-recover=all", f"-DNUM_EXTRUDER={count}",
                        "-I", str(fw), "-I", str(build), str(tests / "case-fan.cpp"),
                        "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=15)
