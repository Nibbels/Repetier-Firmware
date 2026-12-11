"""Task0043 actual AvrClock arithmetic under directed register chronology.

This tests the clock's conditional arithmetic, not Timer0 IRQ service
latency. The register model prescribes hardware ticks and acknowledgments.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    source = (tests.parent / "Repetier" / "AvrClock.cpp").read_text(encoding="utf-8")
    first = source.index("namespace {\n// Timer0 /64:")
    last = source.index("void delay(unsigned long milliseconds)", first)
    with TemporaryDirectory(prefix="rfx-task0043-clock-") as temp:
        build = Path(temp)
        (build / "clock-firmware.inc").write_text(source[first:last], encoding="utf-8")
        exe = build / "clock"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        "-fsanitize=undefined", "-fno-sanitize-recover=all", "-I", str(build),
                        str(tests / "task0043-clock-enclosure.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
