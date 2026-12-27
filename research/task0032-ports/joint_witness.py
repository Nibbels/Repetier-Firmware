"""Check both historical loss traces and their immediate timing boundaries.

The AVR observer supplies read times. Derive the missing ID, status and
shift-register hold independently from the service delay and wire cadence.
Only for the two specified single-loss, gap-free packet prefixes.
"""
from collections import Counter
import copy
import json
from pathlib import Path
import sys

# First completion at d=0, critical UDR index, first late start, age at
# that start, first foreground boundary allowed and exclusive stop limit.
CASES = {
    "N106": (11149641, 11, 444, 1353, 11161300, 11167300),
    "N169": (17280617, 0, 283, 1339, 17284000, 17288000),
}


def load(path):
    result = {}
    for line in Path(path).read_text().splitlines():
        if line.startswith("WITNESS "):
            _, token, row = line.split(maxsplit=2)
            d = int(token)
            assert d not in result, ("duplicate", d)
            result[d] = json.loads(row)
    return result


def check_row(name, d, row):
    start, j, begin, age0, stop, limit = CASES[name]
    first = start + d
    assert row["first"] == first and stop <= row["now"] < limit
    reads = row["reads"]
    assert j + 4 <= len(reads) <= 22
    assert reads[j][0] == j
    age = reads[j][1] - (first + 640*j)
    # From the first missed early admission to one tick past the strict
    # deadline, all these arrivals share the same critical read clock.
    end = begin + age0 - 1280
    if begin <= d <= end + 1:
        assert age == age0 - (d - begin)
    else:
        assert age < 1280
    # At equal times hardware commits the new start before UDR completion.
    overrun = age >= 1304
    dropped = [[first + 640*(j+2) + 24, j+2]] if overrun else []
    # Check the final ID as well. A truncated prefix can hide a correct
    # looking loss transition. N106 has one more completed read for
    # delays through 107, inclusive of the final foreground boundary.
    expected = (18 + int(d < 108)) if name == "N106" else 5
    assert len(reads) + len(dropped) == expected
    assert row["lost"] == dropped
    assert row["hold"] == min(24, max(0, age - 1280))
    assert row["firmware"] == (8 if overrun else 0)
    previous = first - 1
    for pos, (idx, stamp, status) in enumerate(reads):
        assert idx == pos + int(overrun and pos >= j+2) and idx < 22
        assert status == (8 if overrun and idx == j+3 else 0)
        assert previous < stamp <= row["now"]
        previous = stamp
        delta = stamp - (first + 640*idx)
        assert 33 <= delta and (idx == j or delta < 1280)
    if name == "N106" and d == 447:
        assert [11156400, 11157613, -680, [["Z", 1, 611], ["Z", 0, 695]]] in row["marks"]
        assert [21, 11157615, 11157760] in row["spans"]
        assert [22, 11157927, 11158191] in row["spans"]
        assert [23, 11158192, 11158272] in row["spans"]
        assert reads[13] == [14, 11159192, 8]
    if name == "N169" and d == 283:
        assert [22, 17281389, 17281722] in row["spans"]
        assert [21, 17281888, 17282033] in row["spans"]
        assert reads[2] == [3, 17282953, 8]
    return "lost" if overrun else "held" if age > 1280 else "tie" if age == 1280 else "early"


def check(name, rows):
    assert set(rows) == set(range(640))
    counts = Counter(check_row(name, d, row) for d, row in rows.items())
    lost = 50 if name == "N106" else 36
    assert counts == dict(lost=lost, held=23, tie=1, early=640-24-lost)
    return dict(counts)


def controls(name, rows):
    _, j, begin, *_ = CASES[name]
    for change in ("delay", "missing", "tail", "status", "id", "lost", "firmware", "hold", "clock"):
        trial = rows.copy()
        row = trial[begin] = copy.deepcopy(rows[begin])
        reads = row["reads"]
        if change == "delay":
            del trial[639]
        elif change == "missing":
            del reads[j+1]
        elif change == "tail":
            reads.pop()
        elif change == "status":
            reads[j+2][2] = 0
        elif change == "id":
            reads[j+2][0] -= 1
        elif change == "lost":
            row["lost"].clear()
        elif change == "firmware":
            row["firmware"] = 0
        elif change == "hold":
            row["hold"] -= 1
        else:
            reads[j][1] += 1
        try:
            check(name, trial)
        except AssertionError:
            continue
        raise AssertionError(("accepted changed observation", name, change))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3 or sys.argv[1] not in CASES:
        raise SystemExit("Supply N106 or N169 and a complete WITNESS log")
    case = sys.argv[1]
    data = load(sys.argv[2])
    counts = check(case, data)
    controls(case, data)
    print("EXPECTED LOSS", case, counts, "negativeControls=9 releaseProof=False")
