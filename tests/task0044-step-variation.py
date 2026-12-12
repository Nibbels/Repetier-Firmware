"""Measure compare, IRQ entry and GPIO timing on Task0044 mixed RF1000 images."""

import argparse
import json
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace


sys.dont_write_bytecode = True
fixture = runpy.run_path(str(Path(__file__).with_name("task0044-advance-attribution.py")))
timed = fixture["timed"]
admission = fixture["admission"]


class EdgeObserver(fixture["Observe"]):
    def __init__(self, img, legacy):
        self.edges_x = []
        super().__init__(img, skip_cap=set(), carry=0., legacy_reentry=legacy)

    def write(self, addr, value):
        rising = self.timer is not None and addr == 0x31 and value & 1 and not self.get(addr) & 1
        super().write(addr, value)
        if rising:
            t = self.timer
            frame = t.irq_stack[-1]
            assert t.x_edges[-1] == self.cy and self.vector == fixture["TIMER1"]
            self.edges_x.append((t.t1_epoch, frame["start"], frame["children"], self.cy,
                                 t.x_completed_rates[-1], self.running(), t.depth, len(self.published),
                                 t.vectors[fixture["TIMER1"]]))


def acquire(path, legacy):
    linked = admission["linked"]
    img = admission["prepare_image"](admission["avr"], linked["image"](path, "RF1000"))
    cfg = SimpleNamespace(case="mixed", prefill=20, gap_after=0, expect_single_scale=True,
                          moves=1000, advance=20, mode="normal")
    c = timed["trial"](img, cfg, cpu_type=lambda img: EdgeObserver(img, legacy))
    c.finish(cfg)
    assert len(c.edges_x) == 9935
    return dict(published=c.published, edges=c.edges_x)


def peaks(periods):
    """Include both shoulders and every interval on a flat maximum."""
    i = 1
    while i < len(periods) - 1:
        j = i + 1
        while j < len(periods) and periods[j] == periods[i]:
            j += 1
        if j < len(periods) and periods[i-1] < periods[i] > periods[j]:
            yield i-1, j+1
        i = j


def analyse(data):
    # Same distance window and ties as timed-admission.motion_metrics.
    published = data["published"]
    distance = list(timed["stimulus"]("mixed", len(published)))[-1][1]
    lo, hi = (round(distance * fraction * 152.38) for fraction in (0.1, 0.9))
    edges = data["edges"][lo:hi]
    due, start, children, tick, rate, line, depth, admitted, irq = zip(*edges)
    assert all(b == a + 1 for a, b in zip(irq, irq[1:]))
    assert all(g <= n for g, n in zip(line, admitted))

    # The next compare is anchored *after* the previous edge, so a change
    # in compare-to-compare distance need not originate in the planner.
    # Partition each observed interval from the preceding GPIO timestamp.
    raw = [b-a for a, b in zip(tick, tick[1:])]
    wait = [b-a for a, b in zip(tick, due[1:])]
    entry = [s-d for d, s in zip(due[1:], start[1:])]
    nested = children[1:]
    own = [t-s-n for t, s, n in zip(tick[1:], start[1:], nested)]
    assert min(wait) > 0 and min(entry) >= 0 and min(own) > 0
    assert raw == [sum(row) for row in zip(wait, entry, nested, own)]

    maxima = list(peaks(raw))
    assert len(maxima) == timed["turning_points"](raw, 1)
    flat = same_wait = same_path = entry_only = small = 0
    for i, j in maxima:
        # Each interval has two endpoint roots. Require all roots including
        # those on both sides of the maximum to agree for a plateau.
        if len(set(rate[i:j+1])) != 1:
            continue
        flat += 1
        if len(set(wait[i:j])) != 1:
            continue
        same_wait += 1
        if len(set(own[i:j])) != 1:
            continue
        same_path += 1
        if len(set(nested[i:j])) != 1:
            continue
        entry_only += 1
        small += max(raw[i:j]) - min(raw[i:j]) <= 4

    def context(index):
        row = published[line[index]-1]
        assert row["line"] == line[index]
        return dict(line=line[index], atPreparation=row["depth"], atEdge=depth[index],
                    applied=row["applied"], ceiling=row["maximum"], rate=rate[index],
                    estimate=row["rate"], ageMs=row["age"])

    # Successive subsets, not independent causes to add together.
    return dict(intervals=len(raw), peaks=len(maxima), flatRate=flat, flatSameWait=same_wait,
                flatSameWaitAndOwn=same_path, entryOnly=entry_only,
                entryOnlySpanAtMost4=small, entryMax=max(entry),
                equalRatePairs=sum(a == b for a, b in zip(rate, rate[1:])),
                nominalValleys=timed["turning_points"](rate, -1),
                minRate=context(rate.index(min(rate))), maxRate=context(rate.index(max(rate))),
                shortest=dict(cycles=min(raw), end=context(raw.index(min(raw))+1)),
                longest=dict(cycles=max(raw), end=context(raw.index(max(raw))+1)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--legacy", action="store_true", help="Pre-B2 estimator (32-step limit)")
    parser.add_argument("--trace", type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Assertions required")
    data = acquire(args.artifacts, args.legacy)
    print(json.dumps(analyse(data), sort_keys=True))
    if args.trace:
        args.trace.write_text(json.dumps(data))


if __name__ == "__main__":
    main()
