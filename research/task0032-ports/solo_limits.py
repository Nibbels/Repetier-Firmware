"""Isolated geometry, planner and period probes on X44 #2992, #3000 or #1436.
Supply checkout and application archive. For native #1436 add Arduino
#3000 for the two interpreter headers. Requires readelf and Python 3.11+.
No serial I/O, timer scheduling, real motion or hardware acceptance.
"""

import math
import sys
import hashlib
import json
import struct
import subprocess
import runpy
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import patch

if not __debug__ or len(sys.argv) not in (3, 4):
    raise SystemExit(__doc__)
sys.dont_write_bytecode = True
root, archive, *sketch = map(lambda s: Path(s).resolve(), sys.argv[1:])
board = "RF2000-X44"
baseline = "357988099d0d52480b8ea785bb44b8549069eb46"
sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
if sha == baseline:
    assert not sketch
    digest = "12c017339219d0682102cfa3cb3b3b8d0138366c6fbb161957244952fe1542a1"
else:
    from solo_pair_audit_watchdog_3000 import ARDUINO, NATIVE, BUILD
    assert sha == BUILD
    digest = NATIVE if sketch else ARDUINO
    if sketch:
        assert hashlib.sha256(sketch[0].read_bytes()).hexdigest() == ARDUINO
assert hashlib.sha256(archive.read_bytes()).hexdigest() == digest
assert not subprocess.check_output(
    ["git", "status", "--porcelain", "--", "Repetier", "research", "tools"], cwd=root
)
tools = root / "tools/task0032"
sys.path.insert(0, str(tools))
tm = runpy.run_path(str(tools / "tool-motion-linked.py"))
el = tm["module"]("tool_motion_energy", tools / "current-direct-energy-linked.py")
from foreground_fixture import prepare_image, ui_layout
from advance_chain_linked import prepare_chain
import planner_foreground as snap
import printline_layout as pl

with tempfile.TemporaryDirectory() as d, zipfile.ZipFile(archive) as z:
    summary = json.loads(z.read("summary.json"))
    assert not summary["failures"] and summary["sha"] == sha
    for name in ("build/sketch/ExtrusionCompensation.h", "build/sketch/PreparedDirectProfile.h"):
        if not sketch:
            z.extract(board + "/" + name, d)
        else:
            deps = json.loads(z.read(board + "/native-input-audit.json"))["dependencies"]
            with zipfile.ZipFile(sketch[0]) as a:
                header = Path(a.extract(board + "/" + name, d))
            line, data = header.read_bytes().split(b"\n", 1)
            assert line.startswith(b"#line 1 ") and data == (root / "Repetier" / header.name).read_bytes()
            hashes = [h for path, h in deps.items() if path.endswith("/Repetier/" + header.name)]
            assert hashes == [hashlib.sha256(data).hexdigest()]
    p = Path(z.extract(board + "/build/Repetier.ino.elf", d))
    assert hashlib.sha256(p.read_bytes()).hexdigest() == summary["targets"][board]["elf_sha256"]
    el.original_layout(p, {**tm["LAYOUT"], "UIDisplay": ui_layout(board)})
    with patch.object(el.sl.lt, "BOARDS", (board,)):
        mod = el.load_interpreter(Path(d))
    img = prepare_image(mod, mod.Image(archive, board))


