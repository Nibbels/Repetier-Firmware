"""Task0043: retained actual gain and test-only fresh force blocks.

Host diagnostic only. The supplied force, context and publication times are
synthetic. Historical cached visits are an explicit supplied counterexample;
no shipping control, ADC driver, or motion/actuator is replaced.
"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    with TemporaryDirectory(prefix="rfx-task0043-fresh-window-") as directory:
        exe = Path(directory) / "fresh-window"
        subprocess.run([
            os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
            "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
            "-fno-sanitize-recover=all", "-I", str(tests.parent / "Repetier"),
            str(tests / "task0043-fresh-window.cpp"), "-o", str(exe),
        ], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
