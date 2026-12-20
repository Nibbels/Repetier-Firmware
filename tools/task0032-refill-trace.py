#!/usr/bin/env python3
"""Task0032: replay fixed RF1000 frame schedules on a native recovery ZIP.

Run this file separately on each source tree with its own matching archive.
Arguments: ROOT NATIVE_ZIP ZIP_SHA256 TESTED_COMMIT [CASE ...]. JSONL on stdout.

The timer runs from cycle zero, including between commands. Times are absolute
offers of whole Binary V2 frames at RX, not a wire simulation. A busy producer
can delay the next offer but cannot skip a frame. The warm Task0044 fixture
checks the parser, ACK publication, planner, Timer1 and Timer0 A/overflow.
TX uses a sink. No heating, display, real host or physical printer is modeled.
"""
import argparse
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
import runpy
from statistics import mean, pstdev
import sys
from zipfile import ZipFile


BOARD = "RF1000"
BASE_CASES = ("steady25", "steady50", "four15plus80", "fast", "jump")
PAIRS = {f"two25plus{ms}": ms for ms in
         (120, 125, 130, 140, 150, 160, 170, 175, 180, 190, 200, 250)}
CASES = BASE_CASES + tuple(PAIRS)


def load(args):
    digest = sha256(args.archive.read_bytes()).hexdigest()
    assert digest == args.sha256, ("wrong archive", digest)
    with ZipFile(args.archive) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        summary = json.loads(z.read("summary.json"))
        assert summary["sha"] == args.commit and not summary["failures"]
        assert summary["profile"] == "native-avr-recovery"
        target = summary["targets"][BOARD]
        for suffix, expected in (("elf", target["elf_sha256"]),
                                 ("hex", target["image_sha256"]["Repetier.ino.hex"])):
            assert sha256(z.read(f"{BOARD}/build/Repetier.ino.{suffix}")).hexdigest() == expected
        audit = z.read(f"{BOARD}/native-input-audit.json")
        assert sha256(audit).hexdigest() == target["native_input_audit_sha256"]
        local = {}
        for path, expected in json.loads(audit)["dependencies"].items():
            if "/Repetier/" in path:
                name = path.split("/Repetier/")[-1]
                assert name not in local
                assert sha256((args.root / "Repetier" / name).read_bytes()).hexdigest() == expected, name
                local[name] = expected
        assert {"MotionPlanner.cpp", "MoveQueue.cpp", "MotionNumericDomain.h"} <= local.keys()
    tools = args.root.resolve() / "tools/task0044"
    sys.path.insert(0, str(tools))
    script = tools / "task0044-timed-admission.py"
    timed = runpy.run_path(str(script))
    ad = timed["admission"]
    # Use the exact disassembly, symbol table and HEX in this digest-checked
    # native artifact. No local AVR toolchain or regenerated image is used.
    img = ad["prepare_image"](ad["avr"], ad["linked"]["Image"](args.archive, BOARD))
    identity = dict(board=BOARD, commit=args.commit, zipSha256=digest, elfSha256=target["elf_sha256"],
                    plannerSha256=local["MotionPlanner.cpp"], matchedInputs=len(local),
                    observerSha256=sha256(script.read_bytes()).hexdigest())
    return timed, img, identity


