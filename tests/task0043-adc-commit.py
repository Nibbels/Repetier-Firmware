"""Actual driver-call cuts against the installed fresh SenseOffset owner.

The shared actual-source harness retains six physical driver/return cut sites,
four interruption owners, all trigger modes, sequence/clock wrap and 8/1-slot
diagnostic storage controls. The generated cached-service comparator is
retained in immutable history; see research/task0043/retired-overlays.md.
"""
from pathlib import Path
import runpy


if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).with_name("task0043-fresh-runtime.py")))["main"](adc_cuts=True)
