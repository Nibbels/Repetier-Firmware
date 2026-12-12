#!/usr/bin/env python3
"""Local Task0044 experiments. Run without -O. No downloads, writes only in tmp."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

if not __debug__:
    raise SystemExit("Assertions required")
flags = ["-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
         "-fsanitize=undefined,float-cast-overflow", "-fno-sanitize-recover=all",
         "-I", ROOT / "Repetier"]
with tempfile.TemporaryDirectory() as tmp:
    # Exercise the unchanged FastRoot98 on the host. Near-flash
    # access and actual AVR instructions are probed separately.
    shim = Path(tmp) / "avr"
    shim.mkdir()
    (shim / "pgmspace.h").write_text("#define PROGMEM\n#define pgm_read_word(p) (*(p))\n")
    for name in ("slope", "check", "brake", "energy", "combined", "cells", "refill", "handover"):
        exe = Path(tmp) / name
        extra = ["-I", tmp] if name == "slope" else []
        subprocess.run([os.environ.get("CXX", "c++"), *flags, *extra,
                        HERE / (name + ".cpp"), "-o", exe], check=True)
        subprocess.run([exe], check=True)
    subprocess.run([sys.executable, HERE / "budget.py"], check=True)
    subprocess.run([sys.executable, HERE / "scales.py"], check=True)
    subprocess.run([sys.executable, HERE / "jolt.py"], check=True)
    subprocess.run([sys.executable, HERE / "pair.py"], check=True, cwd=ROOT)
    subprocess.run([sys.executable, HERE / "prepared.py", Path(tmp)/"slope"], check=True)