def schedule(case, scale):
    # Each row: target time in ms, absolute forward displacement in mm.
    if case == "jump":
        # The second offer sees one queued entry. Both retire before the
        # third offer, but the idle interval is shorter than motor relaxation.
        return [(0, 2 / scale), (80, 4 / scale)] + [
            (150 + 4*i, (4 + 64*(i+1)) / scale) for i in range(4)]
    if case in PAIRS:
        return [(25*i + PAIRS[case]*(i//2), (i+1)/20) for i in range(96)]
    if case == "four15plus80":
        # 0, 15, 30, 45, 140, ... ms. The gap adds 80 ms to a normal interval.
        return [(15*i + 80*(i//4), (i+1)/20) for i in range(96)]
    interval = {"steady25": 25, "steady50": 50, "fast": 0}[case]
    return [(interval*i, (i+1)/20) for i in range(96)]


def replay(timed, img, case):
    ad, hz = timed["admission"], timed["CPU_HZ"]
    c, x0 = ad["warm"](img, 20, timed["AdmissionCPU"])
    timer = timed["MotionTimer"](c, run_clock=True, hold_motion=False)
    g1 = timed["G1Input"](img)
    path = schedule(case, c.primary_scale)
    if case == "jump":
        # The newer fixture exposes the allowed lengths for its independent
        # low-depth interval check. The older image has no estimate here.
        c.low_fill_steps = (2, 64)
    rows = []
    foreground = waiting = 0
    for line, (ms, distance) in enumerate(path, 1):
        due = ms * hz // 1000
        if due > c.cy:
            timer.advance_to(due)
        actual = c.cy
        e = distance / 25
        start, parsed, _ = g1.decode(c, line, x0 + distance, e, True)
        ready = c.cy
        while timer.depth == timed["pl"].QUEUE_CAPACITY:
            assert c.cy - ready < hz, ("no free slot", line)
            timer.advance_to(c.cy + 512)
        waiting += c.cy - ready
        c.run(g1.execute, limit=1_000_000)
        g1.pop(c)
        c.recording = False
        assert c.estimate is not None and c.publication is not None
        assert actual < c.publication < c.cy
        phases, _ = c.costs(start, parsed, timer.foreground_cycle)
        foreground += sum(phases.values())
        rows.append(dict(line=line, tick=c.publication, late=actual-due, **c.estimate))
    admitted = c.cy
    if case in PAIRS:
        # The 150 ms control has 13 pending moves on #304. Simulate the
        # backlog first, then use the same one-second final drain as usual.
        while timer.depth > 3:
            assert timer.next_due() < admitted + 9*hz
            timer.advance_to(max(c.cy, timer.next_due()))
    timer.finish()
    assert timer.stopped() and not c.grid.open and not c.grid.expected
    assert c.cy == foreground + timer.irq_cycles + timer.idle_cycles + timer.drain_cycles
    x = round(distance * c.primary_scale)
    assert len(timer.x_edges) == x == sum(r["steps"] for r in rows)
    assert c.symget("Printer::cartesianPlanner", 4) == 1000 + x
    for offset in (0, 8):
        assert c.symget("Printer::xyMotion", 4, offset, signed=True) == 1000 + x
    fwd = sum(s == 1 for _, s in timer.e_edges)
    rev = sum(s == -1 for _, s in timer.e_edges)
    assert fwd - rev == round(e * 256)
    # Count only a completed retirement followed by a fresh publication.
    enqueues = [t for t, old, new in timer.queue_events if old == 0 and new == 1]
    assert len(enqueues) == len(timer.empty_at) and timer.empty_at[-1] > rows[-1]["tick"]
    assert all(a < b for a, b in zip(enqueues, timer.empty_at))
    idle = [b-a for a, b in zip(timer.empty_at[:-1], enqueues[1:])]
    assert all(t > 0 for t in idle)
    gaps = [b-a for a, b in zip(timer.x_edges, timer.x_edges[1:])]
    assert len(gaps) == x-1 and min(gaps) > 0
    # Whole-path edge gaps include starts and restarts. The Task0044
    # motion metrics use only the inner 10..90% of the X displacement.
    inner = timed["motion_metrics"](timer, distance, c.primary_scale)
    span = distance * c.primary_scale
    middle = gaps[round(span * 0.1):round(span * 0.9)-1]
    inner.update(gapCV=pstdev(middle)/mean(middle), maxGapCycles=max(middle),
                 p99GapCycles=sorted(middle)[ceil(.99*len(middle))-1])
    out = dict(case=case, frames=len(rows), advance=20, xSteps=x, eForward=fwd,
               eReverse=rev, eNet=fwd-rev, preEndEmpty=len(idle), emptyCycles=sum(idle),
               peakDepth=max(new for _, _, new in timer.queue_events), waitCycles=waiting,
               regulated=sum(r["applied"] for r in rows), admissionCycles=admitted,
               endCycles=c.cy, lastXCycle=timer.x_edges[-1], foregroundCycles=foreground,
               irqCycles=timer.irq_cycles, maxGapCycles=max(gaps),
               p99GapCycles=sorted(gaps)[ceil(.99*len(gaps))-1],
               gapCV=pstdev(gaps)/mean(gaps), clockHz=hz,
               maxOfferDelayCycles=None if case == "fast" else max(r["late"] for r in rows),
               inner=inner)
    if case == "jump":
        assert [r["steps"] for r in rows] == [2, 2, 64, 64, 64, 64]
        assert [r["depth"] for r in rows[:3]] == [0, 1, 0]
        assert rows[1]["tick"] < timer.empty_at[0] < 150 * hz // 1000
        out["profiles"] = rows
    return out


def main():
    if not __debug__:
        raise SystemExit("Assertions required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("commit")
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    if not set(args.cases) <= set(CASES):
        parser.error("Choose from " + ", ".join(CASES))
    timed, img, identity = load(args)
    for case in args.cases or BASE_CASES:
        print(json.dumps({**identity, **replay(timed, img, case)}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
