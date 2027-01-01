"""Audit the V1 refill chronology. Supply the individual parallel.c.refill traces."""
from bisect import bisect_right
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from parallel.c.windows import profile, steps, geometry, bound, GAP
from parallel.c.planner_window import no_join
from parallel.c.planner_cut import demand, anchors
from parallel.c.planner_guard import FLOOR
from solo_route_check import audit_wire
from solo_joint_cpu import partition

FIRST = (0x170ee, 0x170f2)
SECOND = (0x175e4, 0x175e8)
REJECT = (0x171f4,)
CLEAR = (0x17600, 0x17604)
ACCEPT = (0x175ec,)


def decision(checks, warmup=False):
    """Distinguish the recheck from a first-guard refusal or a barrier."""
    pcs = tuple(r[2] for r in checks)
    assert pcs[:2] == FIRST and all(a[0] < b[0] for a, b in zip(checks, checks[1:]))
    for i, row in enumerate(checks):
        t, n, pc, q, count, exit_rate, ptr, irq = row
        assert n == checks[0][1] and not irq and 0 <= q < 40
        if pc in (FIRST[1], SECOND[1]):
            assert t == checks[i-1][0]+2 and checks[i-1][3] == q == count
    if checks[0][3] < 3 or warmup:
        assert pcs[2:] == REJECT
        if checks[0][3] < 3:
            assert checks[-1][0] == checks[0][0]+6
            return 'first'
        return 'warmup'
    assert pcs[2:4] == SECOND
    assert checks[2][3] <= checks[0][3]
    if checks[2][3] < 3:
        assert pcs[4:] == CLEAR
        assert [r[0]-checks[2][0] for r in checks[4:]] == [5, 9]
        return 'second'
    assert pcs[4:] == ACCEPT and checks[-1][5] == checks[2][5] > 0
    assert checks[-1][0] == checks[2][0]+4
    return 'pair'


class Queue:
    """Give each physical slot a serial number across wraps and warmups."""
    def __init__(self, d):
        self.stamps, self.levels = [0], [0]
        self.add = defaultdict(list)
        self.releases = d['retired']
        self.calls = d['commands']
        rank = retired = 0
        for t, depth, pc, n in d['depths']:
            delta = depth-self.levels[-1]
            assert t > self.stamps[-1] and 0 <= depth <= 40
            assert n == bisect_right(self.calls, t)+7
            if (delta, pc) == (1, 0x1707a):
                self.add[n].append((t, rank))
                rank += 1
            else:
                assert (delta, pc) == (-1, 0x28484)
                assert [t, depth] == self.releases[retired][:2]
                retired += 1
            self.stamps.append(t)
            self.levels.append(depth)
        assert rank == retired == len(self.releases)
        assert all(len(group) in (1, 5) for group in self.add.values())

    def depth(self, t):
        return self.levels[bisect_right(self.stamps, t)-1]

    def protection(self, n):
        # If published behind <2 others, the old tail was never editable.
        # Otherwise it becomes second when the slot two positions earlier retires.
        pub, rank = self.add[n][-1]
        cut = pub if self.depth(pub) < 3 else self.releases[rank-2][0]
        assert pub <= cut < self.releases[rank][0]
        return cut


def fifo(d, q):
    """Tie admission and retirement of the in-flight G1 to real FIFO stores."""
    entered, gone = {}, {}
    level = 0
    for t, addr, old, new, pc, depth in d['storage']:
        if addr != 0x16ec:
            continue
        assert old == level and abs(new-old) == 1 and 0 <= new <= 2 and depth == q.depth(t)
        assert pc == (0x102a0 if new > old else 0xf3e4)
        target = entered if new > old else gone
        target[len(target)+15] = t
        level = new
    assert level == 0 and len(entered) == len(gone) == 218
    for (n, start, end), (line, ack), dispatch in zip(d['packets'], d['acks'], q.calls[7:], strict=True):
        assert n == line and start < end < entered[n] < dispatch < gone[n] and entered[n] < ack
        assert all(dispatch < t < gone[n] for t, rank in q.add.get(n, ()))
    return entered, gone


