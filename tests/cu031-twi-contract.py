#!/usr/bin/env python3
"""Independent CU-031 protocol oracle; compile the actual firmware source.

The strict oracle is expected to expose baseline failures until a candidate is
approved. Run separately from canonical CI until the known-red baseline has
been reconciled. The sanitizer build is diagnostic, not linked AVR timing proof.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    source = (firmware / "TwiTransfer.cpp").read_text(encoding="utf-8")
    with TemporaryDirectory(prefix="cu031-twi-") as temp:
        build = Path(temp)
        (build / "twi-transfer-firmware.inc").write_text(
            source[source.index("namespace {"):], encoding="utf-8")
        executable = build / "cu031-twi-contract"
        subprocess.run([
            os.environ.get("CXX", "c++"), "-std=c++11", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
            "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-fno-omit-frame-pointer",
            "-no-pie", "-I", str(build), "-I", str(firmware),
            str(tests / "cu031-twi-contract.cpp"), "-o", str(executable),
        ], check=True)
        return subprocess.run([str(executable)], timeout=120).returncode


if __name__ == "__main__":
    raise SystemExit(main())
