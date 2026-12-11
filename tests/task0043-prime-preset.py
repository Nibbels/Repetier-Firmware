"""Task0043 scalar preset: actual gauge/collector, no shipping policy."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    gauge = (firmware / "StrainGauge.cpp").read_text(encoding="utf-8")
    with TemporaryDirectory(prefix="rfx-task0043-preset-") as directory:
        build = Path(directory)
        (build / "strain-gauge-firmware.inc").write_text(gauge[gauge.index("namespace {"):], encoding="utf-8")
        exe = build / "preset"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build), "-I", str(firmware), str(tests / "task0043-prime-preset.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], cwd=build, check=True, timeout=30)


if __name__ == "__main__":
    main()
