"""Reconstruct RX occupancy in Solo M400 route traces, one file per mode.

Use the outputs of the seven simulated routes on the standard M400 build.
These are observed intervals in the route model. No static entry condition,
interrupt age or future backpressure property is inferred from them.
"""
from bisect import bisect_left
from collections import Counter
import json
from pathlib import Path
import sys

import solo_route_check

AGES = dict(mesh=585, delayed=572, level=798, heated=585, blank=369, corrupt=417, stuck=456)


def nested_tx(calls, starts, completions):
    """Count all TX within Timer1. Include equality in the RX test."""
    nested = 0
    for start, end in calls[26]:
        i = bisect_left(starts[17],start)
        assert i == len(starts[17]) or starts[17][i] >= end
        if i and calls[17][i-1][1] > start:
            assert end <= calls[17][i-1][1]
            assert not any(start <= c <= end for c in completions)
            nested += 1
    return len(calls[26]), nested, len(completions)


def windows(d):
    mode = d["mode"]
    stats = solo_route_check.check(d)
    assert stats["maxRx"] == AGES[mode]
    calls = {int(v): [(a, b) for _, a, *_, b in rows] for v, rows in d["rows"].items()}
    assert set(calls) == {17, 22, 23, 25, 26}
    starts = {v: [a for a, _ in rows] for v, rows in calls.items()}
    for rows in calls.values():
        assert all(a < b for a,b in rows)
        assert all(p[1] <= q[0] for p,q in zip(rows, rows[1:]))

    def overlap(lo, hi):
        # Half-open intervals. Never charge the same time to both a
        # nested service and the enclosing Timer1.
        labels = []
        for v, rows in calls.items():
            first = max(0, bisect_left(starts[v], lo)-1)
            for i in range(first, bisect_left(starts[v], hi)):
                a,b = rows[i]
                if b > lo:
                    labels.append((a,b,v))
        cuts = sorted({lo,hi} | {t for a,b,_ in labels for t in (a,b) if lo < t < hi})
        times = Counter()
        for l,r in zip(cuts,cuts[1:]):
            stack = [v for a,b,v in labels if a <= l < b]
            assert len(stack) <= 1 or len(stack) == 2 and 17 in stack
            # Vector 17 is the only one admitting nesting. Every other
            # vector here has a higher vector number. Zero means outside
            # the recorded services, including gaps between selections.
            times[max(stack, default=0)] += r-l
        assert sum(times.values()) == hi-lo
        return times, tuple(sorted(v for a,b,v in labels if a < lo < b))

    rows = d["rows"]["25"]
    tx = nested_tx(calls,starts,[c for c,_,_ in rows])
    kinds = Counter()
    backlog = []
    for i, (complete, select, done) in enumerate(rows):
        if i and complete <= rows[i-1][2]:
            backlog.append(i)
        else:
            _, kind = overlap(complete, select)
            kinds[kind] += 1
        assert select + 33 == d["reads"][i][1] < done
    assert backlog == ([5] if mode == "level" else [])
    if backlog:
        a, b = rows[4:6]
        assert a[0] == 114637861 and a[0]+640 == b[0] < a[1]
        one, old = overlap(a[0], a[1])
        two, next_old = overlap(b[0], b[1])
        assert old == (17,) and next_old == (22,)
        assert one == {17:430,22:333,0:2} and two == {22:124,25:82,0:3}
        assert sum(one.values())+33 == 798 and sum(two.values())+33 == 242
        assert b[2] < rows[6][0]
        print("ROUTE_BACKLOG", mode, "bytes", 5, 6, "toSelection", dict(one), dict(two))
    print("ROUTE_RX", mode, "chains", sum(kinds.values()), "start", dict(kinds),
          "maxRead", stats["maxRx"], "releaseProof=False")
    return mode, kinds, tx


def verify(paths):
    assert len(paths) == len(AGES)
    total = Counter()
    seen = {}
    for path in paths:
        mode, cuts, tx = windows(json.loads(path.read_bytes()))
        seen[mode] = tx
        total.update(cuts)
    assert seen.keys() == AGES.keys()
    assert [seen[m][1] for m in AGES] == [30,40,31,58,52,52,30]
    counts = tuple(map(sum,zip(*seen.values(),strict=True)))
    assert counts == (3100,293,457)
    print("ROUTE_TX",counts,"completionsDuringNestedTX",0,"releaseProof=False")
    assert total == {():279, (17,):137, (22,):26, (23,):2, (26,):5, (17,22):4, (17,23):3}
    print("ROUTE_STARTS", sum(total.values()), dict(total), "releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 8:
        raise SystemExit(__doc__)
    verify(list(map(Path, sys.argv[1:])))
