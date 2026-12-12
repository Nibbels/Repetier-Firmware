#!/usr/bin/env python3
"""Exercise the fixed supply schedules and mixed-path matrix in the host phase."""
from pathlib import Path
import subprocess
import sys

suite = Path(__file__).resolve().parents[1] / "research/task0044-lookahead"
for scenario in ("refill_replay.py", "mixed_refill.py"):
    subprocess.run([sys.executable, "-B", suite / scenario], check=True)
