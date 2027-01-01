"""X44 V1. Check consecutive restart decisions, actual ring presence and STEP times.

Supply the parallel.c.refill files. Separately run parallel.c.planner_source
and parallel.c.transport. No queuedRate memory probe or speed from pin spacing.
"""
from bisect import bisect_right
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path
import sys

from . import planner as p


def activated(rows):
    # First ordinary full-scale XY arm from rest, acceleration 228570.
    # The compare FLAG times (not the ISR entries) differ by TOP + 1.
    period = (32000000-1)//isqrt(2*228570)+2
    assert period == 47339 and len(rows) >= 3
    assert rows[-1][0]-rows[-2][0] == period
    return rows[-2][1]


def refill(d):
    summary = p.check(d)
    q = p.Queue(d)
    entered, _ = p.fifo(d, q)
    frames = p.profile()
    head = [t for t, addr, *_ in d['storage'] if addr == 0x626]
    tail = [t for t, addr, *_ in d['storage'] if addr == 0x627]
    assert all(left < right for col in (head, tail) for left,right in zip(col,col[1:]))
    for (wire, read, _), put, pop in zip(d['reads'][-3980:], head, tail, strict=True):
        assert wire < read < put < pop
    start = d['states'][4]['at']
    edges = [t for t, a, pos, high, *_ in d['pulses'] if high and t > start and a < 2]
    segments = {}
    i = 0
    for n, (axis, count) in p.geometry(frames).items():
        if axis in p.GAP:
            segments[n] = edges[i:i+count]
            i += count
    timer = d['rows']['17']
    result = []
    for prev,n in ((57,59),(59,60),(60,61),(61,62)):
        checks = [r for r in d['guards'] if r[1] == n]
        how = p.decision(checks, len(q.add.get(n, ())) == 5)
        previous, slot = q.add[prev][-1]
        cut = q.protection(prev)
        old = q.releases[slot]
        a, b = segments[prev][-1], segments[n][0]
        calls = [r for r in timer if r[1] < b and r[-1] > a]
        assert calls[0][1] < a < calls[0][-1] and calls[-1][1] < b < calls[-1][-1]
        merged = not q.add.get(n)
        if merged:
            assert n == 62 and b < old[0] and how == 'pair'
        else:
            assert a < old[0] < calls[0][-1] < b
        if how == 'pair':
            # No separate startQueuedEnergy call in between. The planner
            # exit is a candidate, not an observed motor or grid rate.
            assert len(calls) == 2
            arm = None
        else:
            assert old[7] == 0
            arm = activated(calls)
            assert q.add[n][-1][0] < arm
        k = sum(len(frames[j]) for j in range(15,n))
        end = k+len(frames[n])-1
        assert d['packets'][n-15][2] < head[end] < tail[end] < entered[n]
        present = head[end] < previous < tail[k]
        result.append(dict(n=n, head=head[end], tail=tail[k], previous=previous,
                           ring=bisect_right(head,previous)-bisect_right(tail,previous),
                           present=present, entered=entered[n], first=checks[0][0],
                           depth=checks[0][3], cut=cut, result=how, merged=merged,
                           plan=checks[-1][5] if how == 'pair' else 0,
                           publication=None if merged else q.add[n][-1][0],
                           last=a, next=b, gap=b-a, interrupts=len(calls), activation=arm,
                           retirement=None if merged else old[:8]))
    stop = q.releases[q.add[57][-1][1]]
    idle = None
    if not stop[1]:
        assert stop[0] < entered[59] and q.depth(entered[59]) == 0
        since = d['commands'][57-8]
        assert q.depth(since) > 0
        assert not any(depth == 0 and since < t < stop[0] for t,depth,*_ in d['depths'])
        assert len(q.add[59]) == 1
        new = q.add[59][0][0]
        visits = sum(stop[0] < r[1] < new for r in timer)
        assert visits < 70
        idle = dict(empty=new-stop[0], timer=visits, remainingAtLeast=70-visits)
        assert [r['result'] for r in result] == ['first','first','first','pair']
        assert [r['depth'] for r in result] == [0,1,2,3]
        for r in result[1:3]:
            # Already wholly resident, still unread at predecessor publication.
            # The next command is checked long before the predecessor finishes.
            assert r['present'] and r['cut'] == r['previous'] < r['tail']
            assert r['first'] < r['publication'] < r['last']
            assert r['interrupts'] == 3 and r['retirement'][1] > 0
        assert result[1]['head'] < result[2]['head'] < new
    return dict(start=summary['start'], idle=idle, steps=result, releaseProof=False)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) < 2:
        raise SystemExit(__doc__)
    for name in sys.argv[1:]:
        data = Path(name).read_bytes()
        print(sha256(data).hexdigest(), json.dumps(refill(json.loads(data)), sort_keys=True))
