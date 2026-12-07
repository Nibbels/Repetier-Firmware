#!/usr/bin/env python3
"""Check that the retired symbolic LCD aliases have no maintained consumers.

The normal glyph bitmaps are NOT retired: M117 can address their raw byte
codes. The serial, status-width and boot-eye replays cover that contract.
"""
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[1]
aliases = ("cUP", "cDEG", "cSEL", "cUNSEL", "cTEMP", "cFOLD", "bFOLD", "cARROW")
paths = ["Repetier", "tests", "tools", ".github", "flash_arduino.sh",
         ":(exclude)tests/cu058-lcd-symbol-inventory.py"]
args = ["git", "-C", str(root)]
tracked = subprocess.check_output(args + ["ls-files", "-z", "--", *paths])
result = subprocess.run(
    args + ["grep", "--no-color", "-n", "-w",
            *[arg for alias in aliases for arg in ("-e", alias)], "--", *paths],
    text=True, capture_output=True, check=False)
if result.returncode != 1:
    raise AssertionError(f"Retired LCD aliases still found or git grep failed:\n"
                         f"{result.stdout}{result.stderr}")
print(f"CU-058: {len(aliases)} retired aliases, no token references across "
      f"{tracked.count(bytes([0]))} tracked maintained files PASS")