def f(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def adjacent(x, n):
    raw = struct.unpack("<I", struct.pack("<f", x))[0]
    return struct.unpack("<f", struct.pack("<I", raw + n))[0]


geometry = tm["symbol"](img, "PrintLine::setSegmentGeometry(")
planner = tm["symbol"](img, "MotionPlanner::prepareCheckedMove(")
period = tm["symbol"](img, "queuedEnergyPeriod(")
F = 16000000


def setup(xy, e):
    """Assume approved mode and densities. Use the linked derived parameters."""
    c, _ = tm["fresh"](mod, img, snap, prepare_chain)
    assert snap.floats(c, "Printer::axisStepsPerMM_", 4) == [f(152.38), f(152.38), 1280, 280]
    for a in range(2):
        snap.fput(c, "Printer::axisStepsPerMM_", 4.761875 * xy, a)
    tm["fput"](c, tm["selected"](c) + 9, 8.75 * e)
    snap.run_call(c, "Printer::updateDerivedParameter()")
    snap.run_call(c, "Extruder::applyCurrentSettings()")
    assert snap.floats(c, "Printer::axisStepsPerMM_", 4) == [f(4.761875 * xy)] * 2 + [
        1280,
        8.75 * e,
    ]
    assert c.symget("Printer::extrusionOutput", 4, 5) == 1152 // e
    assert snap.floats(c, "Printer::maxFeedrate_", 4) == [150, 150, 9, f(250000 / 10080)]
    assert not c.edges
    return c


def axis_ticks(n, inv, cap):
    return int(f(f(f(n * inv) * f(F / n)) / cap))


# Corresponding exhaustive mantissa checks in solo_ranges.cpp.
AXIS_INTERVALS = {
    "X16": {1400},
    "X32": {700},
    "X64": {350},
    "Y16": {1400},
    "Y32": {700},
    "Y64": {350},
    "Z16": {1388},
    "E16": {4607, 4608},
    "E32": {2303, 2304},
    "E64": {1151, 1152},
}


def query(c, axis, n, feed, depth=24):
    """Isolate real linked geometry + preparation. Input F is already in mm/s."""
    inv = snap.fget(c, "Printer::axisMMPerSteps_", axis)
    dist = f(n * inv)
    move = img.addr("PrintLine::queue")
    assert img.sizes["PrintLine::queue"] == pl.QUEUE_SIZE
    c.mem[move : move + pl.SLOT_SIZE] = bytes(pl.SLOT_SIZE)
    c.put(move + 3, 17 << axis)
    c.put(move + 4 + 4 * axis, n, 4)
    dis = 0x2000
    assert img.addr("__bss_end") < dis
    c.mem[dis : dis + 16] = bytes(16)
    tm["fput"](c, dis + 4 * axis, dist)
    c.setpair(24, move)
    c.setpair(22, dis)
    c.r[20] = int(depth >= 10)
    snap.run_call(c, geometry)
    assert c.get(move + pl.REMAINING, 4) == n and c.get(move + 2) == axis
    # No axis override. Null E/draft pointers retain pure-axis integer geometry.
    c.r[8:18] = bytes(10)
    c.setpair(24, move)
    c.setpair(22, dis)
    c.r[18:22] = struct.pack("<f", feed)
    c.r[16] = depth
    c.r[14] = 1
    snap.run_call(c, planner)
    assert not c.edges and c.minsp > dis + 16
    if not (math.isfinite(feed) and feed > 0):
        assert not c.r[24]
        return None
    assert c.r[24], (axis, n, feed)
    return c.get(move + pl.V_MAX, 2)


def plateau(c, rate):
    c.setpair(24, 2 * rate)
    snap.run_call(c, period)
    ticks = tm["result32"](c)
    assert ticks == (F + rate - 1) // rate
    return ticks


report = {}
for m in (16, 32, 64):
    c = setup(m, m)
    for a in range(4):
        if a == 2 and m != 32:
            continue
        axis = "XYZE"[a]
        s = snap.fget(c, "Printer::axisStepsPerMM_", a)
        inv = snap.fget(c, "Printer::axisMMPerSteps_", a)
        cap = snap.fget(c, "Printer::maxFeedrate_", a)
        assert inv == f(1 / s)
        key = axis + str(16 if a == 2 else m)
        counts = AXIS_INTERVALS[key]
        expected = {F // max(512, t) for t in counts}
        observed = set()
        observed_limits = set()
        for n in (1, 7, 30, 31, 64, 127, 128, 255, 256, 10001):
            rate = query(c, a, n, 1000.0)
            assert rate == F // max(512, axis_ticks(n, inv, cap)), (axis, m, n, rate)
            observed.add(rate)
            observed_limits.add(axis_ticks(n, inv, cap))
            for feed in (adjacent(inv, -1), inv, adjacent(inv, 1), 2**-149):
                assert query(c, a, n, feed) == 1
        assert observed == expected and observed_limits == counts
        for bad in (0.0, -1.0, math.nan, math.inf, -math.inf):
            assert query(c, a, 128, bad) is None
        values = sorted((r, plateau(c, r)) for r in observed)
        reduced = sorted((r // 20, plateau(c, r // 20)) for r in observed) if a < 2 else []
        report[key] = (s, counts, values, reduced)
        print(axis, m if a != 2 else 16, report[key], flush=True)

# All 9 independent mode choices at fixed prepared/calibrated ratios.
# 98 and 150 are post-M220 requests. These probes are pure X or pure E.
for xy in (16, 32, 64):
    for e in (16, 32, 64):
        c = setup(xy, e)
        for a, res in ((0, xy), (3, e)):
            rates = {query(c, a, n, 1000.0) for n in (1, 7, 128)}
            assert rates == {r for r, t in report["XYZE"[a] + str(res)][2]}
        if xy == 32 and e == 32:
            for n in (8, 30, 31):
                rows = []
                for depth in (0, 1, 2, 9, 10, 24):
                    values = tuple(
                        query(c, 0, n, feed, depth) for feed in (4.0, 20.0, 60.0, 98.0, 150.0)
                    )
                    rows.append(values)
                    print("X32", n, depth, values, flush=True)
                assert rows[0][-2] < rows[0][-3] and rows[1][-2] < rows[1][-3]
                assert all(tuple(sorted(row)) == row for row in rows[2:])
                assert rows[-1] == rows[-2]
                rate = rows[-1][-2]
                assert rate == 14939 and plateau(c, rate) == 1072
                print("98", n, rate, plateau(c, rate))
print("SOLO_LIMITS OK releaseProof=False")
