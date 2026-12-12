#!/usr/bin/env python3
"""Regression for a straight 50 mm stroke with 1000 fractional E commands."""
from pathlib import Path
import subprocess
import sys

probe = Path(__file__).resolve().parents[1]/"research/task0044-lookahead/trace_replay.py"
if not __debug__:
    raise SystemExit("Assertions required")
rows = subprocess.check_output([sys.executable, "-B", probe], text=True, timeout=120)
rates = set()
ticks = set()
for line in rows.splitlines():
    if not line.startswith("lt0 "):
        continue
    _, g1, count, carry, start, level, *data = line.split()
    assert (g1, count, carry, start) == ("G1", "1000", "carry", "0.00")
    row = dict(zip(data[::2], map(int, data[1::2])))
    advance = int(level[1:])
    assert advance not in rates
    rates.add(advance)
    assert row["E"] == row["forward"]-row["reverse"] == 512
    assert row["zeroE"] == 488 and row["omitted"] == 0
    assert row["packed"]+row["grid"] == 999 and row["pair"] == 0
    assert row["rest"] == 1 and bool(row["peakLead"]) == bool(advance)
    # A monotone run can release the peak once. Reject repetitive
    # pressure reversals even if net extrusion happens to be correct.
    assert row["reverse"] <= row["peakLead"]
    if advance == 20:
        # 40 slots reach the 60 mm/s ceiling. L20 at E2.4 mm/s with
        # 256 steps/mm gives floor(.020 * 2.4 * 256) = 12.
        assert row["changes"] == 2*row["peakLead"] == 24
    ticks.add(row["ticks"])
assert rates == {0, 20, *range(24, 33), 35, 40}
assert len(ticks) == 1 and min(ticks) > 0
print(f"Advance straight run PASS, {len(rates)} settings, {min(ticks)} ideal ticks each")
