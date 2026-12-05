#!/usr/bin/env python3
"""Exercise the actual foreground panel-jog owner and coordinate ledgers."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
firmware = root / "Repetier"
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    for source, output in (("PanelMotion.cpp", "panel-owner.inc"), ("ZMotion.cpp", "z-owner.inc")):
        (work / output).write_text((firmware/source).read_text().replace('#include "Repetier.h"', '', 1))
    exe = work / "panel-jog"
    for board in (1000, 2000, 2002):
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                        f"-DMOTHERBOARD={board}", "-I", str(firmware), "-I", str(work),
                        str(root / "tests/panel-jog.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)
