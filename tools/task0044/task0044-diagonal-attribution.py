#!/usr/bin/env python3
"""RF1000 L30 diagonal-long. Attribute every E edge to its base/lead request.

Use --artifacts DIR --events FILE [--expected diagonal-long.txt] to replay
one native image. Use --compare OLD NEW [--same-directions] on two captures.
The initial DIR alignment is recorded separately from subsequent reversals.
Positions count observed X rises from warm start. Scope and exclusions are
those of task0044-timed-admission.py, including no wire, PWM or hardware.
"""
import argparse
from bisect import bisect_right
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
from itertools import groupby
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace


def capture(args):
    sys.path.insert(0, str(args.tools.resolve()))
    probe = runpy.run_path(str(args.tools / "task0044-advance-attribution.py"))
    admission, timed, pl = probe["admission"], probe["timed"], probe["pl"]
    xlog, targets, dirs, acts = [], [], [], []

    class Calls(probe["Calls"]):
        def append(self, item):
            super().append(item)
            c = self.cpu
            if c.pc == c.advance_pc and c.vector == probe["TIMER1"]:
                targets.append((c.cy, len(c.moves), len(c.timer.x_edges), *c.advance_target,
                                c.shadow_debt, c.shadow_lead, c.timer.depth))

    class Observe(probe["Observe"]):
        def begin(self, throttle):
            super().begin(throttle)
            self.calls = Calls(self)

        def activate(self, slot):
            super().activate(slot)
            acts.append((self.cy, len(self.moves), len(self.timer.x_edges),
                         self.get(slot + pl.V_START, 2), self.get(slot + pl.V_END, 2),
                         self.get(slot + pl.V_MAX, 2), self.get(slot + pl.ADVANCE, 2),
                         self.timer.depth, self.get(slot), self.get(slot + 1)))

        def write(self, addr, value):
            # Observe PA6 itself, even if a later service cancels the pulse.
            if addr == 0x22 and self.timer and (self.get(addr) ^ value) & 64:
                dirs.append((self.cy, len(self.moves), len(self.timer.x_edges),
                             int(bool(value & 64)), self.shadow_debt, self.shadow_lead))
            super().write(addr, value)
            if (addr == 0x31 and self.timer and value & 1 and self.timer.x_edges
                    and self.timer.x_edges[-1] == self.cy):
                xlog.append((self.cy, len(self.moves), len(self.timer.x_edges),
                             self.timer.x_completed_rates[-1], self.shadow_debt,
                             self.shadow_lead, self.timer.depth))

        def pulse(self, sign):
            super().pulse(sign)
            self.pulses[-1].update(xall=len(self.timer.x_edges), depth=self.timer.depth,
                                   target=self.advance_target, active=len(self.moves))

    log = StringIO()
    with redirect_stdout(log):
        image = admission["linked"]["image"](args.artifacts, "RF1000")
        img = admission["prepare_image"](admission["avr"], image)
        config = SimpleNamespace(case="diagonal", moves=1000, mode="normal", advance=30,
                                 prefill=20, gap_after=0, expect_single_scale=True)
        cpu = timed["trial"](img, config, cpu_type=lambda img: Observe(
            img, skip_cap=set(), carry=0., legacy_reentry=False))
    expected = args.expected or args.artifacts / "task0044/diagonal-long.txt"
    if args.expected or expected.exists():
        assert log.getvalue().encode() == expected.read_bytes(), "timed replay differs from reference"
    assert not (cpu.requests or cpu.partial or cpu.shadow_debt or cpu.shadow_lead
                or cpu.pulse_delta or cpu.lead_delta)
    assert [(p["tick"], p["delta"]) for p in cpu.pulses] == cpu.timer.e_edges
    return dict(log=log.getvalue(), published=cpu.published, moves=cpu.moves, events=cpu.events,
                xlog=xlog, targets=targets, dirs=dirs, acts=acts)


