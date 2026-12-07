"""Task0043 finite signed accounting and post-add envelope counterexamples."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def main():
    tests = Path(__file__).resolve().parent
    research = tests.parent / "research" / "task0043"
    with TemporaryDirectory(prefix="rfx-task0043-demand-observation-") as directory:
        exe = Path(directory) / "demand-cases"
        subprocess.run([
            os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
            "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
            "-fno-sanitize-recover=all", "-I", str(research),
            str(tests / "task0043-demand-observation.cpp"), "-o", str(exe),
        ], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)


if __name__ == "__main__":
    main()