def pressure(d, q, entered, gone):
    """Actual next credit while dispatched at capacity, not a worst case."""
    full = []
    first = {n: t for t, n, pc, *_ in d['guards'] if pc == FIRST[0]}
    assert len(first) == 209
    head = [t for t, addr, *_ in d['storage'] if addr == 0x626]
    tail = [t for t, addr, *_ in d['storage'] if addr == 0x627]
    assert len(head) == len(tail) == 3980
    for n, at in enumerate(q.calls[7:], 15):
        if q.depth(at) != 40 or n not in first:
            continue
        i = bisect_right(q.stamps, at)
        free = q.stamps[i]
        assert q.levels[i] == 39 and free < first[n] < gone[n]
        assert entered[n+1] < at or gone[n] < entered[n+1]
        left, right = bisect_right(head, at), bisect_right(head, free)
        consumed = bisect_right(tail, at)
        assert consumed == bisect_right(tail, free)
        assert 0 <= left-consumed <= right-consumed <= 255
        if n+6 <= 232:
            assert entered[n+1] < d['acks'][n+1-15][1] <= d['packets'][n+6-15][1]-640
        full.append(dict(n=n, wait=free-at, dispatch=at, free=free, ackEnd=d['acks'][n-15][1],
                         nextAdmission=entered[n+1], nextCredit=d['acks'][n+1-15][1],
                         ringBefore=left-consumed, ringAfter=right-consumed))
    assert full
    return dict(count=len(full), longest=max(full, key=lambda r: r['wait']),
                admittedAhead=sum(r['nextAdmission'] < r['dispatch'] for r in full),
                ackBeforeFree=sum(r['ackEnd'] < r['free'] for r in full),
                peakArrivals=max(r['ringAfter']-r['ringBefore'] for r in full),
                peakHeld=max(r['ringAfter'] for r in full))


def head_depths(d):
    """Match the 218 LF publications to their software occupancy."""
    prefix = d['states'][4]['tx']
    raw = d['tx'][prefix:]
    records = []
    for t, pc, tag, new, head, tail, *_ in d['txevents']:
        if tag != 0x66a:
            continue
        assert head == (prefix+len(records)) % 64
        size = (new-head) % 64
        occupied = (new-tail) % 64
        assert occupied == (head-tail) % 64+size and size > 0
        records.extend([(t, occupied)]*size)
    assert len(records) == len(raw)
    result = {}
    i = 0
    for line in raw.splitlines(keepends=True):
        if line.startswith('ok '):
            n = len(result)+15
            assert line == f'ok {n}\r\n' and len(set(records[i:i+len(line)])) == 1
            published, used = records[i]
            assert published < d['commands'][n-8] and published < d['acks'][n-15][1]
            result[n] = used
        i += len(line)
    assert len(result) == 218
    return result


def compare_anchors(d, frames):
    """Check only credits not crossing the deliberate N58 hold."""
    moves = geometry(frames)
    _, choices = anchors(moves)
    depth = head_depths(d)
    origin = d['states'][4]['at']
    xy = [(t, a) for t, a, _, high, *_ in d['pulses'] if high and t > origin and a != 2]
    i, penultimate, bounds = 0, {}, {}
    for n, (axis, count) in moves.items():
        if axis not in GAP:
            continue
        run = xy[i:i+count]
        assert len(run) == count and all(a == int(axis == 'Y') for _,a in run)
        assert min(t-s for (s,_),(t,_) in zip(run, run[1:])) >= GAP[axis]
        penultimate[n] = run[-2][0]
        bounds[n] = bound(frames, n, count-1, GAP[axis], 5, depth[n])
        i += count
    assert i == len(xy)
    margins, skipped, open_cases = [], [], []
    for n, available in choices.items():
        usable = [a for a in available if not a < 58 <= n]
        if not usable:
            skipped.append(n)
            continue
        candidates = [(bounds[a][n], a) for a in usable if n in bounds[a]]
        if not candidates or max(candidates)[0] <= 0:
            open_cases.append(n)
            continue
        lower, a = max(candidates)
        actual = penultimate[a]-d['packets'][n-15][2]
        assert actual >= lower
        margins.append((lower, a, n, actual))
    assert skipped == [59, 60, 61] and len(margins)+len(open_cases) == 173
    return dict(compared=len(margins), delayed=skipped, uncovered=open_cases, tightest=min(margins),
                peakAck=max((v,n) for n,v in depth.items()), at55=depth[55])


