#!/usr/bin/env python3
"""Pressure regression for rounded XY chords, exact diagonals and a 50 mm arc."""
import math
from pathlib import Path
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"research/task0044-lookahead"))
import trace_replay


# Only upper bounds for this unpaced host fixture. The high baselines at
# L28..31 and L40 are open quality findings, not acceptable physical limits.
DIAGONAL_REVERSE = {0: 0, 20: 24, 24: 11, 25: 25, 26: 33, 27: 33,
                    28: 778, 29: 775, 30: 775, 31: 783, 32: 34, 40: 787}


def series(_):
    # Equal X/Y commands give perfectly correlated step rounding. A 3:4
    # line or arc cannot represent this repeated change of pressure lead.
    for level in DIAGONAL_REVERSE:
        points = []
        for i in range(1, 1001):
            xy = 10 + (.05 * i) / math.sqrt(2)
            points.append(f"{xy} {xy} {.002*i} 3600")
        yield f"45060 1000 0 {level} 10 10 0 " + " ".join(points) + "\n"

    for path in (34, 56):
        for feed in (20, 60, 100):
            for level in (0, 20, 32):
                points = [(10+.03*i, 10+.04*i, .002*i, feed*60) if path == 34 else
                          (10+50*math.sin(.001*i), 10+50*(1-math.cos(.001*i)), .002*i, feed*60)
                          for i in range(1, 1001)]
                yield f"{path*1000+feed} 1000 0 {level} 10 10 0 "+' '.join(
                    ' '.join(map(str,row)) for row in points)+'\n'


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    result = trace_replay.replay((), unpaced=series(()))
    cases = set()
    for line in result.splitlines():
        if not line.startswith("lt"):
            continue
        tag, _, count, _, carry, label, *data = line.split()
        row = dict(zip(data[::2], map(int, data[1::2])))
        path, feed = divmod(int(tag[2:]), 1000)
        level = int(label[1:])
        cases.add((path, feed, level))
        assert count == "1000" and carry == "0.00"
        assert not row["omitted"] and row["zeroE"] == 488
        assert row["E"] == row["forward"]-row["reverse"] == 512
        assert row["rest"] == 1
        if path == 45:
            assert row["reverse"] <= DIAGONAL_REVERSE[level]
            print(line)
            continue
        if level == 0:
            assert not row["reverse"]
            if feed == 60:
                assert row["grid"] >= (850 if path == 34 else 750)
        if level == 20:
            # Previously 234 reverse pulses on the 3:4 stroke at 60 mm/s
            # with unrestricted grid joins, despite correct net travel.
            assert row["reverse"] <= (2 if path == 34 else 12)
        print(line)
    assert cases == {(45, 60, l) for l in DIAGONAL_REVERSE} | {(p, f, l) for p in (34, 56) for f in (20, 60, 100) for l in (0, 20, 32)}
