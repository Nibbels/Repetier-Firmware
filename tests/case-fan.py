"""Replay case fan requests against the firmware's 32-bit uptime clock."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    # Record the maintained consumer inventory on the exact CI checkout.
    # No git metadata is required for a standalone source-snapshot replay.
    root = tests.parent
    if (root / ".git").exists():
        subprocess.run(["git", "grep", "-n", "-w",
                        "-e", "CaseFan", "-e", "requestOff", "-e", "offDelay",
                        "-e", "CASE_FAN_OFF_DELAY", "-e", "CASE_FAN_ON_TEMPERATURE",
                        "--", "Repetier", "tests", "tools"], cwd=root, check=True)
    fan = (firmware / "CaseFan.cpp").read_text(encoding="utf-8")
    commands = (firmware / "GCodeThermal.cpp").read_text(encoding="utf-8")
    thermal = (firmware / "TemperatureControl.cpp").read_text(encoding="utf-8")
    fan = fan[fan.index("namespace CaseFan {"):fan.rindex("#endif")]
    command_start = commands.index("void turnOnCaseFan()")
    command_end = commands.index("#endif", command_start)
    # Execute the real thermal caller branches against the real CaseFan owner.
    # Only the surrounding controller/ADC state is supplied by the fixture.
    def thermal_fan_branch(after):
        start = thermal.index("#if (MOTHERBOARD == DEVICE_TYPE_RF2000", thermal.index(after))
        start = thermal.index("\n", start) + 1
        return thermal[start:thermal.index("#endif", start)]
    thermal_calls = ("\nvoid replayThermalFaultFan() {\n"
                     + thermal_fan_branch("    if(Printer::isAnyTempsensorDefect()) {") + "}\n"
                     + "void replayAutotuneFan(bool bed) {\n"
                     + thermal_fan_branch("    relayObservation.begin(") + "}\n")
    with TemporaryDirectory(prefix="rfx-case-fan-") as temp:
        build = Path(temp)
        (build / "case-fan-firmware.inc").write_text(fan + commands[command_start:command_end] + thermal_calls, encoding="utf-8")
        for tools in (1, 2):
            executable = build / "case-fan"
            subprocess.run([
                os.environ.get("CXX", "c++"), "-std=c++11", "-Wall", "-Wextra", "-Werror", "-O2",
                f"-DNUM_EXTRUDER={tools}", "-I", str(firmware), "-I", str(build),
                str(tests / "case-fan.cpp"), "-o", str(executable),
            ], check=True)
            subprocess.run([str(executable)], check=True, timeout=10)
            print(f"Case fan manual mode, thermal/autotune callers, lifecycle and timers passed ({tools} tool(s))", flush=True)


if __name__ == "__main__":
    main()
