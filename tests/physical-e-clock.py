#!/usr/bin/env python3
"""Research-only physical E clock, no production pulse owner yet."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
root=Path(__file__).resolve().parents[1]
with TemporaryDirectory() as d:
    exe=Path(d)/"physical-e-clock"
    subprocess.run([os.environ.get("CXX","c++"),"-std=c++11","-O2","-Wall","-Wextra","-Werror",
        "-fsanitize=undefined","-fno-sanitize-recover=all",
        str(root/"tools/task0032/physical-e-clock-replay.cpp"),"-o",str(exe)],check=True)
    subprocess.run([str(exe)],check=True,timeout=20)
