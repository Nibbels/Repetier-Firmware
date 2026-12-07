"""Task0043 research-only host replay, using the actual gauge and batch evaluator."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    gauge = (firmware / "StrainGauge.cpp").read_text(encoding="utf-8")
    with TemporaryDirectory(prefix="rfx-task0043-") as directory:
        build = Path(directory)
        (build / "strain-gauge-firmware.inc").write_text(
            gauge[gauge.index("namespace {"):], encoding="utf-8",
        )
        executable = build / "task0043-prime-reference"
        subprocess.run([
            os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
            "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
            "-fno-sanitize-recover=all", "-I", str(build), "-I", str(firmware),
            str(tests / "task0043-prime-reference.cpp"), "-o", str(executable),
        ], check=True)
        subprocess.run([str(executable)], check=True, timeout=30)


if __name__ == "__main__":
    main()
