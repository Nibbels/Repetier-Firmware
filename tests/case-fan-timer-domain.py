#!/usr/bin/env python3
"""Actual-source M3121 timer-domain replay with an independent uint64 clock."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "Repetier"


def main():
    fan = (FW / "CaseFan.cpp").read_text()
    commands = (FW / "GCodeThermal.cpp").read_text()
    config = (FW / "Configuration.h").read_text()
    defaults = [line for line in config.splitlines() if line.startswith(
        ("#define CASE_FAN_ON_TEMPERATURE ", "#define CASE_FAN_OFF_DELAY "))]
    assert len(defaults) == 2
    handlers = commands[commands.index("void turnOnCaseFan()"):commands.index(
        "#endif", commands.index("void turnOnCaseFan()"))]
    with TemporaryDirectory(prefix="rfx-case-fan-domain-") as temp:
        build = Path(temp)
        (build / "case-fan-domain.inc").write_text("\n".join(defaults) + "\n" +
            fan[fan.index("namespace CaseFan {"):fan.rindex("#endif")] + handlers)
        for count in (1, 2):
            exe = build / f"replay-{count}"
            subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                            "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                            "-fno-sanitize-recover=all", f"-DNUM_EXTRUDER={count}",
                            "-I", str(FW), "-I", str(build),
                            str(Path(__file__).with_suffix(".cpp")), "-o", str(exe)], check=True)
            subprocess.run([str(exe)], check=True, timeout=15)


if __name__ == "__main__":
    main()