def contour(d, q, gone, frames):
    """The 11 links inside each printed layer. Ignore the travel and Z joins."""
    guards = defaultdict(list)
    for row in d['guards']:
        guards[row[1]].append(row)
        assert row[3] == q.depth(row[0])
    moves = geometry(frames)
    assert guards.keys() == moves.keys()
    delta = demand(moves)
    timer = d['rows']['17']
    entries = [r[1] for r in timer]
    assert all(r[-1] <= t for r, t in zip(timer, entries[1:]))
    old = None
    good, missed, repeated = [], [], []
    for n, (axis, _) in moves.items():
        if n < 18 or axis == 'Z':
            old = None
            continue
        if old is None:
            assert q.add.get(n)
            old = n
            continue
        group = q.add.get(n, ())
        checks = guards[n]
        pub, rank = q.add[old][-1]
        cut = q.protection(old)
        assert pub < q.calls[n-8] < checks[0][0] < checks[-1][0] < gone[n]
        how = decision(checks, len(group) == 5)
        last = checks[2 if how in ('second', 'pair') else 0][0]
        if group:
            assert checks[-1][0] < group[-1][0] and group[-1][1] == rank+len(group)
        assert (last < cut) == (how == 'pair')
        if how == 'pair':
            # The old tail has at least one more predecessor even AFTER
            # this interrupt. A fresh publication must predate its release.
            _, irq, reti = timer[bisect_right(entries, cut)-1]
            assert last+19 <= irq < cut < reti
            if group:
                assert len(group) == 1 and group[0][0] < q.releases[rank-1][0]
            else:
                # The profile is executed to completion, without rejected
                # or zero-length G1. Only a two-copy repeat can omit a slot.
                assert old+1 == n or (old+2 == n and n-1 not in moves)
                assert moves[old] == moves[n] and delta[old] == delta[n]
                repeated.append(n)
            good.append((n, irq-d['packets'][n-15][2], irq-d['acks'][n-15][1],
                         irq-q.calls[n-8], irq-last))
        else:
            assert group
            missed.append((n, how))
        if group:
            old = n
    assert len(good)+len(missed) == 176
    labels = ['wireEnd', 'ackEnd', 'dispatch', 'second']
    nearest = {k: min((row[i], row[0]) for row in good) for i,k in enumerate(labels, 1)}
    return dict(pairs=len(good), missed=missed, repeats=repeated, closestToTimer=nearest)


def junction(d, q, entered, gone, prev, n):
    checks = [r for r in d['guards'] if r[1] == n]
    assert not any(q.add.get(k) for k in range(prev+1, n))
    dispatch = q.calls[n-8]
    start, end = d['packets'][n-15][1:]
    ack = d['acks'][n-15][1]
    wire_read, = (u for t, u, b in d['reads'] if t == end)
    pub, rank = q.add[n][-1]
    assert end < wire_read < entered[n] < dispatch < checks[0][0] <= checks[-1][0] < pub < gone[n]
    assert all(r[3] == q.depth(r[0]) for r in checks)
    warmup = len(q.add[n]) == 5
    if warmup:
        assert q.add[n][-2][0] < checks[0][0]
    how = decision(checks, warmup)
    cut = q.protection(prev)
    old_pub, old = q.add[prev][-1]
    assert old_pub < dispatch and rank-old == 1+4*warmup
    # Match the design coordinates to real motor counts, including the
    # retirement before the next, possibly delayed, X pulse.
    for k, slot in ((old, prev), (rank, n)):
        x = {57: 3369, 59: 3421, 60: 3473}[slot]
        assert q.releases[k][2:4] == [steps(x/100), steps(1.27)]
    previous_end = q.releases[old][0]
    x = [t for t, axis, positive, high, *_ in d['pulses'] if high and axis == 0 and positive
         and q.releases[old-1][0] < t < q.releases[rank][0]]
    length = 80 if prev == 57 else 79
    assert len(x) == length+79 and x[length-1] < previous_end < x[length]
    if cut > old_pub:
        (_, irq, ret), = (row for row in d['rows']['17'] if row[1] < cut < row[-1])
        assert irq < cut < ret
    else:
        irq = None
    last = checks[2][0] if how in ('second', 'pair') else checks[0][0]
    assert (last < cut) == (how == 'pair')
    if how == 'pair':
        # Still at least one slot ahead of the old tail when n becomes visible.
        assert pub < q.releases[old-1][0] and q.depth(pub) >= 3

    def own(start, stop):
        if start == stop:
            return 0
        return sum(b-a for a, b, v in partition(d['rows'], start, stop) if not v)

    # Count interrupt time only once, including nested work. A missed
    # cutoff has negative slack. No extrapolation to retimed input.
    delta = None
    if irq is not None:
        delta = own(last, irq) if how == 'pair' else -own(irq, last)
        if how == 'pair':
            assert delta >= 19 and last+19 <= irq
    stages = (end, entered[n], dispatch, checks[0][0], last, pub)
    work = [own(a, b) for a, b in zip(stages, stages[1:])]
    assert all(0 <= t <= b-a for a, b, t in zip(stages, stages[1:], work))
    return dict(n=n, result=how, wireStart=start, wireEnd=end, lastRead=wire_read, admitted=entered[n],
                ackEnd=ack, dispatch=dispatch, first=checks[0][0],
                second=checks[2][0] if how in ('second', 'pair') else None,
                rate=checks[-1][5] if how == 'pair' else 0, visible=pub,
                depthAtPublish=q.depth(pub), protected=cut, lastForegroundEnd=irq,
                ownDelta=delta, stages=work, retiredPrevious=previous_end, gap=x[length]-x[length-1],
                lastEdge=x[length-1], nextEdge=x[length])