def inspect(row):
    identity, output = row["log"].splitlines()
    board, merge, elf = identity.split()
    stats = json.loads(output)
    assert board == "RF1000" and stats["case"] == "diagonal" and stats["mode"] == "normal"
    assert (stats["moves"], stats["advance"], stats["prefill"]) == (1000, 30, 20)
    assert (stats["x"], stats["y"], stats["eNet"]) == (5387, 5387, 512) and stats["stopped"]
    published = row["published"]
    assert len(published) == len(row["moves"]) == len(row["acts"]) == 1000
    previous = 0
    for i, (mov, pub) in enumerate(zip(row["moves"], published), 1):
        assert pub["line"] == mov["line"] == i and mov["x"] == pub["x"]
        base = (i * 512 + 500) // 1000
        assert mov["base"] == pub["base"] == base - previous
        previous = base
    x = [r[0] for r in row["xlog"]]
    assert len(x) == 5387 and all(a < b for a, b in zip(x, x[1:]))
    assert [r[2] for r in row["xlog"]] == list(range(1, 5388))
    dirs = row["dirs"]
    assert dirs and all(d[2] == bisect_right(x, d[0]) for d in dirs)
    assert all(a[0] < b[0] and a[3] != b[3] for a, b in zip(dirs, dirs[1:]))
    pulses = [v for v in row["events"] if v["kind"] == "pulse"]
    assert all(a["tick"] < b["tick"] for a, b in zip(pulses, pulses[1:]))
    assert sum(p["delta"] == 1 for p in pulses) == stats["eForward"]
    assert sum(p["delta"] == -1 for p in pulses) == stats["eReverse"]
    direction_ticks = [d[0] for d in dirs]
    for p in pulses:
        index = bisect_right(direction_ticks, p["tick"]) - 1
        assert index >= 0 and p["delta"] == 2 * dirs[index][3] - 1
        assert p["xall"] == bisect_right(x, p["tick"])
    groups = []
    for on, batch in groupby(published, key=lambda p: p["applied"]):
        batch = list(batch)
        if on:
            groups.append([batch[0]["line"], batch[-1]["line"]])
    assert sum(b - a + 1 for a, b in groups) == stats["regulated"]
    return dict(merge=merge, elf=elf, regulated=groups, changes=len(dirs)-1,
                alignment=dirs[0][1:4], directions=[d[1:4] for d in dirs[1:]],
                reverse=[[p["line"], p["active"], p["xall"]] for p in pulses if p["delta"] == -1],
                pulses=[[p["delta"], p["xall"]] for p in pulses])


def compare(rows, require_same):
    old, new = map(inspect, rows)
    geometry = [[(p["x"], p["base"], p["gain"]) for p in row["published"]] for row in rows]
    assert geometry[0] == geometry[1], "different X, E or Advance gain"
    left, right = old.pop("pulses"), new.pop("pulses")
    same = all(old[k] == new[k] for k in ("alignment", "directions", "reverse"))
    signs = [p[0] for p in left] == [p[0] for p in right]
    shifts = Counter(b[1] - a[1] for a, b in zip(left, right)) if signs else None
    moved = len(left) - shifts[0] if signs else None
    # Compare net physical E after all E pulses at each observed X count.
    offset = Counter()
    for delta, position in right:
        offset[position] += delta
    for delta, position in left:
        offset[position] -= delta
    net = peak = 0
    for position in sorted(offset):
        net += offset[position]
        peak = max(peak, abs(net))
    assert net == 0
    print(json.dumps(dict(old=old, new=new, sameDirectionsAndReversePositions=same,
                          sameSignedPulses=signs, shiftedPulsePositions=moved,
                          signedPositionShiftCounts=shifts, maxNetEGapAtX=peak), sort_keys=True))
    if require_same:
        assert same and signs, "changed DIR transitions, reverse positions or signed E sequence"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--artifacts", type=Path)
    source.add_argument("--compare", type=Path, nargs=2, metavar=("OLD", "NEW"))
    parser.add_argument("--events", type=Path)
    parser.add_argument("--expected", type=Path)
    parser.add_argument("--tools", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--same-directions", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Assertions required")
    if args.compare:
        if args.events or args.expected:
            parser.error("--events and --expected apply only to capture")
        compare([json.loads(p.read_text()) for p in args.compare], args.same_directions)
    else:
        if not args.events or args.same_directions:
            parser.error("A capture needs --events and no comparison flags")
        row = capture(args)
        result = inspect(row)
        del result["pulses"]
        args.events.write_text(json.dumps(row) + "\n")
        print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