def thresholds(d, q, gone, zero):
    # Extrapolate only from a run whose first extra RX completion is
    # strictly after the observed release, with no pending older packet.
    cut = q.protection(57)
    if zero+640 <= cut:
        return None
    assert q.depth(cut-1) == 3 and q.depth(cut) == 2 and gone[57] < cut
    old = d['packets'][42][2]
    assert old < cut and not any(old < t <= cut for t, b in d['received'])
    (_, irq, ret), = (row for row in d['rows']['17'] if row[1] < cut < row[-1])
    rank = q.add[57][-1][1]
    assert q.add[56][-1][1] == rank-1 and gone[57] < irq
    # Last side of layer three, Y- to 1.27 mm. The prior command may
    # share the slot. Anchor the final segment to the last 62 Y edges.
    end = q.releases[rank-2]
    assert end[0] == cut and end[2:4] == [steps(33.17), steps(1.27)]
    assert end[9] == 563 and q.releases[rank-1][9] == 717
    path = [(t, a, pos) for t, a, pos, high, *_ in d['pulses'] if high and a != 2 and t < cut]
    size = steps(1.68)-steps(1.27)
    assert size == 62 and len(path) > size and all(axis == 1 and not pos for t, axis, pos in path[-size:])
    nominal = [at for at, pc, *_ in d['book'] if at < cut and pc == 0x2d454]
    assert len(nominal) == 158 and sum(t > path[-size-1][0] for t in nominal) == 5
    assert path[-2][0] < irq < path[-1][0] < cut
    assert not any(irq <= at < cut for at, *_ in d['book'])
    # Positive previously observed pressure lead with no tool/config
    # changes in this profile. L20 and continued operation are premises.
    assert any(r[7] > 0 for r in q.releases[:rank-2])
    return dict(irq=irq, edge=path[-1][0], write=cut, reti=ret,
                fixedReleaseFrom=no_join(cut), sameDecisionFrom=no_join(irq))


def check(d):
    zero = d['packets'][43][1]
    assert d['focus'] == str(zero) and d['hold'] == 124379000 and zero > d['hold']
    assert not any(state['terminal'] or state['loss'] for state in d['states'])
    assert len(d['commands']) == 225 and len(d['packets']) == len(d['acks']) == 218
    wire = [[t+640*i, v] for t, s in d['sender'] for i, v in enumerate(s.encode())]
    frames = profile()
    for n, start, end in d['packets']:
        assert end-start == 640*len(frames[n]) and start >= wire[-1][0]
        wire.extend([start+640*j, b] for j, b in enumerate(frames[n], 1))
    audit_wire(d, wire)
    q = Queue(d)
    entered, gone = fifo(d, q)
    assert d['packets'][42][0] == 57 and d['packets'][43] == [58, zero, zero+7*640]
    assert d['packets'][44] == [59, zero+7*640, zero+26*640]
    late = thresholds(d, q, gone, zero)
    joins = [junction(d, q, entered, gone, a, b) for a,b in ((57, 59), (59, 60))]
    for j in joins:
        assert j['stages'][2] >= FLOOR[0]
        if j['second'] is not None:
            assert j['stages'][3] >= FLOOR[1]
    if joins[0]['result'] == 'pair':
        # Earliest ACK intent for N59 in the healthy V1 path (binary_floor).
        assert joins[0]['lastForegroundEnd'] >= zero+17853+sum(FLOOR)
    return dict(start=zero, depth=q.depth(zero), lateFrom=late, pressure=pressure(d, q, entered, gone),
                contour=contour(d, q, gone, frames), anchors=compare_anchors(d, frames),
                joins=joins,
                releaseProof=False)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) < 2:
        raise SystemExit(__doc__)
    for name in sys.argv[1:]:
        raw = Path(name).read_bytes()
        print(sha256(raw).hexdigest(), json.dumps(check(json.loads(raw)), sort_keys=True))
